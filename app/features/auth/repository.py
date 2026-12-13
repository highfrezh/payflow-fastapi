from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import uuid

from app.features.auth.models import User
from app.features.auth.schemas import UserRegisterRequest

class UserRepository:
    def __init__(self, session: AsyncSession):
        # The session is injected by FastAPI via the get_db dependency
        self.session = session

    async def get_by_email(self, email: str) -> User | None:
        """Fetch a user by their email address."""
        stmt = select(User).where(User.email == email)
        result = await self.session.execute(stmt)
        # Returns the User object, or None if not found
        return result.scalar_one_or_none()

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """Fetch a user by their UUID."""
        stmt = select(User).where(User.id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(self, data: UserRegisterRequest, hashed_password: str) -> User:
        """Insert a new user into the database."""
        new_user = User(
            email=data.email,
            full_name=data.full_name,
            hashed_password=hashed_password,
            phone_number=data.phone_number,
            # Defaults from your model will apply (role=CUSTOMER, is_active=True)
        )
        
        self.session.add(new_user)
        
        # flush() sends the INSERT to PostgreSQL to generate the UUID and Timestamps.
        # It does NOT commit yet. The commit happens in the service layer.
        await self.session.flush()
        
        return new_user

    async def update(self, user: User, update_data: dict) -> User:
        """Update an existing user's profile."""
        for key, value in update_data.items():
            setattr(user, key, value)
            
        await self.session.flush()
        return user