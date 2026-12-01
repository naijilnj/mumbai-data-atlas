"""Mumbai Atlas - Python library for validated Mumbai urban-mobility datasets (Urbionic)."""

from .atlas import MumbaiAtlas
from .exceptions import (
    DatasetNotFoundError,
    MumbaiAtlasError,
    TrainNotFoundError,
    UnknownDatasetError,
    UnknownRailwayError,
)
from .railway import Railway
from .registry import DatasetRegistry, DatasetSpec, RailwaySpec

__version__ = "0.1.0"

__all__ = [
    "MumbaiAtlas",
    "Railway",
    "DatasetRegistry",
    "DatasetSpec",
    "RailwaySpec",
    "MumbaiAtlasError",
    "UnknownRailwayError",
    "UnknownDatasetError",
    "DatasetNotFoundError",
    "TrainNotFoundError",
    "__version__",
]
