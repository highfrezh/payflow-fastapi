from typing import Annotated
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.features.auth.dependencies import get_current_user
from app.features.auth.models import User
from app.features.transfers.schemas import TransferRequest, TransferResponse
from app.features.transfers.service import TransferService
from app.features.accounts.service import AccountService
from app.features.accounts.schemas import AccountResponse, DepositRequest
from app.features.accounts.router import get_account_service
from app.core.rate_limit import rate_limit_by_user

router = APIRouter(prefix="/api/v1/transfers", tags=["Transfers"])


def get_transfer_service(
    db: Annotated[AsyncSession, Depends(get_db)]
) -> TransferService:
    return TransferService(db)


@router.post(
        "/", 
        response_model=TransferResponse, 
        status_code=status.HTTP_200_OK,
        dependencies=[Depends(rate_limit_by_user(limit=10, window_seconds=60, bucket="transfers")),],)
async def make_transfer(
    data: TransferRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TransferService, Depends(get_transfer_service)],
):
    return await service.execute_transfer(current_user.id, data)

# In production this would be an external webhook or payment rail confirmation — here it’s just sandbox funding.
@router.post(
        "/deposit", 
        response_model=AccountResponse,
        status_code=status.HTTP_200_OK,
        dependencies=[Depends(rate_limit_by_user(limit=10, window_seconds=60, bucket="deposits")),],)
async def deposit(
    data: DepositRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[AccountService, Depends(get_account_service)],
):
    return await service.deposit(current_user.id, data)
