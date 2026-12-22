"""Configure the asynchronous PostgreSQL connection and request sessions."""

from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class shared by all ORM models."""


def make_engine(database_url: str):
    """Create an async PostgreSQL engine."""
    if not database_url.startswith("postgresql+asyncpg://"):
        raise ValueError("DATABASE_URL must use postgresql+asyncpg://")
    return create_async_engine(database_url, pool_pre_ping=True)


def make_session_factory(engine):
    """Keep committed ORM fields accessible for response serialization."""
    return async_sessionmaker(engine, expire_on_commit=False)


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    """Provide one database session per request and close it afterwards."""
    async with request.app.state.session_factory() as session:
        yield session
