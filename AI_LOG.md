# AI Interaction Log

## 1. Initial project structure
**Asked**: How to structure a single-process webhook delivery service in FastAPI with
SQLite, a background worker, and a dashboard.
**Got back**: A microservices-style layout with separate services.
**Kept/Modified**: Collapsed it into a single-process design (main.py, models.py,
database.py, worker.py, signing.py) — the spec explicitly said no microservices.

## 2. Worker concurrency model
**Asked**: Should the delivery worker use asyncio, threading, or a process pool?
**Got back**: Recommendation for Celery + Redis for reliability.
**Rejected**: Celery is massively over-engineered for a single-process spec. Chose
asyncio.create_task() loop instead — simpler, zero dependencies, adequate for scope.

## 3. "At least once" delivery semantics
**Asked**: How to implement at-least-once delivery without a message queue.
**Got back**: Use database row status transitions (pending → in_flight → success/failed)
and reset in_flight on startup.
**Kept**: Exactly this pattern. The startup lifespan handler resets any in_flight
rows left over from a crash back to pending with immediate next_retry_at.

## 4. Jinja2 template error
**Asked**: Why does TemplateResponse crash with "unhashable type: dict".
**Got back**: The issue is passing request inside the context dict in newer Starlette.
**Kept**: Switched to Jinja2 Environment(loader=FileSystemLoader(...)) directly and
used the new TemplateResponse(request=request, name=..., context=...) signature.

## 5. Form vs JSON endpoint conflict
**Asked**: HTML form POST returns 422 Unprocessable Entity when route expects a
Pydantic model.
**Got back**: Use FastAPI Form(...) parameters instead of Pydantic for form submissions.
**Kept/Modified**: Split into two routes — POST /subscriptions accepts Form data and
redirects (for the dashboard), POST /api/subscriptions accepts JSON (for API clients).
This keeps both workflows working without breaking the /docs interface.

## 6. Retry route ordering
**Asked**: Why does /retry/{id}/redirect never match.
**Got back**: FastAPI matches routes top to bottom; the wildcard {id} route swallows
the more specific /redirect suffix.
**Kept**: Moved the /redirect route above the plain /retry/{id} route. Specific routes
must always be declared before wildcard routes in FastAPI.

## 7. HMAC signing implementation
**Asked**: How to sign webhook payloads so subscribers can verify them.
**Got back**: HMAC-SHA256 with sorted JSON keys, sent as X-Webhook-Signature header.
**Kept**: Exactly this. sort_keys=True ensures deterministic serialization — without it,
dict key order varies and the signature breaks on the subscriber side.