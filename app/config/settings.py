"""
Application Configuration Module.

Loads settings from environment variables and .env files using pydantic-settings.
Centralizes all configuration for the Customer Segmentation Platform.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "Customer Segmentation Platform"
    app_version: str = "1.0.0"
    environment: Literal["development", "staging", "production"] = "development"
    debug: bool = True
    log_level: str = "INFO"

    # Server
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    # Database
    database_url_override: str = ""  # Set DATABASE_URL_OVERRIDE env var to override (e.g. sqlite:///data/database.db)
    database_host: str = "localhost"
    database_port: int = 5432
    database_name: str = "customer_segmentation"
    database_user: str = "postgres"
    database_password: str = ""

    # Data Paths
    raw_data_path: str = "data/raw/online_retail_II.csv"
    processed_data_path: str = "data/processed/cleaned_retail.csv"
    features_data_path: str = "data/processed/customer_features.csv"
    models_path: str = "models/"

    # ML Parameters
    random_state: int = 42
    test_size: float = 0.2
    n_clusters: int = 4

    @property
    def database_url(self) -> str:
        """
        Construct SQLAlchemy database URL.

        Uses database_url_override if set, otherwise constructs
        from individual PostgreSQL settings.
        """
        if self.database_url_override:
            return self.database_url_override
        return (
            f"postgresql+psycopg://{self.database_user}:{self.database_password}"
            f"@{self.database_host}:{self.database_port}/{self.database_name}"
        )

    @property
    def async_database_url(self) -> str:
        """Construct async SQLAlchemy database URL."""
        return (
            f"postgresql+psycopg://{self.database_user}:{self.database_password}"
            f"@{self.database_host}:{self.database_port}/{self.database_name}"
        )

    @property
    def project_root(self) -> Path:
        """Return the project root directory."""
        return Path(__file__).resolve().parent.parent.parent

    @property
    def raw_data_full_path(self) -> Path:
        """Return full path to raw data file."""
        return self.project_root / self.raw_data_path

    @property
    def processed_data_full_path(self) -> Path:
        """Return full path to processed data file."""
        return self.project_root / self.processed_data_path

    @property
    def features_data_full_path(self) -> Path:
        """Return full path to features data file."""
        return self.project_root / self.features_data_path

    @property
    def models_full_path(self) -> Path:
        """Return full path to models directory."""
        return self.project_root / self.models_path


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached application settings.

    Uses lru_cache to ensure settings are loaded only once
    during the application lifecycle.

    Returns:
        Settings: Application settings instance.
    """
    return Settings()
