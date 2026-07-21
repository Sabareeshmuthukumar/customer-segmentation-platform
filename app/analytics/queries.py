"""
SQL Analytics Module.

Provides pre-built analytical queries against the loaded database.
Returns pandas DataFrames for direct use in dashboards and ML pipelines.
"""

from datetime import datetime

import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import get_logger

logger = get_logger(__name__)


def top_customers_by_revenue(session: Session, limit: int = 10) -> pd.DataFrame:
    """Get top customers ranked by total revenue."""
    query = text("""
        SELECT
            o.customer_id,
            c.country,
            COUNT(DISTINCT o.invoice) AS total_orders,
            SUM(oi.line_total) AS total_revenue,
            AVG(oi.line_total) AS avg_order_value
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        JOIN order_items oi ON o.invoice = oi.invoice
        GROUP BY o.customer_id, c.country
        ORDER BY total_revenue DESC
        LIMIT :limit
    """)
    df = pd.read_sql(query, session.bind, params={"limit": limit})
    logger.info("top_customers_by_revenue: %d rows", len(df))
    return df


def revenue_by_country(session: Session) -> pd.DataFrame:
    """Get total revenue per country."""
    query = text("""
        SELECT
            c.country,
            COUNT(DISTINCT o.invoice) AS total_orders,
            COUNT(DISTINCT o.customer_id) AS unique_customers,
            SUM(oi.line_total) AS total_revenue,
            ROUND(SUM(oi.line_total) * 100.0 / (SELECT SUM(line_total) FROM order_items), 2) AS revenue_pct
        FROM order_items oi
        JOIN orders o ON oi.invoice = o.invoice
        JOIN customers c ON o.customer_id = c.customer_id
        GROUP BY c.country
        ORDER BY total_revenue DESC
    """)
    df = pd.read_sql(query, session.bind)
    logger.info("revenue_by_country: %d rows", len(df))
    return df


def monthly_revenue(session: Session) -> pd.DataFrame:
    """Get monthly revenue trends."""
    query = text("""
        SELECT
            strftime('%Y-%m', o.invoice_date) AS month,
            COUNT(DISTINCT o.invoice) AS total_orders,
            COUNT(DISTINCT o.customer_id) AS unique_customers,
            SUM(oi.line_total) AS total_revenue,
            SUM(oi.quantity) AS total_units
        FROM orders o
        JOIN order_items oi ON o.invoice = oi.invoice
        GROUP BY strftime('%Y-%m', o.invoice_date)
        ORDER BY month
    """)
    df = pd.read_sql(query, session.bind)
    if "total_revenue" in df.columns:
        df["total_revenue"] = df["total_revenue"].round(2)
    logger.info("monthly_revenue: %d rows", len(df))
    return df


def product_performance(session: Session, limit: int = 10) -> pd.DataFrame:
    """Get top products by revenue and quantity."""
    query = text("""
        SELECT
            oi.stock_code,
            p.description,
            SUM(oi.quantity) AS total_units_sold,
            SUM(oi.line_total) AS total_revenue,
            COUNT(DISTINCT oi.invoice) AS num_orders,
            ROUND(AVG(oi.price), 2) AS avg_price
        FROM order_items oi
        JOIN products p ON oi.stock_code = p.stock_code
        GROUP BY oi.stock_code, p.description
        ORDER BY total_revenue DESC
        LIMIT :limit
    """)
    df = pd.read_sql(query, session.bind, params={"limit": limit})
    logger.info("product_performance: %d rows", len(df))
    return df


def kpi_summary(session: Session) -> dict:
    """Get key performance indicators."""
    total_revenue = session.execute(text("SELECT SUM(line_total) FROM order_items")).scalar() or 0
    total_orders = session.execute(text("SELECT COUNT(*) FROM orders")).scalar() or 0
    total_customers = session.execute(text("SELECT COUNT(*) FROM customers")).scalar() or 0
    total_products = session.execute(text("SELECT COUNT(*) FROM products")).scalar() or 0
    avg_order_value = total_revenue / total_orders if total_orders > 0 else 0

    min_date = session.execute(text("SELECT MIN(invoice_date) FROM orders")).scalar()
    max_date = session.execute(text("SELECT MAX(invoice_date) FROM orders")).scalar()

    kpis = {
        "total_revenue": round(float(total_revenue), 2),
        "total_orders": int(total_orders),
        "total_customers": int(total_customers),
        "total_products": int(total_products),
        "avg_order_value": round(float(avg_order_value), 2),
        "date_range_start": str(min_date) if min_date else None,
        "date_range_end": str(max_date) if max_date else None,
    }
    logger.info("kpi_summary: %s", kpis)
    return kpis


def customer_order_frequency(session: Session) -> pd.DataFrame:
    """Get distribution of order frequency per customer."""
    query = text("""
        SELECT
            o.customer_id,
            COUNT(DISTINCT o.invoice) AS order_count,
            SUM(oi.line_total) AS total_spent
        FROM orders o
        JOIN order_items oi ON o.invoice = oi.invoice
        GROUP BY o.customer_id
    """)
    df = pd.read_sql(query, session.bind)
    logger.info("customer_order_frequency: %d rows", len(df))
    return df
