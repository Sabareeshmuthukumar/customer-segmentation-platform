"""
Custom Exception Classes.

Domain-specific exceptions for the Customer Segmentation Platform.
Provides clear error hierarchy for better debugging and error handling.
"""


class AppError(Exception):
    """Base exception for all application errors."""

    def __init__(self, message: str = "An application error occurred") -> None:
        self.message = message
        super().__init__(self.message)


class DataNotFoundError(AppError):
    """Raised when requested data does not exist."""

    def __init__(self, resource: str = "Resource", identifier: str = "") -> None:
        msg = f"{resource} not found"
        if identifier:
            msg = f"{resource} with identifier '{identifier}' not found"
        super().__init__(msg)


class DataValidationError(AppError):
    """Raised when data fails validation checks."""

    def __init__(self, message: str = "Data validation failed") -> None:
        super().__init__(message)


class ETLipelineError(AppError):
    """Raised when an ETL pipeline step fails."""

    def __init__(self, step: str, message: str = "") -> None:
        msg = f"ETL pipeline failed at step: {step}"
        if message:
            msg = f"{msg} - {message}"
        super().__init__(msg)


class DatabaseError(AppError):
    """Raised when a database operation fails."""

    def __init__(self, operation: str = "database operation", message: str = "") -> None:
        msg = f"Database error during {operation}"
        if message:
            msg = f"{msg}: {message}"
        super().__init__(msg)


class ModelError(AppError):
    """Raised when a machine learning model operation fails."""

    def __init__(self, message: str = "Model operation failed") -> None:
        super().__init__(message)
