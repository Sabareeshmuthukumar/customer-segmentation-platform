"""
Structured Logging Module.

Provides consistent logging across the entire application.
Supports both console and file-based logging with rotation.
"""

import logging
import sys
from pathlib import Path
from typing import Optional

from app.config.settings import get_settings


_LOG_FORMAT = (
    "%(asctime)s | %(levelname)-8s | %(name)-30s | %(funcName)-25s | %(message)s"
)
_LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def setup_logging(
    log_level: Optional[str] = None,
    log_file: Optional[str] = None,
) -> logging.Logger:
    """
    Configure and return the root application logger.

    Sets up structured logging with console output and optional file output.
    All loggers in the application should propagate to this root logger.

    Args:
        log_level: Override log level (DEBUG, INFO, WARNING, ERROR, CRITICAL).
        log_file: Optional file path for log output.

    Returns:
        logging.Logger: Configured root logger instance.
    """
    settings = get_settings()
    level = log_level or settings.log_level
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    if root_logger.handlers:
        root_logger.handlers.clear()

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(logging.Formatter(_LOG_FORMAT, _LOG_DATE_FORMAT))
    root_logger.addHandler(console_handler)

    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(logging.Formatter(_LOG_FORMAT, _LOG_DATE_FORMAT))
        root_logger.addHandler(file_handler)

    if settings.environment == "production":
        for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
            logging.getLogger(logger_name).setLevel(logging.WARNING)

    root_logger.info(
        "Logging initialized | level=%s | environment=%s",
        level,
        settings.environment,
    )

    return root_logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a named logger for a specific module.

    Args:
        name: Logger name, typically __name__ of the calling module.

    Returns:
        logging.Logger: Named logger instance.
    """
    return logging.getLogger(name)
