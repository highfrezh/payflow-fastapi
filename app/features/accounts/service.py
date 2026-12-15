import uuid
import random
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.exceptions import AccountNotFoundError
from app.features.accounts.repository import AccountRepository
from app.features.accounts.schemas import AccountCreateRequest, DepositRequest
from app.features.accounts.models import Account
from app.features.accounts.exceptions import AccountAlreadyExistsError, UnauthorizedAccountAccessError
from app.core.models import Country
from app.core.exceptions import InvalidCountryError

class AccountService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = AccountRepository(session)

    async def _generate_account_number(self, country_code: str) -> str:
        country = await self.session.get(Country, country_code)
        if not country:
            raise InvalidCountryError(country_code)
        result = await self.session.execute(text("SELECT nextval('account_number_seq')"))
        suffix = f"{result.scalar_one():07d}"
        return f"{country.numeric_code}{suffix}"

    async def create_account(self, user_id: uuid.UUID, data: AccountCreateRequest) -> Account:
        # 1. Validate country
        if not await self.session.get(Country, data.country):
            raise InvalidCountryError(data.country)

        # 2. Duplicate check (per user + country)
        if await self.repo.get_by_user_country(user_id, data.country):
            raise AccountAlreadyExistsError()

        # 3. Generate number from the ACCOUNT's country, not the user's
        account_number = await self._generate_account_number(data.country)

        # 4. Create + commit
        account = await self.repo.create(user_id, data.country, account_number)
        await self.session.commit()
        await self.session.refresh(account)
        return account

    async def get_user_accounts(self, user_id: uuid.UUID) -> list[Account]:
        return await self.repo.get_all_by_user(user_id)

    async def get_account_details(self, user_id: uuid.UUID, account_id: uuid.UUID) -> Account:
        account = await self.repo.get_by_id(account_id)
        if not account:
            from app.core.exceptions import AccountNotFoundError
            raise AccountNotFoundError(str(account_id))
        
        # SECURITY CHECK: Ensure the account belongs to the requesting user
        if account.user_id != user_id:
            raise UnauthorizedAccountAccessError()
            
        return account

    async def deposit(self, user_id: uuid.UUID, data: DepositRequest) -> Account:
            account = await self.repo.get_by_user(user_id)
            if not account:
                raise AccountNotFoundError("source")
            account.balance += data.amount
            await self.session.commit()
            await self.session.refresh(account)
            return account

    