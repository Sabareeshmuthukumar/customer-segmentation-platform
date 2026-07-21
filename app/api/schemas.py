"""Pydantic schemas for API request/response models."""

from datetime import datetime

from pydantic import BaseModel, Field


class KPISummary(BaseModel):
    total_revenue: float
    total_orders: int
    total_customers: int
    total_products: int
    avg_order_value: float
    date_range_start: str | None = None
    date_range_end: str | None = None


class CustomerSegment(BaseModel):
    customer_id: int
    segment: int
    segment_label: str
    recency: float
    frequency: float
    monetary: float


class ChurnPrediction(BaseModel):
    customer_id: int
    churn_probability: float
    churn_risk: str


class Recommendation(BaseModel):
    stock_code: str
    score: float
    reason: str


class CustomerRecommendations(BaseModel):
    customer_id: int
    recommendations: list[Recommendation]


class MonthlyRevenue(BaseModel):
    month: str
    total_orders: int
    unique_customers: int
    total_revenue: float
    total_units: int


class CountryRevenue(BaseModel):
    country: str
    total_orders: int
    unique_customers: int
    total_revenue: float
    revenue_pct: float


class ProductPerformance(BaseModel):
    stock_code: str
    description: str
    total_units_sold: int
    total_revenue: float
    num_orders: int
    avg_price: float


class HealthResponse(BaseModel):
    status: str
    database: str
    version: str
