from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated

from app.core.database import get_db
from app.features.auth.service import AuthService
from app.features.auth.models import User
from app.features.auth.dependencies import get_current_user
from app.features.auth.schemas import (
    UserRegisterRequest, 
    UserLoginRequest, 
    UserResponse, 
    UserProfileResponse,
    TokenResponse,
    RefreshTokenRequest
)
from app.core.rate_limit import rate_limit_by_ip

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])

# --- Helper to get the Service ---
# This keeps our route signatures clean
def get_auth_service(db: Annotated[AsyncSession, Depends(get_db)]) -> AuthService:
    return AuthService(db)


# --- 1. Register ---
@router.post(
        "/register", 
        response_model=UserResponse, 
        status_code=status.HTTP_201_CREATED,
        dependencies=[Depends(rate_limit_by_ip(limit=3, window_seconds=60, bucket="auth.register")),],)
async def register(
    data: UserRegisterRequest,
    service: Annotated[AuthService, Depends(get_auth_service)]
):
    """
    Register a new user. 
    Returns the user profile (without the password).
    """
    return await service.register_user(data)


# --- 2. Login ---
@router.post(
        "/login", 
        response_model=TokenResponse,
        dependencies=[Depends(rate_limit_by_ip(limit=5, window_seconds=60, bucket="auth.login")),],)

async def login(
    data: UserLoginRequest,
    service: Annotated[AuthService, Depends(get_auth_service)]
):
    """
    Login with email and password.
    Returns an access token and a refresh token.
    """
    return await service.login_user(data)


# --- 3. Refresh Token ---
@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    data: RefreshTokenRequest,
    service: Annotated[AuthService, Depends(get_auth_service)]
):
    """
    Exchange a valid refresh token for a new access token and refresh token.
    """
    return await service.refresh_tokens(data.refresh_token)


# --- 4. Get Current User Profile ---
@router.get("/me", response_model=UserProfileResponse)
async def get_my_profile(
    current_user: Annotated[User, Depends(get_current_user)]
):
    """
    Get the profile of the currently logged-in user.
    Requires a valid Bearer access token in the Authorization header.
    """
    return current_user