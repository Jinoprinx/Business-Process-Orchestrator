"""Database session lifecycle and connection pool manager."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from orchestrator.config import get_settings
from orchestrator.database.models import Base
from orchestrator.logging import get_logger

logger = get_logger(__name__)

# Core global SQLAlchemy placeholder elements
_engine = None
_sessionmaker = None


def get_engine():
    """Retrieve or initialize the global database engine instance."""
    global _engine
    if _engine is None:
        settings = get_settings()
        
        # SQLite vs. PostgreSQL connection pool tuning
        if settings.is_demo:
            _engine = create_async_engine(
                settings.database_url,
                echo=settings.debug,
            )
        else:
            _engine = create_async_engine(
                settings.database_url,
                pool_size=10,
                max_overflow=20,
                pool_timeout=30,
                pool_recycle=1800,
                echo=settings.debug,
            )
    return _engine


def get_sessionmaker():
    """Retrieve or initialize the database session maker factory."""
    global _sessionmaker
    if _sessionmaker is None:
        engine = get_engine()
        _sessionmaker = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
    return _sessionmaker


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide a transactional asynchronous database session context."""
    session_factory = get_sessionmaker()
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def init_db() -> None:
    """Initialize database tables and run schema migrations."""
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("database_tables_verified")


async def close_db() -> None:
    """Dispose and cleanly close the global connection pool."""
    global _engine, _sessionmaker
    if _engine is not None:
        await _engine.dispose()
        _engine = None
    _sessionmaker = None
    logger.info("database_engine_closed")

