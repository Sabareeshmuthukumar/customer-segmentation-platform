"""
SQLAlchemy Declarative Base.

Provides the shared Base class used by all ORM models.
Ensures all models share the same metadata for Alembic migrations.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all ORM models in the application."""
