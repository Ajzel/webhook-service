# worker.py
import asyncio
import aiohttp
import json
from datetime import datetime, timedelta
from database import SessionLocal
from models import DeliveryAttempt
from signing import sign_payload

# Retry schedule: wait 10s, 30s, 90s, 270s before giving up
BACKOFF_SECONDS = [10, 30, 90, 270]
MAX_ATTEMPTS = len(BACKOFF_SECONDS) + 1  # 5 total

async def deliver_once(attempt_id: str):
    """Try to deliver one event to one subscriber."""
    db = SessionLocal()
    try:
        attempt = db.query(DeliveryAttempt).filter_by(id=attempt_id).first()
        if not attempt:
            return

        # Get event and subscription
        from models import Event, Subscription
        event = db.query(Event).filter_by(id=attempt.event_id).first()
        sub = db.query(Subscription).filter_by(id=attempt.subscription_id).first()

        payload = json.loads(event.payload)
        headers = {"Content-Type": "application/json", "X-Webhook-Event": event.event_type}

        # Sign if secret exists
        if sub.secret:
            headers["X-Webhook-Signature"] = sign_payload(payload, sub.secret)

        attempt.attempted_at = datetime.utcnow()

        async with aiohttp.ClientSession() as session:
            try:
                async with session.post(sub.target_url, json=payload, headers=headers, timeout=10) as resp:
                    attempt.response_code = resp.status

                    # 2xx = success
                    if 200 <= resp.status < 300:
                        attempt.status = "success"

                    # 4xx (not 408/429) = permanent failure, don't retry
                    elif resp.status in range(400, 500) and resp.status not in (408, 429):
                        attempt.status = "failed"

                    # 5xx or 408/429 = retry
                    else:
                        schedule_retry(attempt, db)

            except Exception:
                # Network error = retry
                attempt.response_code = None
                schedule_retry(attempt, db)

        db.commit()
    finally:
        db.close()

def schedule_retry(attempt: DeliveryAttempt, db):
    """Schedule next retry using exponential backoff."""
    if attempt.attempt_number >= MAX_ATTEMPTS:
        attempt.status = "failed"
        return

    wait_seconds = BACKOFF_SECONDS[attempt.attempt_number - 1]
    attempt.status = "pending"

    # Create a new attempt record for the retry
    new_attempt = DeliveryAttempt(
        event_id=attempt.event_id,
        subscription_id=attempt.subscription_id,
        attempt_number=attempt.attempt_number + 1,
        status="pending",
        next_retry_at=datetime.utcnow() + timedelta(seconds=wait_seconds)
    )
    # Mark current as retried
    attempt.status = "retried"
    db.add(new_attempt)

async def worker_loop():
    """
    Runs forever. Every 5 seconds, picks up pending deliveries that are due.
    This is the 'at least once' delivery guarantee.
    """
    print("Worker started.")
    while True:
        db = SessionLocal()
        try:
            now = datetime.utcnow()
            due = db.query(DeliveryAttempt).filter(
                DeliveryAttempt.status == "pending",
                DeliveryAttempt.next_retry_at <= now
            ).all()

            for attempt in due:
                attempt.status = "in_flight"
                db.commit()
                # Fire and don't wait — deliver concurrently
                asyncio.create_task(deliver_once(attempt.id))

        finally:
            db.close()

        await asyncio.sleep(5)