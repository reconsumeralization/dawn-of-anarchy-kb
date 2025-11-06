"""
Database session management.

This module provides database session creation and dependency injection for FastAPI.
"""

from typing import AsyncGenerator

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from config.settings import settings

logger = structlog.get_logger(__name__)

# Create async engine with connection pooling
engine = create_async_engine(
    str(settings.db.url).replace("postgresql://", "postgresql+asyncpg://"),
    echo=settings.app_env == "development",  # Echo SQL in development
    pool_pre_ping=True,  # Verify connections before using
    pool_size=settings.db.pool_size,  # Connection pool size
    max_overflow=settings.db.max_overflow,  # Allow additional connections beyond pool size
)

# Create sessionmaker for async sessions
AsyncSessionLocal = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,  # Don't expire objects after commit
    autocommit=False,  # Don't autocommit
    autoflush=False,  # Don't autoflush
)

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that provides a database session.
    
    Yields a database session and ensures it is closed after use.
    The session is automatically rolled back on exceptions.
    
    Yields:
        AsyncSession: The database session
    """
    async with AsyncSessionLocal() as session:
        logger.debug("Creating new database session")
        try:
            yield session
        except Exception as e:
            logger.exception("Database session error, rolling back", exc_info=e)
            await session.rollback()
            raise
        finally:
            logger.debug("Closing database session")
            await session.close() 