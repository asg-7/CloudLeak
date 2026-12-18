"""SQLAlchemy base, engine, and session management."""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool

from cloudleak.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for all 22 CloudLeak tables."""


def make_engine(database_url: str | None = None):
    """Create a SQLAlchemy engine compatible with PostgreSQL and SQLite."""
    url = database_url or get_settings().database_url
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    kwargs = {"poolclass": StaticPool} if url.endswith(":memory:") else {}
    return create_engine(url, future=True, connect_args=connect_args, **kwargs)


def make_session_factory(database_url: str | None = None, engine=None):
    """Create a sessionmaker bound to the configured database engine."""
    eng = engine or make_engine(database_url)
    return sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)
