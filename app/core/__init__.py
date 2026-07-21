"""
Core Module.

Contains cross-cutting concerns: logging, exceptions, and base classes.
"""

from app.core.logging import get_logger, setup_logging

__all__ = ["setup_logging", "get_logger"]
