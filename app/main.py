import logging
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from app.alerts import start_worker, stop_worker
from app.config import settings
from app.database import AlertOutbox, ShipmentEvent, SessionLocal, engine, get_db, init_db
from app.policy import evaluate
from app.rag_engine import retriever
from app.schemas import ShipmentPayload

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("logistics.api")

HTTP_REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "path", "status"])
HTTP_LATENCY = Histogram("http_request_duration_seconds", "HTTP request duration", ["path"])
SHIPMENT_EVENTS = Counter("shipment_events_total", "Shipment events processed", ["decision"])
IDEMPOTENCY_DUPLICATES = Counter("idempotency_duplicates_total", "Duplicate webhook events")
ALERTS_QUEUED = Counter("alerts_queued_total", "Alerts added to the outbox")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    start_worker()
    logger.info("Application started")
    yield
    stop_worker()
    logger.info("Application stopped")


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)


@app.middleware("http")
async def observe_requests(request: Request, call_next):
    start = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        path = request.url.path
        elapsed = time.perf_counter() - start
        HTTP_REQUESTS.labels(request.method, path, str(status_code)).inc()
        HTTP_LATENCY.labels(path).observe(elapsed)


def _event_response(event: ShipmentEvent, duplicate: bool = False) -> dict:
    return {
        "status": "cached_duplicate" if duplicate else "success",
        "event_id": event.id,
        "shipment_id": event.shipment_id,
        "decision": event.status,
        "recommendation": event.recommendation,
        "retrieved_context": event.retrieved_context.split("\n---\n") if event.retrieved_context else [],
        "duplicate": duplicate,
    }


@app.post("/webhook/shipment")
def process_shipment(
    payload: ShipmentPayload,
    x_idempotency_key: str | None = Header(default=None, alias="X-Idempotency-Key"),
    db: Session = Depends(get_db),
):
    if not x_idempotency_key or not x_idempotency_key.strip():
        raise HTTPException(status_code=400, detail="X-Idempotency-Key header is required")
    key = x_idempotency_key.strip()
    if len(key) > 200:
        raise HTTPException(status_code=400, detail="Idempotency key must be at most 200 characters")

    existing = db.scalar(select(ShipmentEvent).where(ShipmentEvent.idempotency_key == key))
    if existing:
        IDEMPOTENCY_DUPLICATES.inc()
        return _event_response(existing, duplicate=True)

    query = f"{payload.product_type} temperature {payload.temperature} C cold chain {payload.location}"
    context = retriever.retrieve(query, k=3)
    decision = evaluate(payload, context)
    context_text = "\n---\n".join(context)

    try:
        event = ShipmentEvent(
            idempotency_key=key,
            shipment_id=payload.shipment_id,
            temperature=payload.temperature,
            location=payload.location,
            product_type=payload.product_type,
            observed_at=payload.observed_at.replace(tzinfo=None),
            status=decision.status,
            recommendation=decision.recommendation,
            retrieved_context=context_text,
            policy_version="demo-1.0",
        )
        db.add(event)
        db.flush()  # obtain event.id before creating its outbox row

        if decision.status != "NORMAL":
            db.add(AlertOutbox(
                event_id=event.id,
                idempotency_key=f"shipment-alert:{key}",
                message=f"{decision.status}: shipment={payload.shipment_id}; location={payload.location}; temperature={payload.temperature}°C. {decision.recommendation}",
            ))
            ALERTS_QUEUED.inc()

        db.commit()
        db.refresh(event)
        SHIPMENT_EVENTS.labels(decision.status).inc()
        logger.info("shipment_processed event_id=%s shipment_id=%s decision=%s",
                    event.id, event.shipment_id, event.status)
        return _event_response(event)
    except IntegrityError:
        # Unique constraint handles the rare race where two requests use the same key at once.
        db.rollback()
        existing = db.scalar(select(ShipmentEvent).where(ShipmentEvent.idempotency_key == key))
        if existing:
            IDEMPOTENCY_DUPLICATES.inc()
            return _event_response(existing, duplicate=True)
        raise HTTPException(status_code=409, detail="Conflicting event; retry with the same idempotency key")
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Database error while processing shipment")
        raise HTTPException(status_code=500, detail="Could not persist shipment event")


@app.get("/shipments")
def list_shipments(limit: int = Query(default=50, ge=1, le=500), db: Session = Depends(get_db)):
    rows = db.scalars(select(ShipmentEvent).order_by(ShipmentEvent.received_at.desc()).limit(limit)).all()
    return [_event_response(row) | {
        "temperature": row.temperature, "location": row.location,
        "product_type": row.product_type, "observed_at": row.observed_at.isoformat(),
        "received_at": row.received_at.isoformat(), "policy_version": row.policy_version,
    } for row in rows]


@app.get("/alerts")
def list_alerts(status: str = Query(default="pending", pattern="^(pending|sent|dead_letter|all)$"),
                limit: int = Query(default=100, ge=1, le=500), db: Session = Depends(get_db)):
    query = select(AlertOutbox).order_by(AlertOutbox.created_at.desc()).limit(limit)
    if status != "all":
        query = query.where(AlertOutbox.status == status)
    rows = db.scalars(query).all()
    return [{
        "id": row.id, "event_id": row.event_id, "message": row.message,
        "status": row.status, "attempts": row.attempts, "last_error": row.last_error,
        "created_at": row.created_at.isoformat(),
        "sent_at": row.sent_at.isoformat() if row.sent_at else None,
    } for row in rows]


@app.get("/health")
def health():
    return {"status": "ok", "service": "logistics-ai-agent"}


@app.get("/ready")
def ready():
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")
        return {"status": "ready", "database": "reachable"}
    except Exception as exc:
        logger.exception("Readiness check failed")
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
