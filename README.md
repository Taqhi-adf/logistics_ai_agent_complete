# Smart Logistics & Pharma Cold-Chain AI Agent
<img width="1344" height="756" alt="Gemini_Generated_Image_e43a04121ab51898" src="https://github.com/user-attachments/assets/cbacb600-4af1-4461-9fc5-cb75f4e83dd5" />

A fresher-friendly, production-minded portfolio project that receives shipment temperature events, retrieves relevant cold-chain guidance, makes a transparent rule-based safety decision, stores the event idempotently, queues an alert, and exposes an API, Streamlit dashboard, health checks, metrics, tests, and Docker deployment.

> **Safety note:** This is an educational demonstration, not a validated pharmaceutical quality system. The included rules are illustrative, not medical, regulatory, or product-specific advice. Real deployment requires approved SOPs, validated sensors, QA/regulatory review, access controls, audit retention, and qualified human decision-making.

## What you will demonstrate in an interview

- FastAPI REST API and webhook validation
- SQLAlchemy + SQLite persistence, unique idempotency keys, transaction handling
- Retrieval-augmented lookup over a small SOP knowledge base
- Deterministic decision logic with explainable reasons (no paid LLM/API required)
- Transactional alert outbox pattern and background worker
- Streamlit operational dashboard
- Prometheus metrics, structured logs, health/readiness endpoints
- Docker and Docker Compose
- Automated tests and a reproducible local demo

## Architecture

```text
Sensor / Postman / curl
        |
        v
FastAPI /webhook/shipment -----> Input validation
        |                             |
        v                             v
Idempotency lookup <---------- SQLAlchemy / SQLite
        |
        v
Knowledge retrieval (RAG) -> Transparent policy engine
        |                           |
        +---------------------------+
                    |
                    v
           One database transaction
         shipment event + alert outbox
                    |
            background worker
                    |
          demo alert sink / logs
                    |
     +--------------+--------------+
     v              v              v
 Streamlit       /metrics       /health
 dashboard       Prometheus     /ready
```

## Requirements

- Windows 11, Python 3.10 or 3.11 recommended
- Docker Desktop is optional (for container deployment)
- 8 GB RAM is enough for the default lightweight mode
- No API key or cloud account is required

## 1. Create and activate the virtual environment (PowerShell)

Open PowerShell in the extracted project folder:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation, run this for the current terminal only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 2. Configure environment

```powershell
Copy-Item .env.example .env
```

The defaults work locally. Never commit real secrets. The `.gitignore` excludes `.env`, database files, logs, and virtual environments.

## 3. Start the API

```powershell
uvicorn app.main:app --reload
```

Open:
- API docs: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health
- Readiness: http://127.0.0.1:8000/ready
- Metrics: http://127.0.0.1:8000/metrics

Keep this terminal open.

## 4. Send a shipment event

Open a second PowerShell terminal in the project folder and activate `.venv` again. Then run:

```powershell
$headers = @{
  "Content-Type" = "application/json"
  "X-Idempotency-Key" = "demo-event-001"
}
$body = @{
  shipment_id = "RX-9921"
  temperature = 9.5
  location = "Warehouse A"
  product_type = "vaccine"
  observed_at = (Get-Date).ToUniversalTime().ToString("o")
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/webhook/shipment" `
  -Headers $headers -Body $body
```

Expected: `CRITICAL_ALERT` because 9.5°C is outside the illustrative 2–8°C vaccine range. Repeat the exact command with the same key: the API should return `cached_duplicate` and not create a second event.

Try a normal event by changing temperature to `5.0` and the idempotency key to `demo-event-002`.

## 5. Start the Streamlit dashboard

In a third terminal:

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run app/dashboard.py
```

