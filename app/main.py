from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError, InterfaceError, OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core import handlers
from app.core.exceptions import DomainError


def create_app() -> FastAPI:
    app = FastAPI(
        title="PayFlow API", 
        version="0.1.0", 
        description="PayFlow API. is a payment processing API that allows users to create and manage accounts, initiate transfers, and view transaction history. It provides a secure and efficient way to handle financial transactions.")

    app.add_exception_handler(DomainError, handlers.domain_error_handler)
    # app.add_exception_handler(RequestValidationError, handlers.validation_error_handler)
    # app.add_exception_handler(StarletteHTTPException, handlers.http_exception_handler)
    # app.add_exception_handler(IntegrityError, handlers.integrity_error_handler)
    # app.add_exception_handler(OperationalError, handlers.operational_error_handler)
    # app.add_exception_handler(InterfaceError, handlers.interface_error_handler)
    # app.add_exception_handler(Exception, handlers.unhandled_exception_handler)

    # ... include routers here ...
    return app


app = create_app()