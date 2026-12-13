import uuid
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from app.features.auth.models import UserRole

# --- Base Schemas ---
class UserBase(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=100)

# --- Request Schemas ---
class UserRegisterRequest(UserBase):
    password: str = Field(..., min_length=8, max_length=72)
    phone_number: str | None = None

class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str

# --- Response Schemas ---
class UserResponse(UserBase):
    id: uuid.UUID
    # role: UserRole
    is_active: bool
    is_verified: bool
    created_at: datetime
    
    # This allows Pydantic to read data directly from SQLAlchemy models
    model_config = ConfigDict(from_attributes=True)

# --- Update Schemas ---
class UserUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=100)
    phone_number: str | None = None
    gender: str | None = None
    profile_image_url: str | None = None
    
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = Field(None, min_length=2, max_length=2)

# --- User Profile Response Schemas ---
class UserProfileResponse(UserResponse):
    phone_number: str | None
    gender: str | None
    profile_image_url: str | None
    address_line1: str | None
    address_line2: str | None
    city: str | None
    state: str | None
    postal_code: str | None
    country: str | None
    is_address_verified: bool
    is_verified: bool
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

# --- Token Schemas ---
class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

class RefreshTokenRequest(BaseModel):
    refresh_token: str