from unittest.mock import AsyncMock, MagicMock
import pytest

from app.features.transfers.service import TransferService
from app.features.accounts.service import AccountService


@pytest.fixture
def mock_session():
    """
    A session mock where async methods are awaitable and sync methods are not.
    Tests never touch a database.
    """
    s = MagicMock()
    s.commit = AsyncMock()
    s.flush = AsyncMock()
    s.rollback = AsyncMock()
    s.refresh = AsyncMock()
    s.execute = AsyncMock()
    s.get = AsyncMock()
    s.add = MagicMock()
    s.add_all = MagicMock()
    return s


@pytest.fixture
def transfer_service(mock_session):
    """TransferService with a mocked repository — tests pure business logic."""
    service = TransferService(mock_session)
    service.repo = AsyncMock()
    return service


@pytest.fixture
def account_service(mock_session):
    """AccountService with a mocked repository — tests deposit logic in isolation."""
    service = AccountService(mock_session)
    service.repo = AsyncMock()
    return service

@pytest.fixture(autouse=True)
def noop_cache(monkeypatch):
    """Tests never touch real Redis unless they explicitly override."""
    async def _get(key): return None
    async def _set(key, value, ttl): pass
    async def _delete(*keys): pass
    monkeypatch.setattr("app.core.cache.get_raw", _get)
    monkeypatch.setattr("app.core.cache.set_raw", _set)
    monkeypatch.setattr("app.core.cache.delete", _delete)