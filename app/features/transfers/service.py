import uuid
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.exceptions import AccountNotFoundError
from app.features.transfers.exceptions import (
    InsufficientFundsError,
    SelfTransferError,
    CurrencyMismatchError,
)
from app.features.transfers.models import Transaction, LedgerEntry, EntryType
from app.features.transfers.repository import TransferRepository
from app.features.transfers.schemas import TransferRequest, TransferResponse
from app.features.notifications.models import OutboxEvent
from app.features.notifications.repository import OutboxRepository

class TransferService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = TransferRepository(session)
        self.outbox = OutboxRepository(session)

    async def execute_transfer(
        self, sender_id: uuid.UUID, data: TransferRequest
    ) -> TransferResponse:
        # 1. Idempotency check
        existing = await self.repo.get_transaction_by_idempotency_key(
            data.idempotency_key
        )
        if existing:
            return TransferResponse(
                transaction_id=existing.id,
                status=existing.status,
                amount=data.amount,
                source_account_number=data.source_account_number if hasattr(data, "source_account_number") else "",
                destination_account_number=data.destination_account_number,
                message="Transfer already processed (idempotent replay).",
            )

        # 2. Find the sender's account (one per user)
        sender_account_brief = await self.repo.get_account_by_user_id(sender_id)
        if not sender_account_brief:
            raise AccountNotFoundError("source")

        # 3. Reject self-transfer
        if sender_account_brief.account_number == data.destination_account_number:
            raise SelfTransferError()

        # 4. Lock both accounts atomically (in ID order to avoid deadlocks)
        locked = await self.repo.get_accounts_for_update(
            [sender_account_brief.account_number, data.destination_account_number]
        )
        by_number = {a.account_number: a for a in locked}

        source = by_number.get(sender_account_brief.account_number)
        destination = by_number.get(data.destination_account_number)

        if not source:
            raise AccountNotFoundError("source")
        if not destination:
            raise AccountNotFoundError(data.destination_account_number)

        # 5. Currency + balance rules
        if source.currency != destination.currency:
            raise CurrencyMismatchError()
        if source.balance < data.amount:
            raise InsufficientFundsError(
                details={
                    "required": str(data.amount),
                    "available": str(source.balance),
                }
            )

        # 6. Atomic double-entry
        source.balance -= data.amount
        destination.balance += data.amount

        txn = Transaction(idempotency_key=data.idempotency_key)
        self.repo.add_transaction(txn)
        await self.session.flush()  # generates txn.id

        entries = [
            LedgerEntry(
                transaction_id=txn.id,
                account_id=source.id,
                amount=data.amount,
                entry_type=EntryType.DEBIT,
            ),
            LedgerEntry(
                transaction_id=txn.id,
                account_id=destination.id,
                amount=data.amount,
                entry_type=EntryType.CREDIT,
            ),
        ]
        self.repo.add_entries(entries)

        # 6b. Queue the outbox event — same transaction as the transfer
        self.outbox.add(OutboxEvent(
            event_type="transfer.completed",
            payload={
                "transaction_id": str(txn.id),
                "source_account_number": source.account_number,
                "destination_account_number": destination.account_number,
                "amount": str(data.amount),
            },
        ))

        # 7. Commit atomically
        try:
            await self.session.commit()
        except IntegrityError:
            await self.session.rollback()
            # Unique idempotency key race — another request won
            existing = await self.repo.get_transaction_by_idempotency_key(
                data.idempotency_key
            )
            if existing:
                return TransferResponse(
                    transaction_id=existing.id,
                    status=existing.status,
                    amount=data.amount,
                    source_account_number=source.account_number,
                    destination_account_number=data.destination_account_number,
                    message="Transfer already processed (idempotent replay).",
                )
            raise

        await self.session.refresh(txn)
        return TransferResponse(
            transaction_id=txn.id,
            status=txn.status,
            amount=data.amount,
            source_account_number=source.account_number,
            destination_account_number=data.destination_account_number,
        )