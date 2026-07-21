"""Tests for FastAPI endpoints."""

import pytest
from fastapi.testclient import TestClient
from app.api.main import app


@pytest.fixture
def client():
    """Create a test client."""
    return TestClient(app)


def test_health_check(client):
    """Health endpoint should return status."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "database" in data
    assert "version" in data


def test_get_kpi(client):
    """KPI endpoint should return data."""
    response = client.get("/api/v1/kpi")
    assert response.status_code == 200
    data = response.json()
    assert "total_revenue" in data
    assert "total_orders" in data
    assert "total_customers" in data


def test_get_top_customers(client):
    """Top customers endpoint should return list."""
    response = client.get("/api/v1/analytics/top-customers?limit=5")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) <= 5


def test_get_revenue_by_country(client):
    """Revenue by country endpoint should return list."""
    response = client.get("/api/v1/analytics/revenue-by-country")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0


def test_get_monthly_revenue(client):
    """Monthly revenue endpoint should return list."""
    response = client.get("/api/v1/analytics/monthly-revenue")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0


def test_get_product_performance(client):
    """Product performance endpoint should return list."""
    response = client.get("/api/v1/analytics/product-performance?limit=5")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) <= 5


def test_get_segments(client):
    """Segments endpoint should return data."""
    response = client.get("/api/v1/ml/segments")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)


def test_get_churn(client):
    """Churn endpoint should return predictions."""
    response = client.get("/api/v1/ml/churn")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)


def test_recommendations(client):
    """Recommendations endpoint should return data."""
    response = client.get("/api/v1/ml/recommendations/12349?n=3")
    assert response.status_code == 200
    data = response.json()
    assert "customer_id" in data
    assert "recommendations" in data
