from redis.asyncio import Redis
from app.core.config import settings

# One shared client for the whole process.
# Connection pool is managed internally by redis-py.
redis_client: Redis = Redis.from_url(
    settings.REDIS_URL,
    encoding="utf-8",
    decode_responses=True,   # returns str instead of bytes
)