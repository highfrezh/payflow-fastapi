from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated

from app.core.database import get_db
from app.core.security import decode_token
from app.core.exceptions import InvalidTokenError
from app.features.auth.models import User
from app.features.auth.repository import UserRepository

# This tells FastAPI to look for the "Authorization: Bearer <token>" header
security_scheme = HTTPBearer()

async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> User:
    """
    Dependency to extract and validate the JWT from the Authorization header.
    Returns the full User object from the database.
    """
    token = credentials.credentials
    
    # 1. Decode the token (ensuring it's an 'access' token, not a 'refresh' token)
    user_id = decode_token(token, expected_type="access")
    
    # 2. Fetch the user from the database
    repo = UserRepository(db)
    user = await repo.get_by_id(user_id)
    
    # 3. Ensure the user actually exists and is active
    if not user or not user.is_active:
        raise InvalidTokenError()
        
    return user