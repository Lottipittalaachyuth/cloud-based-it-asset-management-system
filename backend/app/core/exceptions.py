class ApplicationError(Exception):
    """Base exception for application errors."""

    pass


class NotFoundError(ApplicationError):
    """Raised when a requested resource does not exist."""

    pass


class ConflictError(ApplicationError):
    """Raised when an operation conflicts with existing data."""

    pass


class ValidationError(ApplicationError):
    """Raised when business validation fails."""

    pass
