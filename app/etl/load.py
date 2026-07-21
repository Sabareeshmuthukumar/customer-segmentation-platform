"""
Data Load Pipeline.

Loads the cleaned DataFrame into the normalized database schema.
Upserts customers and products (dimension tables), inserts orders
and order_items (fact tables), and validates row counts.

Usage:
    python -m app.etl.load
"""

import sys
from collections import defaultdict
from dataclasses import dataclass

import pandas as pd
from sqlalchemy import inspect, text
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.core.exceptions import DatabaseError, ETLipelineError
from app.core.logging import get_logger, setup_logging
from app.database.base import Base
from app.database.connection import get_engine, get_session_factory
from app.database.models import Customer, Order, OrderItem, Product
from app.etl.transform import transform

logger = get_logger(__name__)


@dataclass
class LoadResult:
    """Result summary of a load operation."""

    customers_loaded: int = 0
    products_loaded: int = 0
    orders_loaded: int = 0
    order_items_loaded: int = 0
    total_rows_processed: int = 0


def ensure_tables_exist() -> None:
    """
    Create all tables if they don't exist.

    Uses SQLAlchemy's create_all which is idempotent - it only
    creates tables that are missing.
    """
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables ensured")


def extract_customers(df: pd.DataFrame) -> pd.DataFrame:
    """
    Extract unique customers from the cleaned DataFrame.

    Args:
        df: Cleaned order-level DataFrame.

    Returns:
        DataFrame with one row per unique customer.
    """
    customers = (
        df[["customer_id", "country"]]
        .drop_duplicates(subset=["customer_id"])
        .reset_index(drop=True)
    )
    logger.info("Extracted %d unique customers", len(customers))
    return customers


def extract_products(df: pd.DataFrame) -> pd.DataFrame:
    """
    Extract unique products from the cleaned DataFrame.

    Args:
        df: Cleaned order-level DataFrame.

    Returns:
        DataFrame with one row per unique stock code.
    """
    products = (
        df[["stock_code", "description"]]
        .drop_duplicates(subset=["stock_code"])
        .reset_index(drop=True)
    )
    logger.info("Extracted %d unique products", len(products))
    return products


def extract_orders(df: pd.DataFrame) -> pd.DataFrame:
    """
    Extract unique orders (invoices) from the cleaned DataFrame.

    Takes the first occurrence of each invoice to get customer_id
    and invoice_date.

    Args:
        df: Cleaned order-level DataFrame.

    Returns:
        DataFrame with one row per unique invoice.
    """
    orders = (
        df.groupby("invoice", sort=False)
        .agg({"customer_id": "first", "invoice_date": "first"})
        .reset_index()
    )
    logger.info("Extracted %d unique orders", len(orders))
    return orders


def extract_order_items(df: pd.DataFrame) -> pd.DataFrame:
    """
    Extract order items from the cleaned DataFrame.

    Each row becomes one order_item record.

    Args:
        df: Cleaned order-level DataFrame.

    Returns:
        DataFrame with order item details.
    """
    items = df[["invoice", "stock_code", "quantity", "price", "line_total"]].copy()
    logger.info("Extracted %d order items", len(items))
    return items


def _upsert_sqlite(
    session: Session,
    model: type,
    records: list[dict],
    conflict_cols: list[str],
) -> int:
    """
    Upsert records for SQLite using INSERT OR IGNORE.

    SQLite doesn't support ON CONFLICT DO UPDATE with arbitrary columns
    via SQLAlchemy's insert(). We use INSERT OR IGNORE to skip duplicates.

    Args:
        session: Active database session.
        model: ORM model class.
        records: List of row dictionaries to insert.
        conflict_cols: Columns that define uniqueness (unused for SQLite IGNORE).

    Returns:
        int: Number of rows inserted.
    """
    if not records:
        return 0
    table = model.__table__
    stmt = sqlite_insert(table).prefix_with("OR IGNORE")
    result = session.execute(stmt, records)
    return result.rowcount


def _upsert_postgres(
    session: Session,
    model: type,
    records: list[dict],
    conflict_cols: list[str],
) -> int:
    """
    Upsert records for PostgreSQL using ON CONFLICT DO NOTHING.

    Args:
        session: Active database session.
        model: ORM model class.
        records: List of row dictionaries to insert.
        conflict_cols: Columns that define uniqueness.

    Returns:
        int: Number of rows inserted.
    """
    if not records:
        return 0
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    table = model.__table__
    stmt = pg_insert(table).on_conflict_do_nothing(index_elements=conflict_cols)
    result = session.execute(stmt, records)
    return result.rowcount


def _bulk_insert(
    session: Session,
    model: type,
    records: list[dict],
    conflict_cols: list[str],
) -> int:
    """
    Bulk insert records with upsert semantics.

    Automatically selects SQLite or PostgreSQL strategy based on
    the engine dialect.

    Args:
        session: Active database session.
        model: ORM model class.
        records: List of row dictionaries.
        conflict_cols: Columns that define uniqueness.

    Returns:
        int: Number of rows inserted.
    """
    if not records:
        return 0

    engine = session.get_bind()
    dialect = engine.dialect.name

    if dialect == "sqlite":
        return _upsert_sqlite(session, model, records, conflict_cols)
    elif dialect == "postgresql":
        return _upsert_postgres(session, model, records, conflict_cols)
    else:
        raise DatabaseError("bulk_insert", f"Unsupported dialect: {dialect}")


