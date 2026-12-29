import logging
import math
import time
import uuid

import redis

logger = logging.getLogger(__name__)

SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now = ARGV[1]
local window_start = ARGV[2]
local limit = tonumber(ARGV[3])
local window = tonumber(ARGV[4])
local member = ARGV[5]

redis.call('ZREMRANGEBYSCORE', key, 0, window_start)
local count = redis.call('ZCARD', key)

if count < limit then
    redis.call('ZADD', key, now, member)
    redis.call('EXPIRE', key, window)
    return {1, limit - count - 1, now}
end

local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
return {0, 0, oldest[2] or now}
"""


class SlidingWindowRateLimiter:
    def __init__(self, redis_url: str, limit: int, window_seconds: int):
        self.redis = redis.from_url(
            redis_url,
            decode_responses=True,
            socket_timeout=1,
            socket_connect_timeout=1,
        )
        self.limit = limit
        self.window_seconds = window_seconds
        self.script = self.redis.register_script(SLIDING_WINDOW_LUA)

    def is_allowed(self, client_id: str) -> tuple[bool, int, int]:
        key = f"rate_limit:{client_id}"
        now = time.time()
        member = f"{now}:{uuid.uuid4()}"

        try:
            allowed, remaining, oldest_ts = self.script(
                keys=[key],
                args=[
                    now,
                    now - self.window_seconds,
                    self.limit,
                    self.window_seconds,
                    member,
                ],
            )
        except redis.RedisError:
            logger.exception("Redis error, rate limiter failing open")
            return True, self.limit, 0

        if allowed:
            return True, remaining, 0

        retry_after = max(
            1, math.ceil(self.window_seconds - (now - float(oldest_ts)))
        )
        return False, 0, retry_after