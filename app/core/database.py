from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.pool import NullPool
from app.core.config import settings
from sqlalchemy.orm import DeclarativeBase

# Database ENGINE - Convert PostgreSQL URL to async
async_database_url = settings.DATABASE_URL
engine = create_async_engine(async_database_url, connect_args={"statement_cache_size": 0}, poolclass=NullPool)

# AsyncSessionLocal
AsyncSessionLocal = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


class Base(DeclarativeBase):
    pass

async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()