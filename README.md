# Webhook Delivery Service

A service that accepts events, fans them out to matching subscriptions, and delivers them reliably with retries.

## Stack
- **Language**: Python 3.10+
- **Framework**: FastAPI
- **Database**: SQLite via SQLAlchemy
- **Worker**: asyncio background loop
- **Dashboard**: Jinja2 HTML templates

## How to Run

### Setup
```bash
git clone <your-repo-url>
cd webhook-service
python -m venv venv
source venv/bin/activate     # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Start
```bash
uvicorn main:app --reload --port 8000
```

### URLs
| URL | Purpose |
|-----|---------|
| http://127.0.0.1:8000/dashboard | Main dashboard |
| http://127.0.0.1:8000/dashboard/subscriptions | Manage subscriptions |
| http://127.0.0.1:8000/docs | Interactive API docs |

### Quick Test
```bash
# Create subscription
curl -X POST http://localhost:8000/api/subscriptions \
  -H "Content-Type: application/json" \
  -d '{"target_url": "https://webhook.site/test", "event_filter": "order.*", "secret": "mysecret"}'

# Ingest event
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{"event_type": "order.created", "payload": {"order_id": 1, "amount": 99.99}}'
```

## What Works
- Subscription creation with wildcard event filters (`order.*`, `user.*`, `*`)
- Event ingestion with fan-out to matching subscriptions
- Async delivery worker with exponential backoff retries
- HMAC-SHA256 payload signing via `X-Webhook-Signature` header
- Delivery persists across process restarts (SQLite)
- Dashboard: view events, drill into delivery attempts, manual retry
- Crash recovery: `in_flight` deliveries reset to `pending` on startup

## What I'd Improve With More Time
- Add real authentication (JWT or API keys per subscription)
- Metrics endpoint (delivery success rate, p99 latency)
- Configurable retry policy per subscription
- Pagination on the dashboard events table
- Dead letter queue for permanently failed deliveries