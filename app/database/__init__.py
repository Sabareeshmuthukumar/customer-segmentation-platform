"""
Database Module.

Provides SQLAlchemy engine, session management, ORM models,
and database utilities for the Customer Segmentation Platform.
"""

from app.database.base import Base
from app.database.connection import (
    check_connection,
    create_database,
    get_db,
    get_engine,
    get_session_factory,
)
from app.database.models import Customer, Order, OrderItem, Product

__all__ = [
    "Base",
    "Customer",
    "Order",
    "OrderItem",
    "Product",
    "check_connection",
    "create_database",
    "get_db",
    "get_engine",
    "get_session_factory",
]
