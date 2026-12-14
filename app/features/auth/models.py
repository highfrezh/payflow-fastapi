import enum
import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, Boolean, Enum, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base

# Define the allowed roles
class UserRole(str, enum.Enum):
    CUSTOMER = "customer"
    ADMIN = "admin"
    SUPPORT = "support"

class User(Base):
    __tablename__ = "users"
    
    # 1. Primary Key
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, unique=True, nullable=False)
    
    # 2. Authentication
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    
    # 3. Personal Info
    full_name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    gender: Mapped[str | None] = mapped_column(String(20), index=True, nullable=True)
    phone_number: Mapped[str | None] = mapped_column(String(20), index=True, nullable=True)
    profile_image_url: Mapped[str | None] = mapped_column(String(500), index=True, nullable=True)
    
    # 4. KYC / Address
    address_line1: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address_line2: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    country: Mapped[str | None] = mapped_column(String(2), ForeignKey("countries.code", ondelete="SET NULL"), nullable=True, index=True)

    
    # 5. Status & Roles
    role: Mapped[UserRole] = mapped_column(Enum(UserRole, name="user_role"), default=UserRole.CUSTOMER, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)    
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_address_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    
    # 6. Audit Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)