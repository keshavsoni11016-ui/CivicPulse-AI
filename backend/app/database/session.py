"""Database engine setup: PostgreSQL primary with automatic SQLite local fallback."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


class DatabaseState:
    def __init__(self) -> None:
        self.engine = None
        self.SessionLocal = None
        self.active_url: str = ""
        self.backend_type: str = "uninitialized"
        self.fallback_used: bool = False
        self.fallback_reason: str | None = None


db_state = DatabaseState()


def _configure_sqlite_pragmas(engine) -> None:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, _connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def init_engine(database_url_override: str | None = None):
    """Initialize SQLAlchemy engine using PostgreSQL first, falling back to SQLite locally."""
    settings = get_settings()
    primary_url = database_url_override or settings.DATABASE_URL

    if primary_url.startswith("sqlite"):
        sqlite_path = primary_url.replace("sqlite:///", "")
        if sqlite_path != ":memory:":
            Path(sqlite_path).parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(primary_url, connect_args={"check_same_thread": False}, future=True)
        _configure_sqlite_pragmas(engine)
        db_state.engine = engine
        db_state.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        db_state.active_url = primary_url
        db_state.backend_type = "sqlite"
        db_state.fallback_used = False
        db_state.fallback_reason = None
        return engine

    # Attempt PostgreSQL primary connection
    try:
        pg_engine = create_engine(primary_url, pool_pre_ping=True, connect_args={"connect_timeout": 2}, future=True)
        with pg_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_state.engine = pg_engine
        db_state.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=pg_engine)
        db_state.active_url = primary_url
        db_state.backend_type = "postgresql"
        db_state.fallback_used = False
        db_state.fallback_reason = None
        logger.info("Connected to primary PostgreSQL database.")
        return pg_engine
    except Exception as exc:
        if not settings.ALLOW_SQLITE_FALLBACK:
            raise
        reason = f"PostgreSQL unavailable ({type(exc).__name__}); using local SQLite fallback."
        logger.warning(reason)
        fallback_url = settings.SQLITE_FALLBACK_URL
        sqlite_path = fallback_url.replace("sqlite:///", "")
        if sqlite_path != ":memory:":
            Path(sqlite_path).parent.mkdir(parents=True, exist_ok=True)
        sqlite_engine = create_engine(fallback_url, connect_args={"check_same_thread": False}, future=True)
        _configure_sqlite_pragmas(sqlite_engine)
        db_state.engine = sqlite_engine
        db_state.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=sqlite_engine)
        db_state.active_url = fallback_url
        db_state.backend_type = "sqlite"
        db_state.fallback_used = True
        db_state.fallback_reason = reason
        return sqlite_engine


def get_db() -> Generator[Session, None, None]:
    if db_state.SessionLocal is None:
        init_engine()
    db = db_state.SessionLocal()
    try:
        yield db
    finally:
        db.close()
