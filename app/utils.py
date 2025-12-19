import hmac
import hashlib
import os

def verify_signature(body: bytes, signature: str):
    secret = os.getenv("WEBHOOK_SECRET")
    if not secret:
        return False

    expected = hmac.new(
        secret.encode(),
        body,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(expected, signature)
