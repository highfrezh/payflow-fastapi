from fastapi import status
from app.core.exceptions import DomainError

class AccountAlreadyExistsError(DomainError):
    status_code = status.HTTP_409_CONFLICT
    error_code = "ACCOUNT_ALREADY_EXISTS"
    message = "User already has an active account for this currency."

class UnauthorizedAccountAccessError(DomainError):
    status_code = status.HTTP_403_FORBIDDEN
    error_code = "UNAUTHORIZED_ACCOUNT_ACCESS"
    message = "You do not have permission to access this account."