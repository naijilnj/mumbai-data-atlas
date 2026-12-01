"""Data path discovery and strict-dtype CSV/JSON loaders for Mumbai Atlas.

Kept strictly separate from the public `MumbaiAtlas` / `Railway` interfaces so
storage backends (local repo, packaged data, or remote cache) can evolve
independently of user-facing query methods.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
import pandas as pd

from .exceptions import DatasetNotFoundError

# Columns that must remain exact strings (never coerced to int/float)
STRING_COLUMNS: dict[str, str] = {
    "train_id": "string",
    "train_number": "string",
    "train_code": "string",
    "station_id": "string",
    "station_code": "string",
    "origin_station_id": "string",
    "origin_station_code": "string",
    "destination_station_id": "string",
    "destination_station_code": "string",
    "arrival_time": "string",
    "departure_time": "string",
    "service_days": "string",
    "notes": "string",
    "source": "string",
    "source_document": "string",
    "timetable_effective_from": "string",
    "data_extracted_on": "string",
}


def resolve_data_root(data_root: str | Path | None = None) -> Path:
    """Resolve the Mumbai Atlas repository/data root directory.

    Search order:
    1. Explicit `data_root` argument.
    2. `MUMBAI_ATLAS_DATA_DIR` environment variable.
    3. Current working directory (or its parent chain containing `mumbai_suburban/`).
    4. Package installation parent chain (`src/mumbai_atlas/loaders.py` -> repo root).
    """
    candidates: list[Path] = []
    if data_root is not None:
        explicit = Path(data_root).expanduser().resolve()
        if not explicit.exists():
            raise DatasetNotFoundError(f"Configured data_root does not exist: {explicit}")
        return explicit

    env_root = os.environ.get("MUMBAI_ATLAS_DATA_DIR")
    if env_root:
        candidates.append(Path(env_root).expanduser().resolve())

    cwd = Path.cwd().resolve()
    candidates.extend([cwd, *cwd.parents[:4]])

    pkg_file = Path(__file__).resolve()
    candidates.extend(pkg_file.parents[:5])

    for cand in candidates:
        if (cand / "mumbai_suburban" / "data" / "processed" / "mumbai_suburban_stations.csv").is_file():
            return cand

    raise DatasetNotFoundError(
        "Could not locate the Mumbai Atlas dataset directory containing "
        "'mumbai_suburban/data/processed/mumbai_suburban_stations.csv'. "
        "Pass data_root=... to MumbaiAtlas() or set MUMBAI_ATLAS_DATA_DIR."
    )


class DataLoader:
    """Cached local CSV and JSON loader returning defensive DataFrame copies."""

    def __init__(self, data_root: Path) -> None:
        self.data_root = data_root
        self._df_cache: dict[Path, pd.DataFrame] = {}
        self._json_cache: dict[Path, dict[str, Any]] = {}

    def load_csv(self, relative_path: str) -> pd.DataFrame:
        path = (self.data_root / relative_path).resolve()
        if path not in self._df_cache:
            if not path.is_file():
                raise DatasetNotFoundError(f"Dataset CSV file not found: {path}")
            df = pd.read_csv(
                path,
                dtype=STRING_COLUMNS,
                keep_default_na=True,
                na_values=[""],
            )
            self._df_cache[path] = df
        return self._df_cache[path].copy()

    def load_json(self, relative_path: str) -> dict[str, Any]:
        path = (self.data_root / relative_path).resolve()
        if path not in self._json_cache:
            if not path.is_file():
                raise DatasetNotFoundError(f"Dataset JSON file not found: {path}")
            self._json_cache[path] = json.loads(path.read_text(encoding="utf-8"))
        return json.loads(json.dumps(self._json_cache[path]))

    def clear_cache(self) -> None:
        self._df_cache.clear()
        self._json_cache.clear()
