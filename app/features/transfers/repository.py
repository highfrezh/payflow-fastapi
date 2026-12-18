from decimal import Decimal
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.accounts.models import Account
from app.features.transfers.models import Transaction, LedgerEntry
from sqlalchemy import select, func, and_
from sqlalchemy.orm import aliased


class TransferRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_transaction_by_idempotency_key(
        self, key: str
    ) -> Transaction | None:
        stmt = select(Transaction).where(Transaction.idempotency_key == key)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_account_by_user_id(self, user_id) -> Account | None:
        stmt = select(Account).where(Account.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_accounts_for_update(
        self, account_numbers: list[str]
    ) -> list[Account]:
        """
        Lock accounts in deterministic UUID order to prevent deadlocks when
        two opposite transfers (A->B and B->A) run concurrently.
        """
        stmt = (
            select(Account)
            .where(Account.account_number.in_(account_numbers))
            .order_by(Account.id)
            .with_for_update()
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    def add_transaction(self, txn: Transaction) -> None:
        self.session.add(txn)

    def add_entries(self, entries: list[LedgerEntry]) -> None:
        self.session.add_all(entries)

    async def get_history(
        self, account_id, limit: int, offset: int
    ):
        """
        One line per transaction involving this account.
        Self-joins ledger_entries to fetch the counterparty entry + account.
        Returns (rows, total_count).
        """
        other_entry = aliased(LedgerEntry)
        other_account = aliased(Account)

        stmt = (
            select(
                LedgerEntry.id.label("entry_id"),
                LedgerEntry.transaction_id,
                LedgerEntry.amount,
                LedgerEntry.entry_type,
                LedgerEntry.created_at,
                Transaction.status,
                other_account.account_number.label("counterparty_account_number"),
                other_account.is_system.label("counterparty_is_system"),
            )
            .join(Transaction, Transaction.id == LedgerEntry.transaction_id)
            .join(
                other_entry,
                and_(
                    other_entry.transaction_id == LedgerEntry.transaction_id,
                    other_entry.id != LedgerEntry.id,
                ),
            )
            .join(other_account, other_account.id == other_entry.account_id)
            .where(LedgerEntry.account_id == account_id)
            .order_by(LedgerEntry.created_at.desc(), LedgerEntry.id.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = (await self.session.execute(stmt)).all()

        count_stmt = (
            select(func.count())
            .select_from(LedgerEntry)
            .where(LedgerEntry.account_id == account_id)
        )
        total = (await self.session.execute(count_stmt)).scalar_one()

        return rows, total

    async def get_transaction_for_account(
        self, transaction_id, account_id
    ):
        """Same joined shape as history, filtered to one transaction."""
        other_entry = aliased(LedgerEntry)
        other_account = aliased(Account)

        stmt = (
            select(
                LedgerEntry.id.label("entry_id"),
                LedgerEntry.transaction_id,
                LedgerEntry.amount,
                LedgerEntry.entry_type,
                LedgerEntry.created_at,
                Transaction.status,
                other_account.account_number.label("counterparty_account_number"),
                other_account.is_system.label("counterparty_is_system"),
            )
            .join(Transaction, Transaction.id == LedgerEntry.transaction_id)
            .join(
                other_entry,
                and_(
                    other_entry.transaction_id == LedgerEntry.transaction_id,
                    other_entry.id != LedgerEntry.id,
                ),
            )
            .join(other_account, other_account.id == other_entry.account_id)
            .where(
                LedgerEntry.account_id == account_id,
                LedgerEntry.transaction_id == transaction_id,
            )
            .limit(1)
        )
        return (await self.session.execute(stmt)).first()