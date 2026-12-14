from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated
import uuid

from app.core.database import get_db
from app.features.accounts.service import AccountService
from app.features.accounts.schemas import AccountCreateRequest, AccountResponse
from app.features.auth.dependencies import get_current_user
from app.features.auth.models import User

router = APIRouter(prefix="/api/v1/accounts", tags=["Accounts"])

def get_account_service(db: Annotated[AsyncSession, Depends(get_db)]) -> AccountService:
    return AccountService(db)

@router.post("/", response_model=AccountResponse, status_code=status.HTTP_201_CREATED)
async def create_account(
    data: AccountCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[AccountService, Depends(get_account_service)]
):
    """Create a new account for the current user."""
    return await service.create_account(current_user.id, data)

@router.get("/", response_model=list[AccountResponse])
async def get_my_accounts(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[AccountService, Depends(get_account_service)]
):
    """List all accounts belonging to the current user."""
    return await service.get_user_accounts(current_user.id)

@router.get("/{account_id}", response_model=AccountResponse)
async def get_account(
    account_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[AccountService, Depends(get_account_service)]
):
    """Get details of a specific account."""
    return await service.get_account_details(current_user.id, account_id)