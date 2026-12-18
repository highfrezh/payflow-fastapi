import uuid
import json
from app.core import cache
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.exceptions import AccountNotFoundError
from app.features.accounts.repository import AccountRepository
from app.features.accounts.schemas import AccountCreateRequest, DepositRequest, AccountResponse
from app.features.accounts.models import Account
from app.features.accounts.exceptions import AccountAlreadyExistsError, UnauthorizedAccountAccessError
from app.core.models import Country
from app.features.accounts.models import Account
from app.core.exceptions import InvalidCountryError
from app.features.transfers.models import Transaction, LedgerEntry, EntryType

ACCOUNTS_CACHE_TTL_SECONDS = 60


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
        # 5. Invalidate cache for this user
        await cache.delete(f"cache:accounts:{user_id}")
        return account

    # async def get_user_accounts(self, user_id: uuid.UUID) -> list[Account]:
    #     return await self.repo.get_all_by_user(user_id)

    async def get_user_accounts(self, user_id: uuid.UUID) -> list[AccountResponse]:
        key = f"cache:accounts:{user_id}"

        # 1. Try the cache first (fast path)
        raw = await cache.get_raw(key)
        if raw is not None:
            return [AccountResponse.model_validate(item) for item in json.loads(raw)]

        # 2. Miss → read PostgreSQL
        account = await self.repo.get_by_user(user_id)   # adapt if yours is get_all_by_user
        accounts = [account] if account else []

        # 3. Serialize to the API shape and cache it
        responses = [AccountResponse.model_validate(a) for a in accounts]
        await cache.set_raw(
            key,
            json.dumps([r.model_dump(mode="json") for r in responses]),
            ACCOUNTS_CACHE_TTL_SECONDS,
        )
        return responses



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
        # 1. Idempotency — delegated to repository
        if await self.repo.get_transaction_by_idempotency_key(data.idempotency_key):
            account = await self.repo.get_by_user(user_id)
            if not account:
                raise AccountNotFoundError("source")
            return account

        # 2. Lock both accounts — delegated to repository
        rows = await self.repo.get_accounts_for_deposit_lock(user_id)
        user_account = next((a for a in rows if a.user_id == user_id), None)
        clearing = next((a for a in rows if a.is_system), None)

        if not user_account:
            raise AccountNotFoundError("source")
        if not clearing:
            raise RuntimeError("Clearing account not seeded.")

        # 3. Business logic: balances change here (service owns the rule)
        clearing.balance -= data.amount
        user_account.balance += data.amount

        # 4. Create Transaction + entries — delegated to repository
        txn = Transaction(idempotency_key=data.idempotency_key)
        self.repo.add_transaction(txn)
        await self.session.flush()   # service needs txn.id for the entries

        self.repo.add_ledger_entries([
            LedgerEntry(
                transaction_id=txn.id,
                account_id=clearing.id,
                amount=data.amount,
                entry_type=EntryType.DEBIT,
            ),
            LedgerEntry(
                transaction_id=txn.id,
                account_id=user_account.id,
                amount=data.amount,
                entry_type=EntryType.CREDIT,
            ),
        ])

        # 5. Commit — service owns the transaction boundary
        try:
            await self.session.commit()
        except IntegrityError:
            await self.session.rollback()
            account = await self.repo.get_by_user(user_id)
            if not account:
                raise AccountNotFoundError("source")
            return account

        await self.session.refresh(user_account)
        await cache.delete(f"cache:accounts:{user_id}")
        return user_account

    