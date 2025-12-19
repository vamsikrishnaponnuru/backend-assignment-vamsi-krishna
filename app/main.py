from fastapi import FastAPI, Request, HTTPException
from app.database import init_db, get_db
from app.models import Message
from app.utils import verify_signature
from app.logging_utils import log_event
from typing import Optional
import os
import time
import uuid
from datetime import datetime

app = FastAPI()

# =========================
# METRICS STORAGE
# =========================
http_requests_total = {}
webhook_requests_total = {}

def inc_metric(store, key):
    store[key] = store.get(key, 0) + 1


# =========================
# LOGGING + METRICS MIDDLEWARE
# =========================
@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    request_id = str(uuid.uuid4())
    start_time = time.time()

    response = await call_next(request)

    latency_ms = int((time.time() - start_time) * 1000)

    # metrics
    inc_metric(http_requests_total, (request.url.path, response.status_code))

    # structured log
    log_event({
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
        "status": response.status_code,
        "latency_ms": latency_ms
    })

    return response


# =========================
# STARTUP
# =========================
@app.on_event("startup")
def startup():
    init_db()


# =========================
# HEALTH
# =========================
@app.get("/health/live")
def live():
    return {"status": "alive"}

@app.get("/health/ready")
def ready():
    if not os.getenv("WEBHOOK_SECRET"):
        raise HTTPException(status_code=503, detail="Secret not set")
    return {"status": "ready"}


# =========================
# WEBHOOK
# =========================
@app.post("/webhook")
async def webhook(request: Request, msg: Message):
    raw_body = await request.body()
    signature = request.headers.get("X-Signature")

    if not signature or not verify_signature(raw_body, signature):
        inc_metric(webhook_requests_total, "invalid_signature")
        raise HTTPException(status_code=401, detail="invalid signature")

    db = get_db()
    try:
        db.execute(
            "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?)",
            (
                msg.message_id,
                msg.from_msisdn,
                msg.to_msisdn,
                msg.ts,
                msg.text,
                datetime.utcnow().isoformat()
            )
        )
        db.commit()
        inc_metric(webhook_requests_total, "created")
    except:
        # duplicate message_id (idempotent)
        inc_metric(webhook_requests_total, "duplicate")

    return {"status": "ok"}


# =========================
# GET /messages
# =========================
@app.get("/messages")
def get_messages(
    limit: int = 50,
    offset: int = 0,
    from_msisdn: Optional[str] = None,
    since: Optional[str] = None,
    q: Optional[str] = None
):
    db = get_db()

    base_query = "FROM messages WHERE 1=1"
    params = []

    if from_msisdn:
        base_query += " AND from_msisdn = ?"
        params.append(from_msisdn)

    if since:
        base_query += " AND ts >= ?"
        params.append(since)

    if q:
        base_query += " AND text LIKE ?"
        params.append(f"%{q}%")

    data_query = (
        "SELECT * " + base_query +
        " ORDER BY ts ASC, message_id ASC LIMIT ? OFFSET ?"
    )

    count_query = "SELECT COUNT(*) " + base_query

    rows = db.execute(
        data_query, params + [limit, offset]
    ).fetchall()

    total = db.execute(
        count_query, params
    ).fetchone()[0]

    return {
        "data": [dict(row) for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset
    }


# =========================
# GET /stats
# =========================
@app.get("/stats")
def stats():
    db = get_db()

    total = db.execute(
        "SELECT COUNT(*) FROM messages"
    ).fetchone()[0]

    senders = db.execute("""
        SELECT from_msisdn, COUNT(*) as count
        FROM messages
        GROUP BY from_msisdn
        ORDER BY count DESC
        LIMIT 10
    """).fetchall()

    first_ts = db.execute(
        "SELECT ts FROM messages ORDER BY ts ASC LIMIT 1"
    ).fetchone()

    last_ts = db.execute(
        "SELECT ts FROM messages ORDER BY ts DESC LIMIT 1"
    ).fetchone()

    return {
        "total_messages": total,
        "senders_count": len(senders),
        "messages_per_sender": [
            {"from": row["from_msisdn"], "count": row["count"]}
            for row in senders
        ],
        "first_message_ts": first_ts["ts"] if first_ts else None,
        "last_message_ts": last_ts["ts"] if last_ts else None
    }


# =========================
# GET /metrics
# =========================
@app.get("/metrics")
def metrics():
    lines = []

    for (path, status), count in http_requests_total.items():
        lines.append(
            f'http_requests_total{{path="{path}",status="{status}"}} {count}'
        )

    for result, count in webhook_requests_total.items():
        lines.append(
            f'webhook_requests_total{{result="{result}"}} {count}'
        )

    return "\n".join(lines)
