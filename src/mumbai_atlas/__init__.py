"""Mumbai Atlas - Python library for validated Mumbai urban-mobility datasets (Urbionic)."""

from .atlas import LIBRARY_VERSION, MumbaiAtlas
from .bundles import resolve_cache_dir
from .exceptions import (
    DatasetNotFoundError,
    IncompatibleBundleError,
    MumbaiAtlasError,
    TrainNotFoundError,
    UnknownDatasetError,
    UnknownRailwayError,
)
from .railway import Railway
from .registry import DatasetRegistry, DatasetSpec, RailwaySpec

__version__ = LIBRARY_VERSION

__all__ = [
    "MumbaiAtlas",
    "Railway",
    "DatasetRegistry",
    "DatasetSpec",
    "RailwaySpec",
    "resolve_cache_dir",
    "MumbaiAtlasError",
    "UnknownRailwayError",
    "UnknownDatasetError",
    "DatasetNotFoundError",
    "IncompatibleBundleError",
    "TrainNotFoundError",
    "__version__",
]
