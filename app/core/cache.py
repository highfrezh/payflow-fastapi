"""Cache-aside helpers on top of the existing Redis client.

Every function fails open: if Redis is unreachable, callers get a cache
miss (`get_raw -> None`) and the request falls back to PostgreSQL.
"""

import logging

from redis.exceptions import RedisError

from app.core.redis import redis_client

logger = logging.getLogger("payflow.cache")


async def get_raw(key: str) -> str | None:
    try:
        return await redis_client.get(key)
    except RedisError:
        logger.warning("cache get failed key=%s — falling back to DB", key)
        return None


async def set_raw(key: str, value: str, ttl: int) -> None:
    try:
        await redis_client.set(key, value, ex=ttl)
    except RedisError:
        logger.warning("cache set failed key=%s", key)


async def delete(*keys: str) -> None:
    if not keys:
        return
    try:
        await redis_client.delete(*keys)
    except RedisError:
        logger.warning("cache delete failed keys=%s", keys)