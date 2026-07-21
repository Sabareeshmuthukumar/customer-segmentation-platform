"""
Data Transformation Pipeline.

Cleans and transforms the raw extracted DataFrame into analysis-ready data.
Applies filtering, type conversions, column renaming, and derived columns.
This is the second stage of the ETL pipeline (Extract -> Transform -> Load).

Transform steps applied in order:
    1. Remove exact duplicate rows
    2. Drop rows with missing Customer ID
    3. Fill missing Descriptions with 'UNKNOWN'
    4. Remove cancelled invoices (Invoice starts with 'C')
    5. Remove rows with negative quantities (returns)
    6. Remove rows with zero or negative prices
    7. Convert InvoiceDate to datetime
    8. Convert Customer ID from float to int
    9. Rename columns to snake_case
    10. Add line_total derived column (Quantity * Price)
    11. Sort by InvoiceDate

Usage:
    python -m app.etl.transform
"""

import sys
from pathlib import Path

import pandas as pd

from app.config.settings import get_settings
from app.core.exceptions import DataValidationError, ETLipelineError
from app.core.logging import get_logger, setup_logging
from app.etl.extract import extract
from app.utils.data_profiler import (
    print_profile,
    profile_dataframe,
    save_profile_report,
)

logger = get_logger(__name__)

COLUMN_RENAME_MAP: dict[str, str] = {
    "Invoice": "invoice",
    "StockCode": "stock_code",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoice_date",
    "Price": "price",
    "Customer ID": "customer_id",
    "Country": "country",
}


def remove_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """
    Remove exact duplicate rows.

    Args:
        df: Input DataFrame.

    Returns:
        DataFrame with duplicates removed.
    """
    before = len(df)
    df = df.drop_duplicates()
    removed = before - len(df)
    if removed > 0:
        logger.info("Removed %d duplicate rows", removed)
    else:
        logger.info("No duplicate rows found")
    return df


def drop_missing_customer_ids(df: pd.DataFrame) -> pd.DataFrame:
    """
    Drop rows where Customer ID is missing.

    Orders without a customer ID cannot be used for customer-level
    analytics, segmentation, or RFM analysis.

    Args:
        df: Input DataFrame.

    Returns:
        DataFrame without rows missing Customer ID.
    """
    before = len(df)
    missing_count = df["Customer ID"].isna().sum()
    df = df.dropna(subset=["Customer ID"])
    if missing_count > 0:
        logger.info("Dropped %d rows with missing Customer ID", missing_count)
    return df


def fill_missing_descriptions(df: pd.DataFrame) -> pd.DataFrame:
    """
    Fill missing Description values with 'UNKNOWN'.

    Product descriptions are not critical for order-level analytics,
    so we keep the row and mark the description as unknown.

    Args:
        df: Input DataFrame.

    Returns:
        DataFrame with filled descriptions.
    """
    missing_count = df["Description"].isna().sum()
    if missing_count > 0:
        df["Description"] = df["Description"].fillna("UNKNOWN")
        logger.info("Filled %d missing descriptions with 'UNKNOWN'", missing_count)
    return df


def remove_cancelled_invoices(df: pd.DataFrame) -> pd.DataFrame:
    """
    Remove cancelled invoices (Invoice starts with 'C').

    Cancelled transactions represent returns/cancellations and are
    excluded from sales analysis. They will be analysed separately
    in the retention module.

    Args:
        df: Input DataFrame.

    Returns:
        DataFrame without cancelled invoices.
    """
    before = len(df)
    cancelled_mask = df["Invoice"].astype(str).str.startswith("C", na=False)
    cancelled_count = cancelled_mask.sum()
    df = df[~cancelled_mask]
    if cancelled_count > 0:
        logger.info("Removed %d cancelled invoices", cancelled_count)
    return df


def remove_negative_quantities(df: pd.DataFrame) -> pd.DataFrame:
    """
    Remove rows with negative quantities.

    Negative quantities represent returns or adjustments. These are
    filtered out from the standard order analysis.

    Args:
        df: Input DataFrame.

    Returns:
        DataFrame without negative quantities.
    """
    before = len(df)
    negative_mask = df["Quantity"] < 0
    negative_count = negative_mask.sum()
    df = df[~negative_mask]
    if negative_count > 0:
        logger.info("Removed %d rows with negative quantities", negative_count)
    return df


def remove_invalid_prices(df: pd.DataFrame) -> pd.DataFrame:
    """
    Remove rows with zero or negative prices.

    Zero or negative prices indicate data entry errors, free items,
    or promotional entries that should not be included in revenue analysis.

    Args:
        df: Input DataFrame.

    Returns:
        DataFrame with valid positive prices only.
    """
    before = len(df)
    invalid_mask = df["Price"] <= 0
    invalid_count = invalid_mask.sum()
    df = df[~invalid_mask]
    if invalid_count > 0:
        logger.info("Removed %d rows with zero or negative prices", invalid_count)
    return df


