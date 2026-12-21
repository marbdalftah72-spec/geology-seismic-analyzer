"""Typed exceptions for the Geology Seismic Analyzer."""


class SeismicError(Exception):
    """Base class for all domain errors."""


class ValidationError(SeismicError, ValueError):
    """Raised when user or file input fails validation."""


class NotFoundError(SeismicError, LookupError):
    """Raised when a catalog or store record does not exist."""


class DuplicateError(SeismicError, ValueError):
    """Raised when an identifier already exists."""


class LocationError(SeismicError):
    """Raised when hypocenter location cannot be determined."""


class FormatError(SeismicError, ValueError):
    """Raised when an import/export payload is malformed."""


class StoreError(SeismicError):
    """Raised when persistence fails."""
