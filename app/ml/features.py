"""
Feature Engineering Module.

Builds customer-level features from transaction data for ML pipelines.
RFM analysis + additional behavioral features.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import get_logger

logger = get_logger(__name__)

FEATURES_DIR = Path(r"C:\Projects\customer-segmentation-platform\data\features")
FEATURES_DIR.mkdir(parents=True, exist_ok=True)


def build_rfm_features(session: Session, reference_date: str | None = None) -> pd.DataFrame:
    """Build RFM (Recency, Frequency, Monetary) features per customer."""
    if reference_date is None:
        max_date = session.execute(
            text("SELECT MAX(invoice_date) FROM orders")
        ).scalar()
        reference_date = str(max_date)

    query = text("""
        SELECT
            o.customer_id,
            o.invoice,
            o.invoice_date,
            oi.line_total
        FROM orders o
        JOIN order_items oi ON o.invoice = oi.invoice
        ORDER BY o.customer_id
    """)
    df = pd.read_sql(query, session.bind)
    df["invoice_date"] = pd.to_datetime(df["invoice_date"])
    ref_dt = pd.to_datetime(reference_date)

    rfm = df.groupby("customer_id").agg(
        recency=("invoice_date", lambda x: (ref_dt - x.max()).days),
        frequency=("invoice", "nunique"),
        monetary=("line_total", "sum"),
    ).reset_index()

    rfm["avg_order_value"] = rfm["monetary"] / rfm["frequency"]

    logger.info("build_rfm_features: %d customers", len(rfm))
    return rfm


def build_behavioral_features(session: Session) -> pd.DataFrame:
    """Build additional behavioral features per customer."""
    query = text("""
        SELECT
            o.customer_id,
            o.invoice,
            o.invoice_date,
            oi.stock_code,
            oi.quantity,
            oi.line_total
        FROM orders o
        JOIN order_items oi ON o.invoice = oi.invoice
    """)
    df = pd.read_sql(query, session.bind)
    df["invoice_date"] = pd.to_datetime(df["invoice_date"])

    features = df.groupby("customer_id").agg(
        total_items_purchased=("quantity", "sum"),
        unique_products=("stock_code", "nunique"),
        total_orders=("invoice", "nunique"),
        first_purchase=("invoice_date", "min"),
        last_purchase=("invoice_date", "max"),
    ).reset_index()

    max_date = df["invoice_date"].max()
    features["customer_tenure_days"] = (max_date - features["first_purchase"]).dt.days
    features["days_since_last_purchase"] = (max_date - features["last_purchase"]).dt.days
    features["avg_items_per_order"] = features["total_items_purchased"] / features["total_orders"]
    features["avg_products_per_order"] = features["unique_products"] / features["total_orders"]

    features.drop(columns=["first_purchase", "last_purchase"], inplace=True)

    logger.info("build_behavioral_features: %d customers", len(features))
    return features


def build_geographic_features(session: Session) -> pd.DataFrame:
    """Build country-based features."""
    query = text("""
        SELECT
            o.customer_id,
            c.country,
            COUNT(DISTINCT o.invoice) AS order_count,
            SUM(oi.line_total) AS total_spent
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        JOIN order_items oi ON o.invoice = oi.invoice
        GROUP BY o.customer_id, c.country
    """)
    df = pd.read_sql(query, session.bind)

    country_stats = df.groupby("country").agg(
        country_avg_spent=("total_spent", "mean"),
        country_customer_count=("customer_id", "nunique"),
    ).reset_index()

    geo = df.merge(country_stats, on="country", how="left")
    geo["spend_vs_country_avg"] = geo["total_spent"] / geo["country_avg_spent"]

    geo = geo[["customer_id", "country", "spend_vs_country_avg", "country_customer_count"]]
    logger.info("build_geographic_features: %d customers", len(geo))
    return geo


def build_all_features(session: Session) -> pd.DataFrame:
    """Combine all feature sets into a single customer-level DataFrame."""
    rfm = build_rfm_features(session)
    behavioral = build_behavioral_features(session)
    geo = build_geographic_features(session)

    features = rfm.merge(behavioral, on="customer_id", how="outer")
    features = features.merge(geo[["customer_id", "spend_vs_country_avg", "country_customer_count"]],
                               on="customer_id", how="left")

    features = features.fillna(0)

    logger.info("build_all_features: %d customers, %d features", len(features), len(features.columns) - 1)
    return features


def save_features(features: pd.DataFrame, name: str = "customer_features") -> Path:
    """Save features to CSV."""
    out_path = FEATURES_DIR / f"{name}.csv"
    features.to_csv(out_path, index=False)
    logger.info("Features saved to %s", out_path)
    return out_path


def main():
    from app.database.connection import get_session_factory
    from app.core.logging import setup_logging

    setup_logging(log_level="INFO")
    session = get_session_factory()()

    features = build_all_features(session)
    out = save_features(features)
    print(f"\nFeature matrix saved: {out}")
    print(f"Shape: {features.shape}")
    print(f"Columns: {list(features.columns)}")
    print(f"\nSample:\n{features.head()}")
    print(f"\nDescribe:\n{features.describe().round(2)}")

    session.close()


if __name__ == "__main__":
    main()
