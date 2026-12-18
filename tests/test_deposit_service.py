from decimal import Decimal
from unittest.mock import MagicMock
import uuid

import pytest

from app.core.exceptions import AccountNotFoundError
from app.features.accounts.schemas import DepositRequest


def _make_account(*, user_id, account_number, balance, is_system=False):
    a = MagicMock()
    a.id = uuid.uuid4()
    a.user_id = user_id
    a.account_number = account_number
    a.currency = "UAD"
    a.balance = Decimal(balance)
    a.is_system = is_system
    return a


def _make_deposit_request(*, amount, key="dep-test-000001"):
    return DepositRequest(amount=Decimal(amount), idempotency_key=key)


def _apply_txn_defaults(txn):
    """Simulate what session.flush() would do — populate DB defaults."""
    if txn.id is None:
        txn.id = uuid.uuid4()


@pytest.mark.asyncio
async def test_deposit_moves_money_from_clearing_to_user(account_service, mock_session):
    user_id = uuid.uuid4()
    user_account = _make_account(
        user_id=user_id, account_number="5660000001", balance="0"
    )
    clearing = _make_account(
        user_id=uuid.uuid4(), account_number="0000000000",
        balance="0", is_system=True,
    )

    account_service.repo.get_transaction_by_idempotency_key.return_value = None
    account_service.repo.get_accounts_for_deposit_lock.return_value = [
        user_account, clearing,
    ]
    account_service.repo.add_transaction = MagicMock(side_effect=_apply_txn_defaults)
    account_service.repo.add_ledger_entries = MagicMock()

    req = _make_deposit_request(amount="500")
    result = await account_service.deposit(user_id, req)

    # Balances: user +500, clearing -500
    assert user_account.balance == Decimal("500")
    assert clearing.balance == Decimal("-500")

    # Two ledger entries: DEBIT clearing, CREDIT user
    entries = account_service.repo.add_ledger_entries.call_args.args[0]
    assert len(entries) == 2
    debit = next(e for e in entries if e.entry_type.value == "debit")
    credit = next(e for e in entries if e.entry_type.value == "credit")
    assert debit.account_id == clearing.id
    assert credit.account_id == user_account.id
    assert debit.amount == Decimal("500")
    assert credit.amount == Decimal("500")

    # Commit called once
    mock_session.commit.assert_awaited_once()

    # Returned the user's account
    assert result is user_account


@pytest.mark.asyncio
async def test_deposit_idempotent_replay(account_service):
    user_id = uuid.uuid4()
    user_account = _make_account(
        user_id=user_id, account_number="5660000001", balance="500"
    )

    existing_txn = MagicMock()
    existing_txn.id = uuid.uuid4()

    account_service.repo.get_transaction_by_idempotency_key.return_value = existing_txn
    account_service.repo.get_by_user.return_value = user_account

    req = _make_deposit_request(amount="500")
    result = await account_service.deposit(user_id, req)

    # Balance unchanged
    assert user_account.balance == Decimal("500")
    # Short-circuited — no locking, no ledger write, no commit
    account_service.repo.get_accounts_for_deposit_lock.assert_not_called()
    account_service.repo.add_ledger_entries.assert_not_called()
    account_service.session.commit.assert_not_awaited()
    assert result is user_account


@pytest.mark.asyncio
async def test_deposit_without_user_account(account_service):
    user_id = uuid.uuid4()

    account_service.repo.get_transaction_by_idempotency_key.return_value = None
    account_service.repo.get_accounts_for_deposit_lock.return_value = []

    req = _make_deposit_request(amount="500")
    with pytest.raises(AccountNotFoundError):
        await account_service.deposit(user_id, req)


@pytest.mark.asyncio
async def test_deposit_without_clearing_account(account_service):
    user_id = uuid.uuid4()
    user_account = _make_account(
        user_id=user_id, account_number="5660000001", balance="0"
    )

    account_service.repo.get_transaction_by_idempotency_key.return_value = None
    account_service.repo.get_accounts_for_deposit_lock.return_value = [user_account]

    req = _make_deposit_request(amount="500")
    with pytest.raises(RuntimeError, match="Clearing account not seeded"):
        await account_service.deposit(user_id, req)