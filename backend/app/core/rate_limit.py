import os
from functools import lru_cache

from fastapi import HTTPException, Request
from redis import Redis
from redis.exceptions import RedisError


@lru_cache(maxsize=4)
def redis_client(url: str):
    return Redis.from_url(url, socket_connect_timeout=2, socket_timeout=2)


def limit_authentication(request: Request):
    url = os.getenv("REDIS_URL")
    if not url:
        return
    host = request.client.host if request.client else "unknown"
    try:
        count = redis_client(url).eval(
            """
            local count = redis.call('INCR', KEYS[1])
            if count == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
            return count
            """,
            1,
            f"itam:auth:{host}",
            60,
        )
    except RedisError as exc:
        raise HTTPException(503, "Authentication is temporarily unavailable") from exc
    if count > 20:
        raise HTTPException(429, "Too many requests", headers={"Retry-After": "60"})
