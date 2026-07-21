"""Shared test fixtures."""

import sys
sys.path.insert(0, r"C:\Projects\customer-segmentation-platform")

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.database.base import Base


@pytest.fixture
def db_engine():
    """Create in-memory SQLite engine for tests."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(db_engine):
    """Create a test session."""
    Session = sessionmaker(bind=db_engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture
def sample_customer_data():
    """Sample customer DataFrame for testing."""
    import pandas as pd
    return pd.DataFrame({
        "customer_id": list(range(1001, 1021)),
        "recency": [10, 20, 30, 100, 110, 120, 150, 160, 170, 200,
                     210, 220, 250, 260, 270, 300, 310, 320, 350, 360],
        "frequency": [5, 4, 6, 3, 2, 4, 1, 2, 1, 2,
                      1, 1, 1, 1, 2, 1, 1, 1, 1, 1],
        "monetary": [5000, 4000, 6000, 3000, 2000, 4000, 500, 1500, 400, 2000,
                     300, 250, 500, 400, 1500, 300, 250, 200, 400, 300],
        "avg_order_value": [1000, 1000, 1000, 1000, 1000, 1000, 500, 750, 400, 1000,
                           300, 250, 500, 400, 750, 300, 250, 200, 400, 300],
        "total_items_purchased": [100, 80, 120, 60, 40, 80, 10, 30, 8, 40,
                                  6, 5, 10, 8, 30, 6, 5, 4, 8, 6],
        "unique_products": [8, 7, 9, 5, 3, 7, 1, 3, 1, 3,
                            1, 1, 1, 1, 3, 1, 1, 1, 1, 1],
        "total_orders": [5, 4, 6, 3, 2, 4, 1, 2, 1, 2,
                         1, 1, 1, 1, 2, 1, 1, 1, 1, 1],
        "customer_tenure_days": [365, 350, 360, 300, 280, 320, 50, 200, 40, 250,
                                 30, 25, 60, 50, 220, 35, 30, 25, 45, 35],
        "days_since_last_purchase": [10, 20, 30, 100, 110, 120, 150, 160, 170, 200,
                                     210, 220, 250, 260, 270, 300, 310, 320, 350, 360],
        "avg_items_per_order": [20, 20, 20, 20, 20, 20, 10, 15, 8, 20,
                                6, 5, 10, 8, 15, 6, 5, 4, 8, 6],
        "avg_products_per_order": [1.6, 1.75, 1.5, 1.67, 1.5, 1.75, 1.0, 1.5, 1.0, 1.5,
                                   1.0, 1.0, 1.0, 1.0, 1.5, 1.0, 1.0, 1.0, 1.0, 1.0],
        "spend_vs_country_avg": [1.5, 1.2, 1.8, 0.9, 0.6, 1.2, 0.15, 0.45, 0.12, 0.6,
                                 0.09, 0.08, 0.15, 0.12, 0.45, 0.09, 0.08, 0.06, 0.12, 0.09],
        "country_customer_count": [82, 82, 82, 106, 106, 106, 91, 91, 91, 91,
                                   83, 83, 83, 83, 83, 97, 97, 97, 97, 97],
    })


@pytest.fixture
def sample_order_items_data():
    """Sample order items DataFrame for testing."""
    import pandas as pd
    return pd.DataFrame({
        "invoice": [100, 100, 101, 102, 102],
        "customer_id": [1001, 1001, 1002, 1003, 1003],
        "stock_code": ["A", "B", "A", "A", "C"],
        "description": ["Widget A", "Widget B", "Widget A", "Widget A", "Widget C"],
        "quantity": [10, 5, 3, 2, 8],
        "price": [10.0, 20.0, 10.0, 10.0, 15.0],
        "invoice_date": ["2020-01-01", "2020-01-01", "2020-02-01", "2020-03-01", "2020-03-01"],
        "country": ["UK", "UK", "France", "Germany", "Germany"],
    })
