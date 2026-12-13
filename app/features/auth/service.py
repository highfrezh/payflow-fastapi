from sqlalchemy.ext.asyncio import AsyncSession
from app.core.exceptions import InvalidTokenError
from app.features.auth.repository import UserRepository
from app.features.auth.schemas import UserRegisterRequest, UserLoginRequest, TokenResponse
from app.features.auth.models import User
from app.features.auth.exceptions import EmailAlreadyRegisteredError, InvalidCredentialsError
from app.core.security import (get_password_hash, verify_password, create_access_token, create_refresh_token, decode_token)

class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = UserRepository(session)

    async def register_user(self, data: UserRegisterRequest) -> User:
        # 1. Check if email exists
        if await self.repo.get_by_email(data.email):
            raise EmailAlreadyRegisteredError(data.email)

        # 2. Hash password and create user
        hashed_pw = get_password_hash(data.password)
        new_user = await self.repo.create(data, hashed_pw)
        
        # 3. Commit to database
        await self.session.commit()
        await self.session.refresh(new_user)
        return new_user

    async def login_user(self, data: UserLoginRequest) -> TokenResponse:
        # 1. Find user
        user = await self.repo.get_by_email(data.email)
        if not user or not verify_password(data.password, user.hashed_password):
            raise InvalidCredentialsError()

        # 2. Generate tokens
        access_token = create_access_token(user.id)
        refresh_token = create_refresh_token(user.id)

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token
        )

    async def refresh_tokens(self, refresh_token: str) -> TokenResponse:
        # 1. Decode the token (ensuring it's actually a refresh token)
        user_id = decode_token(refresh_token, expected_type="refresh")
        
        # 2. Ensure user still exists and is active
        user = await self.repo.get_by_id(user_id)
        if not user or not user.is_active:
            raise InvalidTokenError()

        # 3. Issue new tokens (Token Rotation)
        new_access = create_access_token(user.id)
        new_refresh = create_refresh_token(user.id)

        return TokenResponse(
            access_token=new_access,
            refresh_token=new_refresh
        )