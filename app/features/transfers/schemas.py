import uuid
from decimal import Decimal
from pydantic import BaseModel, Field
from app.features.transfers.models import TransactionStatus


class TransferRequest(BaseModel):
    destination_account_number: str = Field(..., min_length=10, max_length=10)
    amount: Decimal = Field(..., gt=0, decimal_places=4)
    idempotency_key: str = Field(..., min_length=8, max_length=255)


class TransferResponse(BaseModel):
    transaction_id: uuid.UUID
    status: TransactionStatus
    amount: Decimal
    source_account_number: str
    destination_account_number: str
    message: str = "Transfer successful"

