from datetime import datetime, timedelta, timezone
from typing import Any
from jose import jwt, JWTError
from passlib.context import CryptContext
from app.core.config import settings
from app.core.exceptions import InvalidTokenError
from fastapi import status

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# --- Passwords ---
def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

# --- JWT Tokens ---
def _create_token(subject: str | Any, expires_delta: timedelta, token_type: str) -> str:
    expire = datetime.now(timezone.utc) + expires_delta
    to_encode = {
        "exp": expire, 
        "sub": str(subject),
        "type": token_type  # <--- CRITICAL: Distinguishes access from refresh
    }
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

def create_access_token(subject: str | Any) -> str:
    return _create_token(
        subject, 
        timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES), 
        "access"
    )

def create_refresh_token(subject: str | Any) -> str:
    return _create_token(
        subject, 
        timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS), 
        "refresh"
    )

def decode_token(token: str, expected_type: str) -> str:
    """Decodes the token and returns the user ID (sub). Raises error if invalid."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        token_type: str = payload.get("type")
        
        if user_id is None or token_type != expected_type:
            raise InvalidTokenError()
            
        return user_id
    except JWTError:
        raise InvalidTokenError()