from __future__ import annotations

from typing import Any

from fastapi import status


# --------------------------------------------------------------------------- #
# Base                                                                        #
# --------------------------------------------------------------------------- #
class DomainError(Exception):
    """Root of every business-rule violation.

    Raised **only** by the service layer. Repositories return ``None`` for
    missing records; routers never raise these directly. The global handler
    converts any subclass into a consistent JSON error envelope.
    """

    status_code: int = status.HTTP_400_BAD_REQUEST
    error_code: str = "DOMAIN_ERROR"
    message: str = "A domain error occurred."
    retryable: bool = False

    def __init__(
        self,
        message: str | None = None,
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message or self.__class__.message
        self.details = details or {}
        super().__init__(self.message)


# --------------------------------------------------------------------------- #
# Not-found hierarchy (shared across accounts, transfers, users, ...)         #
# --------------------------------------------------------------------------- #
class ResourceNotFoundError(DomainError):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "RESOURCE_NOT_FOUND"
    message = "The requested resource was not found."

    def __init__(
        self,
        resource: str,
        identifier: str | None = None,
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        msg = f"{resource} not found"
        if identifier:
            msg = f"{resource} '{identifier}' not found"
        super().__init__(msg, details=details)
        self.resource = resource
        self.identifier = identifier


class AccountNotFoundError(ResourceNotFoundError):
    error_code = "ACCOUNT_NOT_FOUND"

    def __init__(self, account_id: str | None = None) -> None:
        super().__init__(
            "Account",
            account_id,
            details={"account_id": account_id} if account_id else None,
        )


# --------------------------------------------------------------------------- #
# Authorization (shared: accounts, transfers, users all enforce ownership)    #
# --------------------------------------------------------------------------- #
class UnauthorizedAccessError(DomainError):
    status_code = status.HTTP_403_FORBIDDEN
    error_code = "UNAUTHORIZED_ACCESS"
    message = "You do not have permission to access this resource."

    def __init__(
        self,
        resource: str | None = None,
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        msg = (
            f"You do not have permission to access this {resource}."
            if resource
            else self.__class__.message
        )
        super().__init__(msg, details=details)
        self.resource = resource

# --------------------------------------------------------------------------- #
# Authentication (shared: users, accounts, transfers all require valid auth)   #
# --------------------------------------------------------------------------- #
class InvalidTokenError(DomainError):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "INVALID_TOKEN"
    message = "Could not validate credentials."


class AccountAccessForbiddenError(UnauthorizedAccessError):
    """Raised when an account exists but belongs to a different user."""

    error_code = "ACCOUNT_ACCESS_FORBIDDEN"

    def __init__(self, account_id: str | None = None) -> None:
        super().__init__(
            "account",
            details={"account_id": account_id} if account_id else None,
        )


# --------------------------------------------------------------------------- #
# Conflict (shared safety net for DB constraint violations)                   #
# --------------------------------------------------------------------------- #
class ConflictError(DomainError):
    status_code = status.HTTP_409_CONFLICT
    error_code = "CONFLICT"
    message = "A conflicting resource already exists."


class DuplicateResourceError(ConflictError):
    error_code = "DUPLICATE_RESOURCE"

    def __init__(self, resource: str) -> None:
        super().__init__(f"{resource} already exists.")


class InvalidCountryError(DomainError):
    status_code = status.HTTP_400_BAD_REQUEST
    error_code = "INVALID_COUNTRY"
    message = "The provided country code is not supported."

    def __init__(self, country: str) -> None:
        super().__init__(details={"country": country})


class RateLimitError(DomainError):
    """Raised when a client exceeds the rate limit for an endpoint."""
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    error_code = "RATE_LIMIT_EXCEEDED"
    message = "Too many requests. Please try again later."
    retryable = True

    def __init__(self, *, limit: int, window_seconds: int, retry_after: int) -> None:
        super().__init__(
            details={
                "limit": limit,
                "window_seconds": window_seconds,
                "retry_after_seconds": retry_after,
            }
        )