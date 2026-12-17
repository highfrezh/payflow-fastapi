"""
Redis-backed fixed-window rate limiter.

Two factories:
  - rate_limit_by_ip(...)   -> for unauthenticated endpoints (login, register)
  - rate_limit_by_user(...) -> for authenticated endpoints (transfers, deposits)

Each call increments a Redis counter keyed by the scope identifier + bucket.
If the counter exceeds the limit, raises RateLimitError (429).
"""

import logging
from typing import Callable

from fastapi import Depends, Request
from redis.exceptions import RedisError

from app.core.exceptions import RateLimitError
from app.core.redis import redis_client
from app.features.auth.dependencies import get_current_user
from app.features.auth.models import User

logger = logging.getLogger("payflow.rate_limit")

# Fixed-window, atomic:
#   - INCR the key
#   - If this was the first hit in the window, set TTL
#   - Return the new counter value
# Running it as a Lua script guarantees INCR and EXPIRE happen atomically —
# no other Redis command can interleave between them.
_LUA_FIXED_WINDOW = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return current
"""


async def _check(key: str, limit: int, window_seconds: int) -> None:
    """Increment the counter for `key`; raise if over limit."""
    try:
        count = await redis_client.eval(
            _LUA_FIXED_WINDOW, 1, key, window_seconds
        )
    except RedisError:
        # Fail open — a rate-limiter outage must not take the API down.
        logger.warning("Redis unavailable — failing open for key=%s", key)
        return

    if int(count) > limit:
        ttl = await redis_client.ttl(key)
        retry_after = ttl if ttl and ttl > 0 else window_seconds
        raise RateLimitError(
            limit=limit,
            window_seconds=window_seconds,
            retry_after=retry_after,
        )


def rate_limit_by_ip(limit: int, window_seconds: int, bucket: str) -> Callable:
    """Rate limiter scoped to the client IP address."""
    async def dependency(request: Request) -> None:
        ip = request.client.host if request.client else "unknown"
        key = f"rl:ip:{ip}:{bucket}"
        await _check(key, limit, window_seconds)
    return dependency


def rate_limit_by_user(limit: int, window_seconds: int, bucket: str) -> Callable:
    """Rate limiter scoped to the authenticated user."""
    async def dependency(
        current_user: User = Depends(get_current_user),
    ) -> None:
        key = f"rl:user:{current_user.id}:{bucket}"
        await _check(key, limit, window_seconds)
    return dependency