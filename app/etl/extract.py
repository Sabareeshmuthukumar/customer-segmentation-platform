"""
Data Extraction Pipeline.

Reads the raw Online Retail II CSV file, validates the data,
and generates a profiling report. This is the first stage of the
ETL pipeline (Extract -> Transform -> Load).

Usage:
    python -m app.etl.extract
"""

import sys
from pathlib import Path

import pandas as pd

from app.config.settings import get_settings
from app.core.exceptions import DataNotFoundError, DataValidationError, ETLipelineError
from app.core.logging import get_logger, setup_logging
from app.utils.data_profiler import (
    DatasetProfile,
    print_profile,
    profile_dataframe,
    save_profile_report,
)

logger = get_logger(__name__)

EXPECTED_COLUMNS: list[str] = [
    "Invoice",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "Price",
    "Customer ID",
    "Country",
]

CSV_ENCODING = "ISO-8859-1"


def validate_file_exists(file_path: Path) -> None:
    """
    Check that the source CSV file exists and is non-empty.

    Args:
        file_path: Path to the CSV file.

    Raises:
        DataNotFoundError: If the file does not exist or is empty.
    """
    if not file_path.exists():
        raise DataNotFoundError(
            "Raw dataset",
            str(file_path),
        )
    if file_path.stat().st_size == 0:
        raise DataValidationError(
            f"Raw dataset file is empty: {file_path}"
        )
    logger.info("Source file found | path=%s | size=%s", file_path, _format_size(file_path.stat().st_size))


def read_csv(file_path: Path) -> pd.DataFrame:
    """
    Read the Online Retail II CSV with the correct encoding.

    Handles the ISO-8859-1 encoding specified for this dataset.
    Logs progress and raises clear errors on failure.

    Args:
        file_path: Path to the CSV file.

    Returns:
        pd.DataFrame: Raw data as a DataFrame.

    Raises:
        ETLipelineError: If the CSV cannot be read.
    """
    logger.info("Reading CSV | encoding=%s | path=%s", CSV_ENCODING, file_path)

    try:
        df = pd.read_csv(
            file_path,
            encoding=CSV_ENCODING,
            low_memory=False,
        )
        logger.info("CSV read successfully | rows=%d | cols=%d", len(df), len(df.columns))
        return df
    except UnicodeDecodeError as e:
        raise ETLipelineError(
            "extract",
            f"Encoding error reading CSV: {e}. Expected encoding: {CSV_ENCODING}",
        )
    except pd.errors.ParserError as e:
        raise ETLipelineError(
            "extract",
            f"Failed to parse CSV: {e}",
        )
    except Exception as e:
        raise ETLipelineError("extract", f"Unexpected error reading CSV: {e}")


def validate_columns(df: pd.DataFrame) -> None:
    """
    Verify that the DataFrame contains all expected columns.

    Args:
        df: The DataFrame to validate.

    Raises:
        DataValidationError: If expected columns are missing.
    """
    actual_columns = set(df.columns.str.strip())
    expected_set = set(EXPECTED_COLUMNS)

    missing = expected_set - actual_columns
    if missing:
        raise DataValidationError(
            f"Missing expected columns: {sorted(missing)}. "
            f"Found: {sorted(actual_columns)}"
        )
    logger.info("Column validation passed | expected=%d | found=%d", len(EXPECTED_COLUMNS), len(df.columns))


def extract(source_path: Path | None = None) -> pd.DataFrame:
    """
    Run the full extraction pipeline.

    Validates file exists, reads CSV, validates columns,
    profiles the data, and saves a profiling report.

    Args:
        source_path: Override path to the CSV file.
                     Defaults to settings.raw_data_full_path.

    Returns:
        pd.DataFrame: Raw extracted data.

    Raises:
        ETLipelineError: If any extraction step fails.
    """
    settings = get_settings()
    path = source_path or settings.raw_data_full_path

    logger.info("=" * 50)
    logger.info("EXTRACTION PIPELINE STARTED")
    logger.info("=" * 50)

    try:
        validate_file_exists(path)
        df = read_csv(path)
        validate_columns(df)

        profile: DatasetProfile = profile_dataframe(df)
        print_profile(profile)

        report_path = settings.project_root / "reports" / "raw_data_profile.txt"
        save_profile_report(profile, report_path)

        logger.info("EXTRACTION PIPELINE COMPLETED SUCCESSFULLY")
        logger.info(
            "Summary | rows=%d | cols=%d | memory=%s",
            len(df),
            len(df.columns),
            f"{df.memory_usage(deep=True).sum() / 1024**2:.2f} MB",
        )

        return df

    except (DataNotFoundError, DataValidationError, ETLipelineError):
        raise
    except Exception as e:
        raise ETLipelineError("extract", str(e))


def _format_size(size_bytes: int) -> str:
    """Format file size in human-readable form."""
    for unit in ("B", "KB", "MB", "GB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


if __name__ == "__main__":
    setup_logging(log_level="INFO")
    try:
        raw_df = extract()
        print(f"\nExtraction complete: {len(raw_df):,} rows loaded")
    except Exception as exc:
        logger.error("Extraction failed: %s", exc)
        sys.exit(1)
