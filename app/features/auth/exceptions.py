from fastapi import status
from app.core.exceptions import DomainError


class EmailAlreadyRegisteredError(DomainError):
    """Raised when a user tries to register with an email that already exists."""
    status_code = status.HTTP_409_CONFLICT
    error_code = "EMAIL_ALREADY_REGISTERED"
    message = "This email is already registered."

    def __init__(self, email: str) -> None:
        super().__init__(details={"email": email})


class InvalidCredentialsError(DomainError):
    """Raised when a user provides a wrong email or password during login."""
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "INVALID_CREDENTIALS"
    message = "Invalid email or password."