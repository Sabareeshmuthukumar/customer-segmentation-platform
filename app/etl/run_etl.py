"""
Full ETL Pipeline Runner.

Executes the complete Extract -> Transform -> Load pipeline.
Can be run as a standalone script or imported as a module.

Usage:
    python -m app.etl.run_etl
"""

import sys
from pathlib import Path

import pandas as pd

from app.config.settings import get_settings
from app.core.logging import setup_logging
from app.etl.extract import extract
from app.etl.load import LoadResult, load
from app.etl.transform import transform

logger = __import__("logging").getLogger(__name__)


def run_full_pipeline() -> LoadResult:
    """
    Execute the full ETL pipeline: Extract -> Transform -> Load.

    Returns:
        LoadResult: Summary of the load operation.
    """
    settings = get_settings()

    logger.info("=" * 60)
    logger.info("FULL ETL PIPELINE STARTED")
    logger.info("=" * 60)
    logger.info("Environment: %s", settings.environment)
    logger.info("Database: %s", settings.database_url[:50] + "...")
    logger.info("Raw data: %s", settings.raw_data_full_path)

    # Extract
    logger.info("\n--- STAGE 1: EXTRACT ---")
    raw_df = extract()
    logger.info("Extract complete: %d rows", len(raw_df))

    # Transform
    logger.info("\n--- STAGE 2: TRANSFORM ---")
    cleaned_df = transform(raw_df)
    logger.info("Transform complete: %d rows", len(cleaned_df))

    # Load
    logger.info("\n--- STAGE 3: LOAD ---")
    result = load(cleaned_df)

    logger.info("=" * 60)
    logger.info("FULL ETL PIPELINE COMPLETED SUCCESSFULLY")
    logger.info("=" * 60)
    logger.info("Final counts:")
    logger.info("  Customers:    %d", result.customers_loaded)
    logger.info("  Products:     %d", result.products_loaded)
    logger.info("  Orders:       %d", result.orders_loaded)
    logger.info("  Order Items:  %d", result.order_items_loaded)

    return result


if __name__ == "__main__":
    setup_logging(log_level="INFO")
    try:
        result = run_full_pipeline()
        print(f"\nETL Pipeline Complete!")
        print(f"  Customers loaded:    {result.customers_loaded:,}")
        print(f"  Products loaded:     {result.products_loaded:,}")
        print(f"  Orders loaded:       {result.orders_loaded:,}")
        print(f"  Order Items loaded:  {result.order_items_loaded:,}")
    except Exception as exc:
        logger.error("ETL Pipeline failed: %s", exc, exc_info=True)
        sys.exit(1)
