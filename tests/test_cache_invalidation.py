from decimal import Decimal
from unittest.mock import MagicMock
import uuid

import pytest

from app.features.accounts.schemas import DepositRequest


@pytest.mark.asyncio
async def test_deposit_invalidates_accounts_cache(account_service, monkeypatch):
    calls = []

    async def fake_delete(*keys):
        calls.extend(keys)

    monkeypatch.setattr("app.core.cache.delete", fake_delete)

    user_id = uuid.uuid4()
    user_account = MagicMock()
    user_account.id = uuid.uuid4()
    user_account.user_id = user_id
    user_account.account_number = "5660000001"
    user_account.currency = "UAD"
    user_account.balance = Decimal("0")
    user_account.is_system = False

    clearing = MagicMock()
    clearing.id = uuid.uuid4()
    clearing.user_id = uuid.uuid4()
    clearing.account_number = "0000000000"
    clearing.balance = Decimal("0")
    clearing.is_system = True

    account_service.repo.get_transaction_by_idempotency_key.return_value = None
    account_service.repo.get_accounts_for_deposit_lock.return_value = [
        user_account, clearing,
    ]
    account_service.repo.add_transaction = MagicMock(
        side_effect=lambda txn: setattr(txn, "id", uuid.uuid4()) or txn
    )
    account_service.repo.add_ledger_entries = MagicMock()

    await account_service.deposit(
        user_id,
        DepositRequest(amount=Decimal("500"), idempotency_key="cache-test-0001"),
    )

    assert f"cache:accounts:{user_id}" in calls