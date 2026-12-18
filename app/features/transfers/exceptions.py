from fastapi import status
from app.core.exceptions import DomainError, ResourceNotFoundError


class InsufficientFundsError(DomainError):
    status_code = status.HTTP_400_BAD_REQUEST
    error_code = "INSUFFICIENT_FUNDS"
    message = "Insufficient balance for this transfer."


class SelfTransferError(DomainError):
    status_code = status.HTTP_400_BAD_REQUEST
    error_code = "SELF_TRANSFER"
    message = "Cannot transfer to the same account."


class CurrencyMismatchError(DomainError):
    status_code = status.HTTP_400_BAD_REQUEST
    error_code = "CURRENCY_MISMATCH"
    message = "Source and destination accounts must use the same currency."


class DuplicateTransferError(DomainError):
    status_code = status.HTTP_409_CONFLICT
    error_code = "DUPLICATE_TRANSFER"
    message = "A transfer with this idempotency key was already processed."

class TransactionNotFoundError(ResourceNotFoundError):
    error_code = "TRANSACTION_NOT_FOUND"

    def __init__(self, transaction_id: str | None = None):
        super().__init__("Transaction", transaction_id)