Streamlit opens in your browser (normally http://localhost:8501). Use the sidebar to submit a demo event, inspect shipment history, and review pending alerts.
<img width="1344" height="756" alt="Gemini_Generated_Image_e43a04121ab51898 (1)" src="https://github.com/user-attachments/assets/35f9ac81-d669-4025-8dcc-1b1ca75dfd1f" />

## 6. Run tests

```powershell
pytest -q
```

Tests use a temporary database so they do not pollute your local demo database.

## 7. Docker deployment

Install and start Docker Desktop first.

```powershell
docker compose up --build
```

- API: http://localhost:8000/docs
- Dashboard: http://localhost:8501

Stop with `Ctrl+C`, then:

```powershell
docker compose down
```

The Compose file mounts `./data` so SQLite data survives container recreation. This setup is suitable for local demonstration. For production, use managed PostgreSQL, a durable queue, TLS/reverse proxy, secret manager, identity/access controls, backups, and multi-instance deployment.

## 8. Prometheus monitoring

`/metrics` exposes request counts, request latency, decisions, idempotent duplicates, and queued alerts. A sample `prometheus.yml` is included. To run Prometheus locally with Docker Compose, uncomment the Prometheus service in `docker-compose.yml`, then run `docker compose up --build`.

Useful metrics include:
- `http_requests_total`
- `http_request_duration_seconds`
- `shipment_events_total`
- `idempotency_duplicates_total`
- `alerts_queued_total`

Metrics names can be prefixed by the Prometheus client library at exposition time.

## API contract

### `POST /webhook/shipment`

Required header: `X-Idempotency-Key` (unique event key from the producer).

Example JSON:

```json
{
  "shipment_id": "RX-9921",
  "temperature": 9.5,
  "location": "Warehouse A",
  "product_type": "vaccine",
  "observed_at": "2026-10-13T10:00:00Z"
}
```

The response contains the event ID, decision, matched knowledge snippets, and whether the event was newly processed or a duplicate.

### Other endpoints

- `GET /shipments?limit=50` — latest recorded events
- `GET /alerts?status=pending` — outbox alerts
- `GET /health` — process liveness
- `GET /ready` — database readiness
- `GET /metrics` — Prometheus exposition

## Important engineering choices

1. **Idempotency:** a unique database constraint is the final protection against duplicate keys. The endpoint catches a uniqueness race and returns the existing record.
2. **Atomic event + alert:** the shipment decision and alert outbox row are committed in one transaction. A crash cannot leave a committed alert decision without its outbox record.
3. **At-least-once delivery:** the demo worker marks outbox alerts as sent after writing a log. Real integrations must use provider idempotency keys and retry/backoff. Do not claim exactly-once delivery.
4. **RAG is not the authority:** retrieval returns relevant educational guidance; deterministic policy rules make the decision. Similarity retrieval can be wrong, so production policies must be versioned and approved.
5. **No fake real-time data:** this project processes incoming events in real time. It does not pretend to have a live sensor feed. Connect a real sensor/IoT gateway to the webhook for an actual feed.
6. **Security:** this demo does not include user authentication or TLS. Never expose it publicly without adding both, rate limiting, network restrictions, secret management, and audit policies.

## Suggested interview demo (5 minutes)

1. Show `/docs` and explain the webhook contract.
2. Submit a 9.5°C event; explain the threshold decision and retrieved guidance.
3. Replay the same idempotency key; show the duplicate response.
4. Open Streamlit; show the history and alert outbox.
5. Open `/metrics`; point out request, decision, and latency metrics.
6. Run `pytest -q`; show repeatable tests.
7. Explain how you would replace SQLite with PostgreSQL and the demo alert sink with a durable queue + email/SMS provider.

## Line-by-line learning path

- `app/config.py`: reads environment variables and defines paths.
- `app/database.py`: creates SQLAlchemy engine, session, tables, and dependency.
- `app/schemas.py`: validates incoming API JSON with Pydantic.
- `app/rag_engine.py`: retrieves the most relevant SOP snippets using lightweight lexical scoring; this runs without downloading a model. `requirements-rag.txt` documents optional vector-search upgrades.
- `app/policy.py`: turns the payload and retrieved context into a transparent decision.
- `app/alerts.py`: background outbox worker; demo delivery is logged.
- `app/main.py`: API routes, idempotency, transaction, health, and metrics.
- `app/dashboard.py`: Streamlit UI that calls the API and shows operational data.
- `tests/test_api.py`: checks healthy events, breaches, and idempotency.

<img width="1344" height="756" alt="Gemini_Generated_Image_e43a04121ab51898 (2)" src="https://github.com/user-attachments/assets/71e63258-c795-4d7c-a72d-dc354e7d07a1" />


## Next steps to make it genuinely enterprise-ready

- Replace illustrative rules with QA-approved, product-specific SOPs and rule versioning.
- Add OAuth2/OIDC, role-based access control, TLS, rate limiting, request signing, and audit trail retention.
- Use PostgreSQL and Alembic migrations; use Redis/Celery, RabbitMQ, or Kafka for durable asynchronous processing.
- Add retry/backoff, dead-letter queue, provider callbacks, and alert-delivery status.
- Add OpenTelemetry traces, dashboards/alerts in Prometheus/Grafana, and centralized log storage.
- Add CI in GitHub Actions, vulnerability scanning, dependency pinning, SBOM, image scanning, backups, and disaster recovery tests.
- For real pharma use, complete validation, risk assessment, change control, and regulatory review.
