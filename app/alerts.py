"""Background outbox processor. Delivery is logged, not sent to real people."""
import logging
import threading
import time
from datetime import datetime, timezone
from sqlalchemy import select
from app.config import settings
from app.database import AlertOutbox, SessionLocal

logger = logging.getLogger("logistics.alerts")
_stop = threading.Event()
_thread: threading.Thread | None = None


def process_pending_once() -> int:
    sent = 0
    db = SessionLocal()
    try:
        rows = db.scalars(
            select(AlertOutbox)
            .where(AlertOutbox.status == "pending")
            .order_by(AlertOutbox.created_at)
            .limit(25)
        ).all()
        for row in rows:
            try:
                # Replace this log statement with a provider adapter in a real deployment.
                logger.warning("DEMO_ALERT_DELIVERY outbox_id=%s event_id=%s message=%s",
                               row.id, row.event_id, row.message)
                row.status = "sent"
                row.sent_at = datetime.now(timezone.utc)
                row.attempts += 1
                sent += 1
            except Exception as exc:  # noqa: BLE001 - demo retry recording
                row.attempts += 1
                row.last_error = str(exc)[:1000]
                if row.attempts >= settings.alert_max_attempts:
                    row.status = "dead_letter"
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Outbox processing failed")
    finally:
        db.close()
    return sent


def _worker_loop():
    while not _stop.is_set():
        process_pending_once()
        _stop.wait(max(1, settings.alert_poll_seconds))


def start_worker():
    global _thread
    if _thread and _thread.is_alive():
        return
    _stop.clear()
    _thread = threading.Thread(target=_worker_loop, name="alert-outbox-worker", daemon=True)
    _thread.start()


def stop_worker():
    _stop.set()
    if _thread and _thread.is_alive():
        _thread.join(timeout=2)
