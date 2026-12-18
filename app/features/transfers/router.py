from typing import Annotated
import uuid
from fastapi import Query
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.features.auth.dependencies import get_current_user
from app.features.auth.models import User
from app.features.transfers.schemas import TransferRequest, TransferResponse,TransactionHistoryPage, TransactionHistoryItem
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

@router.get(
    "/",
    response_model=TransactionHistoryPage,
    dependencies=[
        Depends(rate_limit_by_user(limit=60, window_seconds=60, bucket="transfers.history")),
    ],
)
async def list_transaction_history(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TransferService, Depends(get_transfer_service)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return await service.get_history(current_user.id, page, page_size)


@router.get(
    "/{transaction_id}",
    response_model=TransactionHistoryItem,
    dependencies=[
        Depends(rate_limit_by_user(limit=60, window_seconds=60, bucket="transfers.history")),
    ],
)
async def get_transaction_detail(
    transaction_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TransferService, Depends(get_transfer_service)],
):
    return await service.get_transaction_detail(current_user.id, transaction_id)