import uuid
from decimal import Decimal
from pydantic import BaseModel, Field
from app.features.transfers.models import TransactionStatus
from typing import Literal
from datetime import datetime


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

class TransactionHistoryItem(BaseModel):
    transaction_id: uuid.UUID
    entry_id: uuid.UUID
    direction: Literal["in", "out"]      # in = credit, out = debit
    kind: Literal["transfer", "deposit"]
    amount: Decimal
    counterparty_account_number: str | None
    status: TransactionStatus
    created_at: datetime


class TransactionHistoryPage(BaseModel):
    items: list[TransactionHistoryItem]
    total: int
    page: int
    page_size: int
