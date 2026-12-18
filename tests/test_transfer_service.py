from decimal import Decimal
from unittest.mock import MagicMock
import uuid
import pytest

from app.features.transfers.schemas import TransferRequest
from app.features.transfers.exceptions import (
    InsufficientFundsError,
    SelfTransferError,
    CurrencyMismatchError,
)


def make_account(*, user_id, account_number, balance, currency="UAD"):
    """Build a fake Account with just the attributes the service reads."""
    from unittest.mock import MagicMock
    a = MagicMock()
    a.id = uuid.uuid4()
    a.user_id = user_id
    a.account_number = account_number
    a.balance = Decimal(balance)
    a.currency = currency
    a.is_system = False
    return a


def make_transfer_request(*, destination, amount, key="test-key-000001"):
    return TransferRequest(
        destination_account_number=destination,
        amount=Decimal(amount),
        idempotency_key=key,
    )


@pytest.mark.asyncio
async def test_insufficient_funds(transfer_service):
    sender_id = uuid.uuid4()
    source = make_account(
        user_id=sender_id, account_number="5660000001", balance="100"
    )
    dest = make_account(
        user_id=uuid.uuid4(), account_number="4040000002", balance="0"
    )

    transfer_service.repo.get_transaction_by_idempotency_key.return_value = None
    transfer_service.repo.get_account_by_user_id.return_value = source
    transfer_service.repo.get_accounts_for_update.return_value = [source, dest]

    req = make_transfer_request(destination="4040000002", amount="250")

    with pytest.raises(InsufficientFundsError) as exc_info:
        await transfer_service.execute_transfer(sender_id, req)

    assert exc_info.value.details["required"] == "250"
    assert exc_info.value.details["available"] == "100"
    # No commit must have happened
    transfer_service.session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_self_transfer_rejected(transfer_service):
    sender_id = uuid.uuid4()
    source = make_account(
        user_id=sender_id, account_number="5660000001", balance="500"
    )

    transfer_service.repo.get_transaction_by_idempotency_key.return_value = None
    transfer_service.repo.get_account_by_user_id.return_value = source

    req = make_transfer_request(destination="5660000001", amount="50")

    with pytest.raises(SelfTransferError):
        await transfer_service.execute_transfer(sender_id, req)


@pytest.mark.asyncio
async def test_currency_mismatch(transfer_service):
    sender_id = uuid.uuid4()
    source = make_account(
        user_id=sender_id, account_number="5660000001",
        balance="500", currency="UAD"
    )
    dest = make_account(
        user_id=uuid.uuid4(), account_number="4040000002",
        balance="0", currency="USD"
    )

    transfer_service.repo.get_transaction_by_idempotency_key.return_value = None
    transfer_service.repo.get_account_by_user_id.return_value = source
    transfer_service.repo.get_accounts_for_update.return_value = [source, dest]

    req = make_transfer_request(destination="4040000002", amount="50")

    with pytest.raises(CurrencyMismatchError):
        await transfer_service.execute_transfer(sender_id, req)


@pytest.mark.asyncio
async def test_successful_transfer_moves_money(transfer_service):
    from unittest.mock import MagicMock
    from app.features.transfers.models import TransactionStatus

    sender_id = uuid.uuid4()
    source = make_account(
        user_id=sender_id, account_number="5660000001", balance="1000"
    )
    dest = make_account(
        user_id=uuid.uuid4(), account_number="4040000002", balance="0"
    )

    transfer_service.repo.get_transaction_by_idempotency_key.return_value = None
    transfer_service.repo.get_account_by_user_id.return_value = source
    transfer_service.repo.get_accounts_for_update.return_value = [source, dest]

    # The service calls these two synchronously (no await) — must be MagicMock,
    # not the AsyncMock that `repo = AsyncMock()` created for the whole repo.
    transfer_service.repo.add_transaction = MagicMock()
    transfer_service.repo.add_entries = MagicMock()

    # Simulate what session.flush() would do in production:
    # populate DB-side defaults on the Transaction object.
    def _apply_txn_defaults(txn):
        if txn.id is None:
            txn.id = uuid.uuid4()
        if txn.status is None:
            txn.status = TransactionStatus.COMPLETED

    transfer_service.repo.add_transaction.side_effect = _apply_txn_defaults

    req = make_transfer_request(destination="4040000002", amount="250")
    response = await transfer_service.execute_transfer(sender_id, req)

    # Balances changed correctly
    assert source.balance == Decimal("750")
    assert dest.balance == Decimal("250")

    # Two ledger entries were added
    entries = transfer_service.repo.add_entries.call_args.args[0]
    assert len(entries) == 2
    debit = next(e for e in entries if e.entry_type.value == "debit")
    credit = next(e for e in entries if e.entry_type.value == "credit")
    assert debit.account_id == source.id
    assert credit.account_id == dest.id
    assert debit.amount == Decimal("250")
    assert credit.amount == Decimal("250")

    # Outbox event queued
    transfer_service.session.add.assert_called()

    # Commit happened
    transfer_service.session.commit.assert_awaited_once()

    # Response reflects the transaction
    assert response.amount == Decimal("250")
    assert response.transaction_id is not None
    assert response.status == TransactionStatus.COMPLETED

@pytest.mark.asyncio
async def test_idempotent_replay_does_not_move_money(transfer_service):
    """Same idempotency key → return existing, never touch balances."""
    sender_id = uuid.uuid4()
    source = make_account(
        user_id=sender_id, account_number="5660000001", balance="1000"
    )
    existing_txn = MagicMock()
    existing_txn.id = uuid.uuid4()
    from app.features.transfers.models import TransactionStatus
    existing_txn.status = TransactionStatus.COMPLETED

    transfer_service.repo.get_transaction_by_idempotency_key.return_value = existing_txn

    req = make_transfer_request(destination="4040000002", amount="250")
    response = await transfer_service.execute_transfer(sender_id, req)

    # No balance change on source
    assert source.balance == Decimal("1000")
    # No locks requested (idempotency short-circuit before locking)
    transfer_service.repo.get_accounts_for_update.assert_not_called()
    # Response references the original transaction
    assert response.transaction_id == existing_txn.id