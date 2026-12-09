from __future__ import annotations

import logging
from typing import Any

from fastapi import HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
# from sqlalchemy.exc import IntegrityError, InterfaceError, OperationalError

from app.core.exceptions import DomainError

logger = logging.getLogger("app.errors")


# --------------------------------------------------------------------------- #
# Helpers                                                                     #
# --------------------------------------------------------------------------- #
def _error_response(
    status_code: int,
    code: str,
    message: str,
    *,
    retryable: bool = False,
    details: dict[str, Any] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "retryable": retryable,
                "details": details or {},
            }
        },
    )


# def _safe_validation_errors(exc: RequestValidationError) -> list[dict[str, Any]]:
#     """Strip ``input`` / ``ctx`` so passwords and PII never leak back."""
#     return [
#         {"loc": e.get("loc"), "msg": e.get("msg"), "type": e.get("type")}
#         for e in exc.errors()
#     ]


# def _constraint_name(exc: IntegrityError) -> str | None:
#     orig = getattr(exc, "orig", None)
#     return getattr(orig, "constraint_name", None)


# --------------------------------------------------------------------------- #
# Domain errors                                                               #
# --------------------------------------------------------------------------- #
async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    if exc.status_code >= 500:
        logger.exception("Server-fault domain error: %s", exc.error_code)
    else:
        logger.info("Domain error: %s — %s", exc.error_code, exc.message)

    return _error_response(
        exc.status_code,
        exc.error_code,
        exc.message,
        retryable=exc.retryable,
        details=exc.details,
    )


# --------------------------------------------------------------------------- #
# Request validation (422)                                                    #
# --------------------------------------------------------------------------- #
# async def validation_error_handler(
#     request: Request, exc: RequestValidationError
# ) -> JSONResponse:
#     logger.info("Validation failed on %s %s", request.method, request.url.path)
#     return _error_response(
#         status.HTTP_422_UNPROCESSABLE_ENTITY,
#         "VALIDATION_ERROR",
#         "Request body or parameters are invalid.",
#         details={"errors": _safe_validation_errors(exc)},
#     )


# --------------------------------------------------------------------------- #
# Raw HTTPException (e.g. raised inside get_current_user)                     #
# --------------------------------------------------------------------------- #
_HTTP_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    429: "RATE_LIMITED",
}


# async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
#     message = exc.detail if isinstance(exc.detail, str) else "HTTP error"
#     details = exc.detail if isinstance(exc.detail, dict) else None
#     return _error_response(
#         exc.status_code,
#         _HTTP_CODES.get(exc.status_code, f"HTTP_{exc.status_code}"),
#         message,
#         retryable=exc.status_code == 429,
#         details=details,
#     )


# --------------------------------------------------------------------------- #
# Database errors (safety net — services should translate before this fires)  #
# --------------------------------------------------------------------------- #
# async def integrity_error_handler(
#     request: Request, exc: IntegrityError
# ) -> JSONResponse:
#     logger.warning(
#         "Unhandled IntegrityError on %s %s: constraint=%s",
#         request.method,
#         request.url.path,
#         _constraint_name(exc),
#     )
#     return _error_response(
#         status.HTTP_409_CONFLICT,
#         "CONFLICT",
#         "A conflicting resource already exists.",
#         details={"constraint": _constraint_name(exc)},
#     )


# async def operational_error_handler(
#     request: Request, exc: OperationalError
# ) -> JSONResponse:
#     logger.error("Database unavailable on %s %s: %s", request.method, request.url.path, exc)
#     return _error_response(
#         status.HTTP_503_SERVICE_UNAVAILABLE,
#         "SERVICE_UNAVAILABLE",
#         "The service is temporarily unavailable. Please retry.",
#         retryable=True,
#     )


# async def interface_error_handler(
#     request: Request, exc: InterfaceError
# ) -> JSONResponse:
#     # Usually a programming bug (missing await on an async DB call).
#     logger.exception("Database interface error on %s %s", request.method, request.url.path)
#     return _error_response(
#         status.HTTP_500_INTERNAL_SERVER_ERROR,
#         "INTERNAL_ERROR",
#         "An internal error occurred.",
#     )


# --------------------------------------------------------------------------- #
# Catch-all                                                                   #
# --------------------------------------------------------------------------- #
# async def unhandled_exception_handler(
#     request: Request, exc: Exception
# ) -> JSONResponse:
#     logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
#     return _error_response(
#         status.HTTP_500_INTERNAL_SERVER_ERROR,
#         "INTERNAL_ERROR",
#         "An internal error occurred.",
#     )