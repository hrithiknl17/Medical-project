"""
PostgreSQL Database Connection

Async SQLAlchemy connection for user management and job tracking.
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from src.config import settings


class Base(DeclarativeBase):
    """SQLAlchemy declarative base for models."""
    pass


class Database:
    """
    PostgreSQL async database manager.
    
    Uses SQLAlchemy async engine for connection pooling
    and session management.
    """
    
    def __init__(self, url: str) -> None:
        self.engine = create_async_engine(
            url,
            echo=settings.api_debug,
            pool_size=20,
            max_overflow=10,
            pool_timeout=30,
            pool_recycle=3600,
        )
        self.async_session = async_sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
    
    async def connect(self) -> None:
        """Test database connectivity."""
        async with self.engine.begin() as conn:
            # Test connection
            await conn.run_sync(lambda _: None)
    
    async def disconnect(self) -> None:
        """Close all connections."""
        await self.engine.dispose()
    
    @asynccontextmanager
    async def session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get a database session."""
        async with self.async_session() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise


# Global database instance
database = Database(settings.database_url)


# Dependency for FastAPI routes
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency for database sessions."""
    async with database.session() as session:
        yield session