def load_customers(session: Session, customers_df: pd.DataFrame) -> int:
    """
    Load customer dimension records into the database.

    Args:
        session: Active database session.
        customers_df: DataFrame with customer_id and country columns.

    Returns:
        int: Number of rows inserted.
    """
    records = customers_df.to_dict("records")
    count = _bulk_insert(session, Customer, records, conflict_cols=["customer_id"])
    logger.info("Loaded %d customers", count)
    return count


def load_products(session: Session, products_df: pd.DataFrame) -> int:
    """
    Load product dimension records into the database.

    Args:
        session: Active database session.
        products_df: DataFrame with stock_code and description columns.

    Returns:
        int: Number of rows inserted.
    """
    records = products_df.to_dict("records")
    count = _bulk_insert(session, Product, records, conflict_cols=["stock_code"])
    logger.info("Loaded %d products", count)
    return count


def load_orders(session: Session, orders_df: pd.DataFrame) -> int:
    """
    Load order fact records into the database.

    Args:
        session: Active database session.
        orders_df: DataFrame with invoice, customer_id, invoice_date.

    Returns:
        int: Number of rows inserted.
    """
    records = orders_df.to_dict("records")
    count = _bulk_insert(session, Order, records, conflict_cols=["invoice"])
    logger.info("Loaded %d orders", count)
    return count


def load_order_items(session: Session, items_df: pd.DataFrame) -> int:
    """
    Load order item records into the database.

    Order items have auto-increment IDs so we always insert fresh.

    Args:
        session: Active database session.
        items_df: DataFrame with invoice, stock_code, quantity, price, line_total.

    Returns:
        int: Number of rows inserted.
    """
    records = items_df.to_dict("records")
    if not records:
        return 0

    table = OrderItem.__table__
    result = session.execute(table.insert(), records)
    logger.info("Loaded %d order items", result.rowcount)
    return result.rowcount


def validate_row_counts(session: Session) -> dict[str, int]:
    """
    Count rows in each table and validate they match expectations.

    Args:
        session: Active database session.

    Returns:
        Dictionary mapping table names to row counts.
    """
    counts: dict[str, int] = {}
    for table_name in ["customers", "products", "orders", "order_items"]:
        result = session.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
        counts[table_name] = result.scalar()  # type: ignore[union-attr]

    logger.info(
        "Row counts | customers=%d | products=%d | orders=%d | order_items=%d",
        counts["customers"],
        counts["products"],
        counts["orders"],
        counts["order_items"],
    )

    if counts["customers"] == 0:
        raise DatabaseError("validation", "Customers table is empty after load")
    if counts["orders"] == 0:
        raise DatabaseError("validation", "Orders table is empty after load")
    if counts["order_items"] == 0:
        raise DatabaseError("validation", "OrderItems table is empty after load")

    return counts


def load(df: pd.DataFrame) -> LoadResult:
    """
    Run the full load pipeline.

    Normalizes the cleaned DataFrame into 4 database tables,
    performs upserts for dimension tables, bulk inserts for
    fact tables, and validates row counts.

    Args:
        df: Cleaned DataFrame from the transform pipeline.

    Returns:
        LoadResult: Summary of loaded record counts.

    Raises:
        ETLpipelineError: If any load step fails.
    """
    logger.info("=" * 50)
    logger.info("LOAD PIPELINE STARTED")
    logger.info("=" * 50)
    logger.info("Input rows: %d", len(df))

    try:
        ensure_tables_exist()

        customers_df = extract_customers(df)
        products_df = extract_products(df)
        orders_df = extract_orders(df)
        items_df = extract_order_items(df)

        factory = get_session_factory()
        session = factory()

        try:
            n_customers = load_customers(session, customers_df)
            n_products = load_products(session, products_df)
            n_orders = load_orders(session, orders_df)
            n_items = load_order_items(session, items_df)

            session.commit()
            logger.info("All data committed to database")

            row_counts = validate_row_counts(session)

            result = LoadResult(
                customers_loaded=n_customers,
                products_loaded=n_products,
                orders_loaded=n_orders,
                order_items_loaded=n_items,
                total_rows_processed=len(df),
            )

            logger.info("LOAD PIPELINE COMPLETED SUCCESSFULLY")
            logger.info(
                "Summary | customers=%d | products=%d | orders=%d | items=%d",
                result.customers_loaded,
                result.products_loaded,
                result.orders_loaded,
                result.order_items_loaded,
            )

            return result

        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    except (DatabaseError, ETLipelineError):
        raise
    except Exception as e:
        raise ETLipelineError("load", str(e))


if __name__ == "__main__":
    setup_logging(log_level="INFO")
    try:
        raw_df = pd.read_csv(
            get_settings().raw_data_full_path,
            encoding="ISO-8859-1",
            low_memory=False,
        )
        cleaned_df = transform(raw_df)
        result = load(cleaned_df)
        print(f"\nLoad complete:")
        print(f"  Customers:    {result.customers_loaded:,}")
        print(f"  Products:     {result.products_loaded:,}")
        print(f"  Orders:       {result.orders_loaded:,}")
        print(f"  Order Items:  {result.order_items_loaded:,}")
    except Exception as exc:
        logger.error("Load failed: %s", exc)
        sys.exit(1)
