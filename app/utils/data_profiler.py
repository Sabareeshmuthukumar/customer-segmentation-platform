"""
Data Profiling Utility.

Generates comprehensive profiles of pandas DataFrames including
schema info, missing values, duplicates, and statistical summaries.
Used by the ETL pipeline to validate data quality at each stage.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ColumnProfile:
    """Profile information for a single column."""

    name: str
    dtype: str
    non_null_count: int
    null_count: int
    null_percentage: float
    unique_count: int
    memory_usage: int
    sample_values: list[Any] = field(default_factory=list)


@dataclass
class DatasetProfile:
    """Complete profile of a dataset."""

    row_count: int
    column_count: int
    memory_usage_bytes: int
    duplicate_rows: int
    duplicate_percentage: float
    columns: list[ColumnProfile] = field(default_factory=list)
    dtypes_summary: dict[str, int] = field(default_factory=dict)


def profile_dataframe(
    df: pd.DataFrame,
    sample_size: int = 5,
) -> DatasetProfile:
    """
    Generate a comprehensive profile of a DataFrame.

    Analyzes shape, data types, missing values, duplicates, and
    memory usage. Produces a structured DatasetProfile object.

    Args:
        df: The DataFrame to profile.
        sample_size: Number of sample values to include per column.

    Returns:
        DatasetProfile: Complete profiling result.
    """
    logger.info("Profiling DataFrame with %d rows and %d columns", len(df), len(df.columns))

    memory_usage = int(df.memory_usage(deep=True).sum())
    duplicate_count = int(df.duplicated().sum())

    column_profiles: list[ColumnProfile] = []
    for col in df.columns:
        series = df[col]
        null_count = int(series.isnull().sum())
        total = len(series)

        sample_values = series.dropna().head(sample_size).tolist()
        sample_values = [
            v.item() if hasattr(v, "item") else v for v in sample_values
        ]

        column_profiles.append(
            ColumnProfile(
                name=col,
                dtype=str(series.dtype),
                non_null_count=total - null_count,
                null_count=null_count,
                null_percentage=round((null_count / total) * 100, 2) if total > 0 else 0.0,
                unique_count=int(series.nunique()),
                memory_usage=int(series.memory_usage(deep=True)),
                sample_values=sample_values,
            )
        )

    dtypes_summary: dict[str, int] = {}
    for dtype in df.dtypes.unique():
        dtype_str = str(dtype)
        dtypes_summary[dtype_str] = int((df.dtypes == dtype).sum())

    profile = DatasetProfile(
        row_count=len(df),
        column_count=len(df.columns),
        memory_usage_bytes=memory_usage,
        duplicate_rows=duplicate_count,
        duplicate_percentage=round((duplicate_count / len(df)) * 100, 2) if len(df) > 0 else 0.0,
        columns=column_profiles,
        dtypes_summary=dtypes_summary,
    )

    logger.info(
        "Profile complete | rows=%d | cols=%d | memory=%s | duplicates=%d (%.1f%%)",
        profile.row_count,
        profile.column_count,
        _format_bytes(profile.memory_usage_bytes),
        profile.duplicate_rows,
        profile.duplicate_percentage,
    )

    return profile


def print_profile(profile: DatasetProfile) -> None:
    """
    Print a human-readable summary of a DatasetProfile.

    Args:
        profile: The DatasetProfile to display.
    """
    print("\n" + "=" * 70)
    print("DATASET PROFILE")
    print("=" * 70)
    print(f"  Rows:                {profile.row_count:,}")
    print(f"  Columns:             {profile.column_count}")
    print(f"  Memory Usage:        {_format_bytes(profile.memory_usage_bytes)}")
    print(f"  Duplicate Rows:      {profile.duplicate_rows:,} ({profile.duplicate_percentage}%)")
    print(f"  Dtype Distribution:  {profile.dtypes_summary}")

    print("\n" + "-" * 70)
    print("COLUMN DETAILS")
    print("-" * 70)

    for col in profile.columns:
        null_flag = " ** HAS NULLS **" if col.null_count > 0 else ""
        print(f"\n  [{col.name}] ({col.dtype}){null_flag}")
        print(f"    Non-null:  {col.non_null_count:,} / {col.non_null_count + col.null_count:,} "
              f"({col.null_percentage}% missing)")
        print(f"    Unique:    {col.unique_count:,}")
        print(f"    Samples:   {col.sample_values}")

    print("\n" + "=" * 70)


def save_profile_report(
    profile: DatasetProfile,
    output_path: Path,
) -> None:
    """
    Save the profiling report to a text file.

    Args:
        profile: The DatasetProfile to save.
        output_path: File path for the report.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = []
    lines.append("DATASET PROFILE REPORT")
    lines.append("=" * 70)
    lines.append(f"  Rows:                {profile.row_count:,}")
    lines.append(f"  Columns:             {profile.column_count}")
    lines.append(f"  Memory Usage:        {_format_bytes(profile.memory_usage_bytes)}")
    lines.append(f"  Duplicate Rows:      {profile.duplicate_rows:,} ({profile.duplicate_percentage}%)")
    lines.append(f"  Dtype Distribution:  {profile.dtypes_summary}")
    lines.append("")
    lines.append("COLUMN DETAILS")
    lines.append("-" * 70)

    for col in profile.columns:
        lines.append(f"\n  [{col.name}] ({col.dtype})")
        lines.append(f"    Non-null:  {col.non_null_count:,} / {col.non_null_count + col.null_count:,} "
                     f"({col.null_percentage}% missing)")
        lines.append(f"    Unique:    {col.unique_count:,}")
        lines.append(f"    Samples:   {col.sample_values}")

    lines.append("\n" + "=" * 70)

    output_path.write_text("\n".join(lines), encoding="utf-8")
    logger.info("Profile report saved to %s", output_path)


def _format_bytes(size_bytes: int) -> str:
    """Convert bytes to a human-readable string."""
    for unit in ("B", "KB", "MB", "GB"):
        if size_bytes < 1024:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.2f} TB"
