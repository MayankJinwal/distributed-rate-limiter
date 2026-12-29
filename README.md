# Distributed Rate Limiter

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7%20%7C%208-DC382D?logo=redis&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

A Sliding Window Log rate limiter built with **FastAPI**, **Redis**, an atomic **Lua script**, and **Docker Compose**.

## Design Highlights

- **Sliding Window Log:** Uses Redis sorted sets (`ZSET`) to avoid the boundary bursts common in fixed window counters.
- **Atomic execution:** Cleanup, count, insert, and expiry run inside a single Lua script, so concurrent requests cannot slip between the check and the write.
- **Fail-open resilience:** On a `redis.RedisError` (with `1s` socket timeouts), requests are allowed and the error is logged — prioritizing availability over strict enforcement.
- **Rate-limit headers:** Returns `X-RateLimit-Limit` and `X-RateLimit-Remaining` (a common, non-standard convention), plus `Retry-After` on `429 Too Many Requests`.

## Architecture

```text
distributed-rate-limiter/
├── app/
│   ├── config.py        # REDIS_URL, RATE_LIMIT, WINDOW_SECONDS
│   ├── limiter.py       # SlidingWindowRateLimiter + atomic Lua script
│   └── main.py          # FastAPI app (/health, /api/data)
├── Dockerfile
├── docker-compose.yml   # FastAPI + Redis (with healthcheck)
└── requirements.txt
```

## Quick Start

### Option A: Docker Compose (recommended)

 ```bash
 docker compose up --build
 ```

### Option B: Local (macOS with Homebrew)

```bash
brew install redis
brew services start redis
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## API

| Endpoint | Rate limited | Description |
|---|---|---|
| `GET /health` | No | Process liveness only; does not check Redis |
| `GET /api/data` | Yes, 5 requests per 60s by default | Sample protected endpoint |

## Burst Test

```bash
for i in {1..7}; do
  curl -s -i http://localhost:8000/api/data
  echo
done
```

Expected behaviour with default settings, Redis running and no requests in the previous 60s:

| Request | Status | Result |
|---|---|---|
| 1 to 5 | `200 OK` | `remaining` counts down from 4 to 0 |
| 6 and 7 | `429 Too Many Requests` | `retry-after` of about 60 seconds |

## Known Trade-offs and Limitations

- **Memory vs accuracy:** one Redis entry is stored per allowed request, which costs more memory than Token Bucket or Sliding Window Counter at high limits.
- **Client identification:** uses `request.client.host`. Behind a reverse proxy, configure trusted proxy headers or use API keys. Do not trust `X-Forwarded-For` from arbitrary clients.
- **Clock source:** timestamps come from the app server, so clock drift between instances affects accuracy.
- **Fail-open:** rate limiting is disabled while Redis is unavailable.
