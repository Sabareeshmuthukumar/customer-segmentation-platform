"""
Database Engine and Session Management.

Provides SQLAlchemy engine creation, session factory, and dependency
injection for FastAPI. Supports both PostgreSQL (production) and
SQLite (local development fallback).
"""

from collections.abc import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config.settings import get_settings
from app.core.exceptions import DatabaseError
from app.core.logging import get_logger

logger = get_logger(__name__)

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """
    Create or return the cached SQLAlchemy engine.

    Reads the database URL from application settings. For SQLite
    fallback, enables WAL mode and foreign keys.

    Returns:
        Engine: SQLAlchemy engine instance.

    Raises:
        DatabaseError: If engine creation fails.
    """
    global _engine
    if _engine is not None:
        return _engine

    settings = get_settings()
    url = settings.database_url

    try:
        connect_args: dict[str, object] = {}
        if url.startswith("sqlite"):
            connect_args = {"check_same_thread": False}

        _engine = create_engine(
            url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            echo=settings.debug,
            connect_args=connect_args,
        )

        if url.startswith("sqlite"):
            @event.listens_for(_engine, "connect")
            def set_sqlite_pragma(dbapi_connection: object, connection_record: object) -> None:
                cursor = dbapi_connection.cursor()  # type: ignore[union-attr]
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

        logger.info("Database engine created | url=%s", _mask_password(url))
        return _engine

    except Exception as e:
        raise DatabaseError("engine creation", str(e))


def get_session_factory() -> sessionmaker[Session]:
    """
    Create or return the cached session factory.

    Returns:
        sessionmaker: Configured session factory.
    """
    global _session_factory
    if _session_factory is not None:
        return _session_factory

    engine = get_engine()
    _session_factory = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    logger.info("Session factory created")
    return _session_factory


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency that yields a database session.

    Ensures proper cleanup after each request.

    Yields:
        Session: SQLAlchemy database session.

    Raises:
        DatabaseError: If session creation fails.
    """
    factory = get_session_factory()
    session = factory()
    try:
        yield session
    except Exception as e:
        session.rollback()
        logger.error("Database session error: %s", e)
        raise
    finally:
        session.close()


def create_database(url: str | None = None) -> None:
    """
    Create the database if it doesn't exist.

    For PostgreSQL: connects to the 'postgres' default database
    and issues CREATE DATABASE.
    For SQLite: creates the parent directory.

    Args:
        url: Override database URL. Defaults to settings.database_url.
    """
    settings = get_settings()
    target_url = url or settings.database_url

    if target_url.startswith("sqlite"):
        from pathlib import Path
        db_path = target_url.split("///")[-1]
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        logger.info("SQLite database path ensured: %s", db_path)
        return

    base_url = target_url.rsplit("/", 1)[0]
    db_name = target_url.rsplit("/", 1)[1]

    admin_engine = create_engine(base_url + "/postgres", pool_pre_ping=True)
    try:
        with admin_engine.connect() as conn:
            conn.execute(text("COMMIT"))
            result = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": db_name},
            )
            if not result.fetchone():
                conn.execute(text(f'CREATE DATABASE "{db_name}"'))
                logger.info("Database '%s' created", db_name)
            else:
                logger.info("Database '%s' already exists", db_name)
            conn.execute(text("COMMIT"))
    except Exception as e:
        logger.warning("Could not create database (PostgreSQL may not be running): %s", e)
    finally:
        admin_engine.dispose()


def check_connection() -> bool:
    """
    Verify database connectivity.

    Returns:
        bool: True if connection is successful, False otherwise.
    """
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Database connection check passed")
        return True
    except Exception as e:
        logger.error("Database connection check failed: %s", e)
        return False


def _mask_password(url: str) -> str:
    """Mask password in database URL for safe logging."""
    if "@" in url and "://" in url:
        prefix = url.split("://")[0] + "://"
        rest = url.split("@", 1)[1]
        credentials = url.split("://")[1].split("@")[0]
        if ":" in credentials:
            user = credentials.split(":")[0]
            return f"{prefix}{user}:***@{rest}"
    return url