def convert_types(df: pd.DataFrame) -> pd.DataFrame:
    """
    Convert columns to appropriate data types.

    - InvoiceDate: string -> datetime64[ns]
    - Customer ID: float64 -> int64

    Args:
        df: Input DataFrame.

    Returns:
        DataFrame with corrected types.
    """
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"], errors="coerce")
    df["Customer ID"] = df["Customer ID"].astype("int64")

    logger.info(
        "Type conversions applied | InvoiceDate=%s | Customer ID=%s",
        df["InvoiceDate"].dtype,
        df["Customer ID"].dtype,
    )
    return df


def rename_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Rename columns from PascalCase to snake_case.

    Ensures consistency across the codebase and database schema.

    Args:
        df: Input DataFrame.

    Returns:
        DataFrame with renamed columns.
    """
    df = df.rename(columns=COLUMN_RENAME_MAP)
    logger.info("Columns renamed to snake_case: %s", list(df.columns))
    return df


def add_derived_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add derived columns for downstream analytics.

    - line_total: Quantity * Price (revenue for each order item)

    Args:
        df: Input DataFrame.

    Returns:
        DataFrame with derived columns added.
    """
    df["line_total"] = df["quantity"] * df["price"]
    df["line_total"] = df["line_total"].round(2)
    logger.info("Added derived column 'line_total'")
    return df


def validate_cleaned_data(df: pd.DataFrame) -> None:
    """
    Validate the cleaned DataFrame meets quality requirements.

    Args:
        df: Cleaned DataFrame to validate.

    Raises:
        DataValidationError: If validation checks fail.
    """
    checks: list[tuple[str, bool]] = [
        ("No null customer_id", df["customer_id"].isna().sum() == 0),
        ("No negative quantities", (df["quantity"] < 0).sum() == 0),
        ("No zero/negative prices", (df["price"] <= 0).sum() == 0),
        ("No cancelled invoices", df["invoice"].astype(str).str.startswith("C").sum() == 0),
        ("No duplicate rows", df.duplicated().sum() == 0),
        ("All dates are datetime", pd.api.types.is_datetime64_any_dtype(df["invoice_date"])),
        ("Customer ID is int", pd.api.types.is_integer_dtype(df["customer_id"])),
        ("line_total exists", "line_total" in df.columns),
        ("Rows remaining", len(df) > 0),
    ]

    failed_checks = [name for name, passed in checks if not passed]

    if failed_checks:
        raise DataValidationError(
            f"Cleaned data failed validation: {failed_checks}"
        )

    logger.info("Data validation passed | all %d checks passed", len(checks))


def transform(df: pd.DataFrame) -> pd.DataFrame:
    """
    Run the full transformation pipeline.

    Applies all cleaning steps in sequence, profiles the result,
    validates quality, and saves the cleaned dataset.

    Args:
        df: Raw DataFrame from the extract pipeline.

    Returns:
        Cleaned DataFrame ready for loading.

    Raises:
        ETLipelineError: If any transformation step fails.
    """
    logger.info("=" * 50)
    logger.info("TRANSFORMATION PIPELINE STARTED")
    logger.info("=" * 50)
    logger.info("Input rows: %d", len(df))

    try:
        df = remove_duplicates(df)
        df = drop_missing_customer_ids(df)
        df = fill_missing_descriptions(df)
        df = remove_cancelled_invoices(df)
        df = remove_negative_quantities(df)
        df = remove_invalid_prices(df)
        df = convert_types(df)
        df = rename_columns(df)
        df = add_derived_columns(df)
        df = df.sort_values("invoice_date").reset_index(drop=True)

        validate_cleaned_data(df)

        settings = get_settings()
        profile = profile_dataframe(df)
        print_profile(profile)

        report_path = settings.project_root / "reports" / "cleaned_data_profile.txt"
        save_profile_report(profile, report_path)

        output_path = settings.processed_data_full_path
        output_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(output_path, index=False, encoding="utf-8")
        logger.info("Cleaned data saved to %s", output_path)

        logger.info("TRANSFORMATION PIPELINE COMPLETED SUCCESSFULLY")
        logger.info("Output rows: %d | columns: %d", len(df), len(df.columns))

        return df

    except DataValidationError:
        raise
    except Exception as e:
        raise ETLpipelineError("transform", str(e))


if __name__ == "__main__":
    setup_logging(log_level="INFO")
    try:
        raw_df = extract()
        cleaned_df = transform(raw_df)
        print(f"\nTransform complete: {len(cleaned_df):,} rows after cleaning")
    except Exception as exc:
        logger.error("Transform failed: %s", exc)
        sys.exit(1)
