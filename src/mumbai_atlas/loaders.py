"""Data path discovery and strict-dtype CSV/JSON loaders for Mumbai Atlas.

Kept strictly separate from the public `MumbaiAtlas` / `Railway` interfaces so
storage backends (local repo, `MUMBAI_ATLAS_DATA_DIR`, or packaged versioned
bundles extracted into a local cache) can evolve independently of user-facing
query methods.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Literal
import pandas as pd

from .bundles import materialize_bundle
from .exceptions import DatasetNotFoundError

DataSourceMode = Literal["auto", "local", "bundle"]
SENTINEL_RELATIVE_PATH = "mumbai_suburban/data/processed/mumbai_suburban_stations.csv"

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


def _find_local_repo_root() -> Path | None:
    """Search CWD and package parent chain for a local Mumbai Atlas repository checkout."""
    cwd = Path.cwd().resolve()
    pkg_file = Path(__file__).resolve()
    candidates = [cwd, *cwd.parents[:4], *pkg_file.parents[:5]]
    for cand in candidates:
        if (cand / SENTINEL_RELATIVE_PATH).is_file():
            return cand
    return None


def resolve_data_location(
    data_root: str | Path | None = None,
    *,
    cache_dir: str | Path | None = None,
    source: DataSourceMode = "auto",
    library_version: str = "0.2.0",
) -> tuple[Path, str, dict[str, Any] | None]:
    """Resolve the active Mumbai Atlas data directory, source label, and bundle manifest.

    Resolution priority when `source="auto"`:
    1. Explicit `data_root` argument -> `"explicit_path"`
    2. `MUMBAI_ATLAS_DATA_DIR` environment variable -> `"env_data_dir"`
    3. Local repository checkout (CWD / package parent chain) -> `"local_repo"`
    4. Packaged versioned data bundle (verified & cached locally) -> `"packaged_bundle"`
    """
    if source not in ("auto", "local", "bundle"):
        raise ValueError(
            f"Invalid source mode {source!r}. Expected one of 'auto', 'local', or 'bundle'."
        )

    if source == "bundle":
        bundle_root, manifest = materialize_bundle(
            library_version=library_version,
            cache_dir=cache_dir,
        )
        return bundle_root, "packaged_bundle", manifest

    if data_root is not None:
        explicit = Path(data_root).expanduser().resolve()
        if not explicit.exists():
            raise DatasetNotFoundError(f"Configured data_root does not exist: {explicit}")
        return explicit, "explicit_path", None

    env_root = os.environ.get("MUMBAI_ATLAS_DATA_DIR")
    if env_root:
        env_path = Path(env_root).expanduser().resolve()
        if not (env_path / SENTINEL_RELATIVE_PATH).is_file():
            raise DatasetNotFoundError(
                f"MUMBAI_ATLAS_DATA_DIR is set to {env_path}, but required dataset file "
                f"'{SENTINEL_RELATIVE_PATH}' was not found there."
            )
        return env_path, "env_data_dir", None

    local_repo = _find_local_repo_root()
    if local_repo is not None:
        return local_repo, "local_repo", None

    if source == "local":
        raise DatasetNotFoundError(
            "Could not locate local Mumbai Atlas datasets containing "
            f"'{SENTINEL_RELATIVE_PATH}'. Pass data_root=..., set MUMBAI_ATLAS_DATA_DIR, "
            "or use source='auto'/'bundle' to load the packaged dataset bundle."
        )

    bundle_root, manifest = materialize_bundle(
        library_version=library_version,
        cache_dir=cache_dir,
    )
    return bundle_root, "packaged_bundle", manifest


def resolve_data_root(data_root: str | Path | None = None) -> Path:
    """Backward-compatible helper returning only the resolved data root Path."""
    root, _, _ = resolve_data_location(data_root=data_root, source="auto")
    return root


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
