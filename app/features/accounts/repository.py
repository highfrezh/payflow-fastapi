import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.features.accounts.models import Account, AccountStatus
from app.features.transfers.models import Transaction, LedgerEntry

class AccountRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, account_id: uuid.UUID) -> Account | None:
        stmt = select(Account).where(Account.id == account_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_user_country(self, user_id: uuid.UUID, country: str) -> Account | None:
        stmt = select(Account).where(
            Account.user_id == user_id,
            Account.country == country,
            Account.status == AccountStatus.ACTIVE,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    # async def get_all_by_user(self, user_id: uuid.UUID) -> list[Account]:
    #     """Fetch all accounts belonging to a specific user."""
    #     stmt = select(Account).where(Account.user_id == user_id)
    #     result = await self.session.execute(stmt)
    #     return list(result.scalars().all())

    async def create(self, user_id: uuid.UUID, country: str, account_number: str) -> Account:
        new_account = Account(
            user_id=user_id,
            country=country,
            account_number=account_number,
        )
        self.session.add(new_account)
        await self.session.flush()
        return new_account

    async def get_by_user(self, user_id: uuid.UUID) -> Account | None:
        stmt = select(Account).where(Account.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


    async def get_transaction_by_idempotency_key(self, key: str) -> Transaction | None:
        stmt = select(Transaction).where(Transaction.idempotency_key == key)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_accounts_for_deposit_lock(self, user_id) -> list[Account]:
        """Lock the user's account and the system clearing account in ID order."""
        stmt = (
            select(Account)
            .where((Account.user_id == user_id) | (Account.is_system.is_(True)))
            .order_by(Account.id)
            .with_for_update()
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    def add_transaction(self, txn: Transaction) -> None:
        self.session.add(txn)

    def add_ledger_entries(self, entries: list[LedgerEntry]) -> None:
        self.session.add_all(entries)