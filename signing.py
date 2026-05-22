# signing.py
import hmac
import hashlib
import json

def sign_payload(payload: dict, secret: str) -> str:
    """
    Creates an HMAC-SHA256 signature so subscribers can verify
    the event came from us and wasn't tampered with.
    """
    body = json.dumps(payload, sort_keys=True)
    signature = hmac.new(
        secret.encode("utf-8"),
        body.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    return f"sha256={signature}"