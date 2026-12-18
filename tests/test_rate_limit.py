from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from redis.exceptions import RedisError

from app.core.exceptions import RateLimitError
from app.core.rate_limit import _check


@pytest.mark.asyncio
async def test_rate_limit_allows_under_limit():
    """Counter at 3, limit 5 → no exception."""
    fake_redis = MagicMock()
    fake_redis.eval = AsyncMock(return_value=3)
    fake_redis.ttl = AsyncMock(return_value=30)

    with patch("app.core.rate_limit.redis_client", fake_redis):
        # no exception expected
        await _check("rl:test:key", limit=5, window_seconds=60)


@pytest.mark.asyncio
async def test_rate_limit_blocks_over_limit():
    """Counter at 6, limit 5 → RateLimitError with details."""
    fake_redis = MagicMock()
    fake_redis.eval = AsyncMock(return_value=6)
    fake_redis.ttl = AsyncMock(return_value=42)

    with patch("app.core.rate_limit.redis_client", fake_redis):
        with pytest.raises(RateLimitError) as exc:
            await _check("rl:test:key", limit=5, window_seconds=60)

    assert exc.value.status_code == 429
    assert exc.value.error_code == "RATE_LIMIT_EXCEEDED"
    assert exc.value.retryable is True
    assert exc.value.details["limit"] == 5
    assert exc.value.details["window_seconds"] == 60
    assert exc.value.details["retry_after_seconds"] == 42


@pytest.mark.asyncio
async def test_rate_limit_fails_open_on_redis_error():
    """Redis is down → the request must NOT be blocked."""
    fake_redis = MagicMock()
    fake_redis.eval = AsyncMock(side_effect=RedisError("redis unreachable"))

    with patch("app.core.rate_limit.redis_client", fake_redis):
        # no exception — fail open
        await _check("rl:test:key", limit=5, window_seconds=60)