import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.features.accounts.models import Account, AccountStatus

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

    async def get_all_by_user(self, user_id: uuid.UUID) -> list[Account]:
        """Fetch all accounts belonging to a specific user."""
        stmt = select(Account).where(Account.user_id == user_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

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