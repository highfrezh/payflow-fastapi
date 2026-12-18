from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError, InterfaceError, OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.features.auth.router import router as auth_router
from app.features.accounts.router import router as accounts_router
from app.features.transfers.router import router as transfers_router

from app.core import handlers
from app.core.exceptions import DomainError
from app.core.database import engine 
from app.core.redis import redis_client
import os


# 1. Define the lifespan FIRST
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print("Starting up... Connected to database.")
    yield
    # Shutdown
    print("Shutting down...")
    await engine.dispose()
    await redis_client.aclose()


# 2. Pass it into the App Factory
def create_app() -> FastAPI:
    app = FastAPI(
        title="PayFlow API", 
        version="0.1.0", 
        description="PayFlow API. is a payment processing API...",
        lifespan=lifespan
    )


    @app.middleware("http")
    async def add_instance_id(request, call_next):
        response = await call_next(request)
        response.headers["X-Instance-ID"] = str(os.getpid())
        return response

    app.add_exception_handler(DomainError, handlers.domain_error_handler)
    app.add_exception_handler(RequestValidationError, handlers.validation_error_handler) # Pydantic validation errors
    app.add_exception_handler(StarletteHTTPException, handlers.http_exception_handler) # HTTP errors (404, 405, etc.)
    app.add_exception_handler(IntegrityError, handlers.integrity_error_handler) # Database constraint violations
    app.add_exception_handler(OperationalError, handlers.operational_error_handler) # Database operational errors (e.g., database down, timeout)
    app.add_exception_handler(InterfaceError, handlers.interface_error_handler) # Database interface errors (e.g., connection issues)
    app.add_exception_handler(Exception, handlers.unhandled_exception_handler) # Catch-all for unhandled exceptions

    # ... include routers here ...
    app.include_router(auth_router)
    app.include_router(accounts_router)
    app.include_router(transfers_router)
    return app


# 3. Create the app ONCE
app = create_app()

@app.get("/")
def root():
    return {"message": "Welcome to the PayFlow API.."}