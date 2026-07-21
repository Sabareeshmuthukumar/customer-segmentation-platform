"""
Generate a sample dataset for testing when the full dataset is not available.

Creates a synthetic CSV matching the Online Retail II schema with realistic
data quality issues: duplicates, cancelled invoices, missing Customer IDs,
negative quantities, and zero prices. This ensures the transform pipeline
can be validated end-to-end.
"""

import numpy as np
import pandas as pd

from app.config.settings import get_settings
from app.core.logging import get_logger, setup_logging

logger = get_logger(__name__)

COUNTRIES: list[str] = [
    "United Kingdom", "France", "Germany", "Netherlands", "EIRE",
    "Spain", "Australia", "Portugal", "Italy", "Belgium",
]

PRODUCTS: list[tuple[str, str]] = [
    ("22423", "REGENCY CAKESTAND 3 TIER"),
    ("85123A", "WHITE HANGING HEART T-LIGHT HOLDER"),
    ("71053", "METAL LANTERN"),
    ("84406B", "CREAM CUPID HEARTS COAT HANGER"),
    ("84029G", "KNITTED UNION FLAG HOT WATER BOTTLE"),
    ("84029E", "RED WOOLLY HOTTIE WHITE HEART."),
    ("22752", "SET OF 3 RETROSPOT TEA CANISTERS"),
    ("22633", "HAND WARMER UNION JACK"),
    ("22632", "HAND WARMER RED POLKA DOT"),
    ("84879", "ASSORTED COLOUR BIRD ORNAMENT"),
]


def generate_sample_data(n_rows: int = 5000) -> pd.DataFrame:
    """
    Generate synthetic retail data with realistic data quality issues.

    Issues included:
    - ~3% duplicate rows
    - ~5% cancelled invoices (Invoice starts with 'C')
    - ~5% missing Customer IDs
    - Negative quantities on returns
    - ~2% zero-price rows (free items / data entry errors)

    Args:
        n_rows: Number of rows to generate.

    Returns:
        pd.DataFrame: Synthetic data with correct columns and intentional issues.
    """
    rng = np.random.default_rng(seed=42)

    invoices = []
    stock_codes = []
    descriptions = []
    quantities = []
    prices = []
    customer_ids = []
    countries = []

    for i in range(n_rows):
        invoice_num = 100000 + i // 5

        # ~5% cancelled invoices: prefix invoice with 'C'
        if rng.random() < 0.05:
            invoice_str = f"C{invoice_num}"
            qty = -int(rng.integers(1, 20))
        elif rng.random() < 0.02:
            invoice_str = str(invoice_num)
            qty = -int(rng.integers(1, 5))
        else:
            invoice_str = str(invoice_num)
            qty = int(rng.integers(1, 50))

        invoices.append(invoice_str)
        quantities.append(qty)

        product = PRODUCTS[rng.integers(0, len(PRODUCTS))]
        stock_codes.append(product[0])
        descriptions.append(product[1])

        # ~2% zero-price rows
        if rng.random() < 0.02:
            prices.append(0.0)
        else:
            prices.append(round(float(rng.uniform(0.1, 50.0)), 2))

        # ~5% missing Customer IDs
        if rng.random() < 0.05:
            customer_ids.append(np.nan)
        else:
            customer_ids.append(float(rng.integers(12345, 18000)))

        countries.append(COUNTRIES[rng.integers(0, len(COUNTRIES))])

    n = len(invoices)
    dates = pd.date_range("2019-12-01", "2020-12-07", periods=n)

    df = pd.DataFrame({
        "Invoice": invoices,
        "StockCode": stock_codes,
        "Description": descriptions,
        "Quantity": quantities,
        "InvoiceDate": dates.strftime("%Y-%m-%d %H:%M:%S"),
        "Price": prices,
        "Customer ID": customer_ids,
        "Country": countries,
    })

    # Inject ~3% exact duplicate rows
    n_dupes = int(n_rows * 0.03)
    dupe_indices = rng.choice(n, size=n_dupes, replace=True)
    dupes = df.iloc[dupe_indices].copy()
    df = pd.concat([df, dupes], ignore_index=True)

    # Inject rows with missing Description
    n_missing_desc = int(n_rows * 0.01)
    desc_indices = rng.choice(len(df), size=n_missing_desc, replace=False)
    df.loc[desc_indices, "Description"] = np.nan

    return df


def main() -> None:
    """Generate and save sample data."""
    settings = get_settings()
    output_path = settings.raw_data_full_path

    logger.info("Generating sample dataset with realistic data quality issues")
    df = generate_sample_data(n_rows=5000)
    df.to_csv(output_path, index=False, encoding="ISO-8859-1")

    logger.info("Sample data saved | path=%s | rows=%d", output_path, len(df))
    print(f"Sample data saved to: {output_path}")
    print(f"  Rows: {len(df):,}")
    print(f"  Columns: {list(df.columns)}")
    print(f"  Duplicates: {df.duplicated().sum():,}")
    print(f"  Cancelled invoices: {df['Invoice'].str.startswith('C').sum():,}")
    print(f"  Missing Customer ID: {df['Customer ID'].isna().sum():,}")
    print(f"  Negative quantities: {(df['Quantity'] < 0).sum():,}")
    print(f"  Zero prices: {(df['Price'] == 0).sum():,}")


if __name__ == "__main__":
    setup_logging(log_level="INFO")
    main()
