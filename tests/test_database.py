"""Tests for database models and connection."""

import pytest
from sqlalchemy import text
from app.database.base import Base
from app.database.models import Customer, Product, Order, OrderItem


def test_models_import():
    """All models should be importable."""
    assert Customer is not None
    assert Product is not None
    assert Order is not None
    assert OrderItem is not None


def test_customer_creation(db_session):
    """Should create a customer record."""
    customer = Customer(customer_id=99999, country="TestCountry")
    db_session.add(customer)
    db_session.commit()

    result = db_session.query(Customer).filter_by(customer_id=99999).first()
    assert result is not None
    assert result.country == "TestCountry"


def test_product_creation(db_session):
    """Should create a product record."""
    product = Product(stock_code="TEST001", description="Test Product")
    db_session.add(product)
    db_session.commit()

    result = db_session.query(Product).filter_by(stock_code="TEST001").first()
    assert result is not None
    assert result.description == "Test Product"


def test_order_creation(db_session):
    """Should create an order with foreign key to customer."""
    from datetime import datetime
    customer = Customer(customer_id=88888, country="TestLand")
    db_session.add(customer)
    db_session.commit()

    order = Order(invoice="INV001", customer_id=88888, invoice_date=datetime(2020, 1, 1))
    db_session.add(order)
    db_session.commit()

    result = db_session.query(Order).filter_by(invoice="INV001").first()
    assert result is not None
    assert result.customer_id == 88888


def test_order_item_creation(db_session):
    """Should create an order item with foreign keys."""
    from datetime import datetime
    customer = Customer(customer_id=77777, country="TestLand2")
    product = Product(stock_code="PROD001", description="Test Prod")
    db_session.add_all([customer, product])
    db_session.commit()

    order = Order(invoice="INV002", customer_id=77777, invoice_date=datetime(2020, 1, 1))
    db_session.add(order)
    db_session.commit()

    item = OrderItem(invoice="INV002", stock_code="PROD001", quantity=5, price=9.99, line_total=49.95)
    db_session.add(item)
    db_session.commit()

    result = db_session.query(OrderItem).filter_by(invoice="INV002").first()
    assert result is not None
    assert result.quantity == 5
    assert result.line_total == 49.95


def test_table_creation(db_engine):
    """All tables should exist after create_all."""
    with db_engine.connect() as conn:
        tables = conn.execute(text(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )).fetchall()
        table_names = {t[0] for t in tables}
        assert "customers" in table_names
        assert "products" in table_names
        assert "orders" in table_names
        assert "order_items" in table_names
