"""Custom exception hierarchy for the Mumbai Atlas Python library."""

from __future__ import annotations


class MumbaiAtlasError(Exception):
    """Base exception for all Mumbai Atlas library errors."""


class UnknownRailwayError(MumbaiAtlasError, ValueError):
    """Raised when an unsupported railway identifier is requested."""


class UnknownDatasetError(MumbaiAtlasError, ValueError):
    """Raised when an unknown dataset key is requested from the registry."""


class DatasetNotFoundError(MumbaiAtlasError, FileNotFoundError):
    """Raised when a required local dataset file or bundle cannot be found."""


class IncompatibleBundleError(MumbaiAtlasError, ValueError):
    """Raised when a dataset bundle is incompatible with the library version or fails SHA-256 verification."""


class TrainNotFoundError(MumbaiAtlasError, LookupError):
    """Raised when a requested train_id or train_number does not exist in a railway."""
