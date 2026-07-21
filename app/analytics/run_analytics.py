"""
Run all analytics queries and save reports.
"""
import sys
sys.path.insert(0, r"C:\Projects\customer-segmentation-platform")

import json
from pathlib import Path

import pandas as pd

from app.analytics.queries import (
    top_customers_by_revenue,
    revenue_by_country,
    monthly_revenue,
    product_performance,
    kpi_summary,
    customer_order_frequency,
)
from app.database.connection import get_session_factory
from app.core.logging import setup_logging

REPORTS_DIR = Path(r"C:\Projects\customer-segmentation-platform\reports")


def main():
    setup_logging(log_level="INFO")
    session = get_session_factory()()

    print("=" * 60)
    print("CUSTOMER SEGMENTATION PLATFORM - ANALYTICS REPORT")
    print("=" * 60)

    # 1. KPI Summary
    kpis = kpi_summary(session)
    print("\n--- KPI Summary ---")
    for key, value in kpis.items():
        print(f"  {key:25s}: {value}")

    with open(REPORTS_DIR / "kpi_summary.json", "w") as f:
        json.dump(kpis, f, indent=2)

    # 2. Top Customers
    print("\n--- Top 10 Customers by Revenue ---")
    top_cust = top_customers_by_revenue(session, limit=10)
    print(top_cust.to_string(index=False))
    top_cust.to_csv(REPORTS_DIR / "top_customers.csv", index=False)

    # 3. Revenue by Country
    print("\n--- Revenue by Country ---")
    countries = revenue_by_country(session)
    print(countries.to_string(index=False))
    countries.to_csv(REPORTS_DIR / "revenue_by_country.csv", index=False)

    # 4. Monthly Revenue
    print("\n--- Monthly Revenue ---")
    monthly = monthly_revenue(session)
    print(monthly.to_string(index=False))
    monthly.to_csv(REPORTS_DIR / "monthly_revenue.csv", index=False)

    # 5. Product Performance
    print("\n--- Top 10 Products ---")
    products = product_performance(session, limit=10)
    print(products.to_string(index=False))
    products.to_csv(REPORTS_DIR / "product_performance.csv", index=False)

    # 6. Customer Order Frequency
    print("\n--- Customer Order Frequency Distribution ---")
    freq = customer_order_frequency(session)
    print(freq["order_count"].describe().to_string())
    freq.to_csv(REPORTS_DIR / "customer_order_frequency.csv", index=False)

    session.close()
    print(f"\n--- Reports saved to {REPORTS_DIR} ---")
    print("=" * 60)


if __name__ == "__main__":
    main()
