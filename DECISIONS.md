# Design Decisions

## Storage
Chose **SQLite via SQLAlchemy ORM**. Alternatives considered: PostgreSQL (production-grade
but requires a running server, overkill for single-process scope), pure in-memory
(explicitly disallowed — events must survive restart). SQLite gives zero-config
persistence, works with a single file, and handles the concurrency load of a
single-process service without issue. The ORM layer means migrating to PostgreSQL
later is a one-line connection string change.

## Concurrency / Worker Model
Chose an **asyncio background task** (`asyncio.create_task`) polling every 5 seconds
for due deliveries. Alternatives: thread pool (adds locking complexity around SQLite),
Celery + Redis (massive operational overhead for single-process spec), separate process
(complicates the "one command" requirement). The async loop marks attempts `in_flight`
before delivering and resets them to `pending` on startup — this is the concrete
implementation of "at least once" delivery. A crash mid-delivery means the attempt
is retried from scratch on next start.

## Retry Policy
**Exponential backoff**: 10s → 30s → 90s → 270s (5 total attempts). Rules: 2xx =
success; 4xx except 408/429 = permanent failure, no retry (subscriber rejected it
intentionally); 5xx, 408, 429, and network errors = retry. Chose not to make the
schedule configurable to keep scope honest — it's a documented tradeoff, not an
oversight. Each retry creates a new `DeliveryAttempt` row so the full history is
auditable.

## Payload Signing
**HMAC-SHA256** sent as `X-Webhook-Signature: sha256=<hex>`. Secret is per-subscription
and optional. Subscribers re-compute the signature using the shared secret and compare —
if it matches, the payload is authentic and untampered. This is the same scheme used
by GitHub, Stripe, and Shopify. Alternatives: asymmetric signing (RSA/ECDSA) is more
secure but operationally complex for subscribers to verify; no signing (simpler but
useless for security).

## Dashboard Scope
Two views: an overview (recent events + active subscriptions) and a per-event detail
page (delivery attempt timeline with status, HTTP code, timestamps, and manual retry).
Kept HTML/CSS only — no JS framework. The assignment explicitly says CSS isn't graded;
I focused on information density and usability over aesthetics. A "Manage Subscriptions"
page with a create form and deactivate action rounds out the CRUD surface.