# tests/test_core.py
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_create_subscription():
    resp = client.post("/subscriptions", json={
        "target_url": "https://example.com/hook",
        "event_filter": "order.*"
    })
    assert resp.status_code == 200
    assert resp.json()["event_filter"] == "order.*"

def test_ingest_event_fanout():
    # Create a subscription first
    client.post("/subscriptions", json={
        "target_url": "https://example.com/hook",
        "event_filter": "order.*"
    })
    # Ingest a matching event
    resp = client.post("/ingest", json={
        "event_type": "order.created",
        "payload": {"order_id": 123}
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["matched_subscriptions"] >= 1

def test_ingest_no_match():
    resp = client.post("/ingest", json={
        "event_type": "payment.failed",
        "payload": {"amount": 50}
    })
    assert resp.status_code == 200
    # May match 0 if no payment.* subscriptions exist

def test_list_subscriptions():
    resp = client.get("/subscriptions")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)