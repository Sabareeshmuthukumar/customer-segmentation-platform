"""Tests for analytics queries."""

import pytest
from sqlalchemy import text
from app.database.models import Customer, Product, Order, OrderItem
from app.analytics.queries import (
    top_customers_by_revenue,
    revenue_by_country,
    monthly_revenue,
    product_performance,
    kpi_summary,
    customer_order_frequency,
)


def _seed_data(session):
    """Seed test data into the database."""
    from datetime import datetime
    customers = [
        Customer(customer_id=1001, country="UK"),
        Customer(customer_id=1002, country="France"),
    ]
    products = [
        Product(stock_code="P001", description="Product A"),
        Product(stock_code="P002", description="Product B"),
    ]
    orders = [
        Order(invoice="I001", customer_id=1001, invoice_date=datetime(2020, 1, 1)),
        Order(invoice="I002", customer_id=1002, invoice_date=datetime(2020, 2, 1)),
    ]
    items = [
        OrderItem(invoice="I001", stock_code="P001", quantity=10, price=5.0, line_total=50.0),
        OrderItem(invoice="I001", stock_code="P002", quantity=5, price=10.0, line_total=50.0),
        OrderItem(invoice="I002", stock_code="P001", quantity=20, price=5.0, line_total=100.0),
    ]
    session.add_all(customers + products + orders + items)
    session.commit()


def test_kpi_summary(db_session):
    """Should return correct KPIs."""
    _seed_data(db_session)
    result = kpi_summary(db_session)
    assert result["total_revenue"] == 200.0
    assert result["total_orders"] == 2
    assert result["total_customers"] == 2
    assert result["total_products"] == 2
    assert result["avg_order_value"] == 100.0


def test_top_customers_by_revenue(db_session):
    """Should return customers ranked by revenue."""
    _seed_data(db_session)
    df = top_customers_by_revenue(db_session, limit=10)
    assert len(df) == 2
    assert set(df["customer_id"].tolist()) == {1001, 1002}
    assert df.iloc[0]["total_revenue"] == 100.0


def test_revenue_by_country(db_session):
    """Should return revenue by country."""
    _seed_data(db_session)
    df = revenue_by_country(db_session)
    assert len(df) >= 2
    assert "country" in df.columns
    assert "total_revenue" in df.columns


def test_monthly_revenue(db_session):
    """Should return monthly revenue data."""
    _seed_data(db_session)
    df = monthly_revenue(db_session)
    assert "month" in df.columns
    assert "total_revenue" in df.columns
    assert len(df) >= 1


def test_product_performance(db_session):
    """Should return product performance data."""
    _seed_data(db_session)
    df = product_performance(db_session, limit=10)
    assert len(df) == 2
    assert "stock_code" in df.columns
    assert "total_revenue" in df.columns


def test_customer_order_frequency(db_session):
    """Should return order frequency per customer."""
    _seed_data(db_session)
    df = customer_order_frequency(db_session)
    assert len(df) == 2
    assert "order_count" in df.columns
    assert "total_spent" in df.columns
