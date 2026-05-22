# models.py
from sqlalchemy import Column, String, Integer, DateTime, Text, Boolean
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime
import uuid

Base = declarative_base()

def new_id():
    return str(uuid.uuid4())

class Subscription(Base):
    __tablename__ = "subscriptions"

    id = Column(String, primary_key=True, default=new_id)
    target_url = Column(String, nullable=False)          # Where to send events
    secret = Column(String, nullable=True)               # For HMAC signing
    event_filter = Column(String, nullable=False)        # e.g. "order.*" or "user.created"
    created_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)

class Event(Base):
    __tablename__ = "events"

    id = Column(String, primary_key=True, default=new_id)
    event_type = Column(String, nullable=False)          # e.g. "order.created"
    payload = Column(Text, nullable=False)               # JSON string
    received_at = Column(DateTime, default=datetime.utcnow)

class DeliveryAttempt(Base):
    __tablename__ = "delivery_attempts"

    id = Column(String, primary_key=True, default=new_id)
    event_id = Column(String, nullable=False)
    subscription_id = Column(String, nullable=False)
    attempt_number = Column(Integer, default=1)
    status = Column(String, default="pending")           # pending / success / failed
    response_code = Column(Integer, nullable=True)
    attempted_at = Column(DateTime, default=datetime.utcnow)
    next_retry_at = Column(DateTime, nullable=True)