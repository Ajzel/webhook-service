# main.py
import json
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from jinja2 import Environment, FileSystemLoader
from pydantic import BaseModel
from sqlalchemy.orm import Session
from datetime import datetime
import fnmatch

from database import get_db, init_db, SessionLocal
from models import Subscription, Event, DeliveryAttempt
from worker import worker_loop

# ─── Lifespan ─────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    stuck = db.query(DeliveryAttempt).filter_by(status="in_flight").all()
    for a in stuck:
        a.status = "pending"
        a.next_retry_at = datetime.utcnow()
    db.commit()
    db.close()
    asyncio.create_task(worker_loop())
    yield

app = FastAPI(title="Webhook Delivery Service", lifespan=lifespan)

jinja_env = Environment(loader=FileSystemLoader("templates"))
templates = Jinja2Templates(env=jinja_env)

ADMIN_KEY = "secret-admin-key"

# ─── Schemas ──────────────────────────────────────────────

class SubscriptionCreate(BaseModel):
    target_url: str
    secret: str | None = None
    event_filter: str

class EventIngest(BaseModel):
    event_type: str
    payload: dict

# ─── API: Subscriptions ───────────────────────────────────

# JSON endpoint — used by /docs and curl
@app.post("/api/subscriptions")
def create_subscription_api(data: SubscriptionCreate, db: Session = Depends(get_db)):
    sub = Subscription(**data.dict())
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return sub

# Form endpoint — used by the dashboard HTML form
@app.post("/subscriptions")
def create_subscription(
    target_url: str = Form(...),
    event_filter: str = Form(...),
    secret: str = Form(None),
    db: Session = Depends(get_db)
):
    sub = Subscription(
        target_url=target_url,
        event_filter=event_filter,
        secret=secret if secret else None
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return RedirectResponse(url="/dashboard/subscriptions", status_code=303)

# List all active subscriptions
@app.get("/subscriptions")
def list_subscriptions(db: Session = Depends(get_db)):
    return db.query(Subscription).filter_by(is_active=True).all()

# Delete via API
@app.delete("/subscriptions/{sub_id}")
def delete_subscription(sub_id: str, db: Session = Depends(get_db)):
    sub = db.query(Subscription).filter_by(id=sub_id).first()
    if not sub:
        raise HTTPException(404, "Not found")
    sub.is_active = False
    db.commit()
    return {"status": "deactivated"}

# ─── API: Ingest Events ───────────────────────────────────

@app.post("/ingest")
def ingest_event(data: EventIngest, db: Session = Depends(get_db)):
    event = Event(event_type=data.event_type, payload=json.dumps(data.payload))
    db.add(event)
    db.flush()

    subs = db.query(Subscription).filter_by(is_active=True).all()
    matched = 0
    for sub in subs:
        if fnmatch.fnmatch(data.event_type, sub.event_filter):
            attempt = DeliveryAttempt(
                event_id=event.id,
                subscription_id=sub.id,
                attempt_number=1,
                status="pending",
                next_retry_at=datetime.utcnow()
            )
            db.add(attempt)
            matched += 1

    db.commit()
    return {"event_id": event.id, "matched_subscriptions": matched}

# ─── API: Manual Retry ────────────────────────────────────

# Dashboard form retry — redirects back to event page
@app.post("/retry/{attempt_id}/redirect")
def manual_retry_redirect(attempt_id: str, db: Session = Depends(get_db)):
    attempt = db.query(DeliveryAttempt).filter_by(id=attempt_id).first()
    if not attempt:
        raise HTTPException(404, "Not found")
    attempt.status = "pending"
    attempt.next_retry_at = datetime.utcnow()
    db.commit()
    return RedirectResponse(url=f"/dashboard/events/{attempt.event_id}", status_code=303)

# JSON retry — for API clients
@app.post("/retry/{attempt_id}")
def manual_retry(attempt_id: str, db: Session = Depends(get_db)):
    attempt = db.query(DeliveryAttempt).filter_by(id=attempt_id).first()
    if not attempt:
        raise HTTPException(404, "Not found")
    attempt.status = "pending"
    attempt.next_retry_at = datetime.utcnow()
    db.commit()
    return {"status": "queued for retry"}

# ─── Root ─────────────────────────────────────────────────

@app.get("/")
def root():
    return RedirectResponse(url="/dashboard")

# ─── Dashboard: Web UI ────────────────────────────────────

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    events = db.query(Event).order_by(Event.received_at.desc()).limit(50).all()
    subs = db.query(Subscription).filter_by(is_active=True).all()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"events": events, "subs": subs}
    )

@app.get("/dashboard/events/{event_id}", response_class=HTMLResponse)
def event_detail(event_id: str, request: Request, db: Session = Depends(get_db)):
    event = db.query(Event).filter_by(id=event_id).first()
    if not event:
        raise HTTPException(404, "Event not found")
    attempts = db.query(DeliveryAttempt).filter_by(event_id=event_id).order_by(
        DeliveryAttempt.attempt_number
    ).all()
    return templates.TemplateResponse(
        request=request,
        name="events.html",
        context={"event": event, "attempts": attempts}
    )

@app.get("/dashboard/subscriptions", response_class=HTMLResponse)
def subscriptions_page(request: Request, db: Session = Depends(get_db)):
    subs = db.query(Subscription).filter_by(is_active=True).all()
    return templates.TemplateResponse(
        request=request,
        name="subscriptions.html",
        context={"subs": subs}
    )

@app.post("/subscriptions/{sub_id}/delete")
def deactivate_from_form(sub_id: str, db: Session = Depends(get_db)):
    sub = db.query(Subscription).filter_by(id=sub_id).first()
    if sub:
        sub.is_active = False
        db.commit()
    return RedirectResponse(url="/dashboard/subscriptions", status_code=303)