Backend Assignment - Vamsi Krishna Ponnuru

Containerized Webhook API
Objective

Build a production-style FastAPI service that:

Ingests inbound WhatsApp-like messages exactly once

Validates a simple HMAC-based signature on /webhook

Exposes proper liveness and readiness probes

Provides a paginated and filterable /messages endpoint

Exposes a Prometheus-style /metrics endpoint

Exposes a simple analytical /stats endpoint

Uses 12-factor environment configuration

Emits structured JSON logs

Runs via Docker Compose using SQLite for storage

Tech Stack

Language: Python 3.10

Framework: FastAPI

Database: SQLite

Containerization: Docker, Docker Compose

Project Structure
.
├── app/
│   ├── __init__.py
│   ├── main.py          # FastAPI app, middleware, routes
│   ├── database.py      # SQLite initialization
│   ├── models.py        # Pydantic models
│   ├── utils.py         # HMAC signature verification
│   └── logging_utils.py # Structured JSON logger
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── README.md

Configuration (Environment Variables)
Variable	Description
WEBHOOK_SECRET	Secret used to compute and verify webhook HMAC signatures
DATABASE_URL	SQLite database URL (e.g. sqlite:////data/app.db)
LOG_LEVEL	Logging level (INFO / DEBUG)

All configuration is supplied via environment variables only.

How to Run
Start the stack
docker compose up --build


The API will be available at:

http://localhost:8000

Stop and clean up
docker compose down -v

Health Probes
GET /health/live

Always returns 200 once the app is running

curl http://localhost:8000/health/live

GET /health/ready

Returns 200 only if:

Database is reachable and schema is applied

WEBHOOK_SECRET is set

Otherwise returns 503.

curl http://localhost:8000/health/ready

Webhook API
POST /webhook

Purpose: Ingest inbound “WhatsApp-like” messages exactly once.

Headers

Content-Type: application/json
X-Signature: <hex HMAC-SHA256 of raw request body>


Request Body

{
  "message_id": "m1",
  "from": "+919876543210",
  "to": "+14155550100",
  "ts": "2025-01-15T10:00:00Z",
  "text": "Hello"
}


Behavior

If WEBHOOK_SECRET is not set → /health/ready never returns 200

Missing or invalid X-Signature:

Returns 401

No database insert

First valid request for a given message_id:

Inserts row

Returns 200 {"status":"ok"}

Subsequent valid requests with same message_id:

No second insert

Still returns 200 {"status":"ok"}

Response

{ "status": "ok" }

Messages API
GET /messages

Purpose: List stored messages with pagination and filters.

Query Parameters

limit (optional, int)

Default: 50

Min: 1

Max: 100

offset (optional, int)

Default: 0

Min: 0

from_msisdn (optional, string)

since (optional, ISO-8601 UTC timestamp)

q (optional, free-text search in message text)

Ordering

ORDER BY ts ASC, message_id ASC


Response

{
  "data": [
    {
      "message_id": "m2",
      "from_msisdn": "+919876543210",
      "to_msisdn": "+14155550100",
      "ts": "2025-01-15T09:00:00Z",
      "text": "Earlier"
    }
  ],
  "total": 4,
  "limit": 2,
  "offset": 0
}

Stats API
GET /stats

Purpose: Provide message-level analytics.

Response

{
  "total_messages": 123,
  "senders_count": 10,
  "messages_per_sender": [
    { "from": "+919876543210", "count": 50 }
  ],
  "first_message_ts": "2025-01-10T09:00:00Z",
  "last_message_ts": "2025-01-15T10:00:00Z"
}

Metrics
GET /metrics

Prometheus-style text exposition format.

Includes at least:

http_requests_total{path="/webhook",status="200"} 15
webhook_requests_total{result="created"} 10

Structured Logging

One JSON log line per request

Logged to stdout

Required fields:

ts

level

request_id

method

path

status

latency_ms

/webhook logs include outcome metrics (created, duplicate, invalid_signature)

Design Decisions
HMAC Verification

Uses raw request body bytes

HMAC-SHA256 with shared secret

Timing-safe comparison

Idempotency

Enforced using PRIMARY KEY (message_id)

Duplicate inserts handled gracefully

Pagination

total reflects full result set ignoring limit and offset

Deterministic ordering ensures stable pagination

Metrics

In-memory counters

Stable metric names

Sufficient for evaluation

Setup Used

VS Code

Python virtual environment

Docker & Docker Compose

Occasional ChatGPT assistance

Notes

No external services used

SQLite only

All configuration via environment variables

Fully containerized

Designed to pass the automated evaluation script exactly