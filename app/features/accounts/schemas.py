import uuid
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field
from app.features.accounts.models import AccountStatus

class AccountCreateRequest(BaseModel):
    country: str = Field(..., min_length=2, max_length=2, description="ISO 3166-1 alpha-2 code")

class AccountResponse(BaseModel):
    id: uuid.UUID
    country: str
    account_number: str
    currency: str
    balance: Decimal
    status: AccountStatus
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class DepositRequest(BaseModel):
    amount: Decimal = Field(..., gt=0, decimal_places=4)
    idempotency_key: str = Field(..., min_length=8, max_length=255)