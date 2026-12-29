from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.config import RATE_LIMIT, REDIS_URL, WINDOW_SECONDS
from app.limiter import SlidingWindowRateLimiter

app = FastAPI(title="Distributed Rate Limiter")
limiter = SlidingWindowRateLimiter(REDIS_URL, RATE_LIMIT, WINDOW_SECONDS)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/data")
def get_data(request: Request, response: Response):
    client_id = request.client.host if request.client else "unknown"
    allowed, remaining, retry_after = limiter.is_allowed(client_id)

    if not allowed:
        return JSONResponse(
            status_code=429,
            content={"detail": "Too Many Requests"},
            headers={
                "Retry-After": str(retry_after),
                "X-RateLimit-Limit": str(RATE_LIMIT),
                "X-RateLimit-Remaining": "0",
            },
        )

    response.headers["X-RateLimit-Limit"] = str(RATE_LIMIT)
    response.headers["X-RateLimit-Remaining"] = str(remaining)
    return {"message": "Request allowed", "remaining": remaining}