from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.accounts.models import Account
from app.features.transfers.models import Transaction, LedgerEntry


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