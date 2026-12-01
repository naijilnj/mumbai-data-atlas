"""Primary public entry point (`MumbaiAtlas`) for the Mumbai Atlas Python library."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import pandas as pd

from .exceptions import UnknownRailwayError
from .loaders import DataLoader, resolve_data_root
from .railway import Railway
from .registry import DatasetRegistry


class MumbaiAtlas:
    """Unified Python entry point to validated Mumbai Data Atlas datasets.

    Mumbai Atlas is an open urban-data project under **Urbionic**.

    Examples
    --------
    >>> from mumbai_atlas import MumbaiAtlas
    >>> atlas = MumbaiAtlas()
    >>> stations = atlas.stations()
    >>> wr_trains = atlas.trains(railway="western")
    >>> cr_trains = atlas.trains(railway="central")
    >>> western = atlas.railway("western")
    >>> western.schedule("93001")
    """

    def __init__(
        self,
        data_root: str | Path | None = None,
        *,
        registry: DatasetRegistry | None = None,
    ) -> None:
        self._data_root = resolve_data_root(data_root)
        self._registry = registry or DatasetRegistry()
        self._loader = DataLoader(self._data_root)
        self._railway_cache: dict[str, Railway] = {}

    @property
    def data_root(self) -> Path:
        """Resolved local filesystem root containing Mumbai Atlas datasets."""
        return self._data_root

    @property
    def registry(self) -> DatasetRegistry:
        """Active dataset/railway registry (extensible for future Atlas modules)."""
        return self._registry

    def railways(self) -> tuple[str, ...]:
        """Return the canonical keys of all supported railway timetable modules."""
        return tuple(self._registry.railways.keys())

    def datasets(self) -> pd.DataFrame:
        """Return a summary DataFrame of all registered Mumbai Atlas datasets."""
        rows = []
        for spec in self._registry.datasets.values():
            dir_path = self._data_root / spec.relative_dir
            rows.append(
                {
                    "key": spec.key,
                    "dataset_id": spec.dataset_id,
                    "title": spec.title,
                    "domain": spec.domain,
                    "available": dir_path.is_dir(),
                    "relative_dir": spec.relative_dir,
                }
            )
        return pd.DataFrame(rows)

    def stations(self, *, line: str | None = None) -> pd.DataFrame:
        """Return the master Mumbai Suburban Railway Stations dataset (Dataset #001).

        Parameters
        ----------
        line : str, optional
            Case-insensitive corridor filter (e.g. `'Western'`, `'Central'`,
            `'Harbour'`, `'Trans-Harbour'`, `'Nerul-Uran'`, `'Vasai-Diva-Panvel'`).
        """
        spec = self._registry.datasets["stations"]
        rel_path = f"{spec.relative_dir}/{spec.primary_files['stations']}"
        df = self._loader.load_csv(rel_path)
        if line is not None:
            df = df[df["line"].str.lower() == line.strip().lower()]
        return df.reset_index(drop=True)

    def station_lines(self, *, line: str | None = None) -> pd.DataFrame:
        """Return the corridor/branch-level station mapping table from Dataset #001."""
        spec = self._registry.datasets["stations"]
        rel_path = f"{spec.relative_dir}/{spec.primary_files['station_lines']}"
        df = self._loader.load_csv(rel_path)
        if line is not None:
            df = df[df["line"].str.lower() == line.strip().lower()]
        return df.reset_index(drop=True)

    def railway(self, name: str) -> Railway:
        """Return a scoped `Railway` interface for `'western'` or `'central'`.

        Also accepts common aliases such as `'wr'` and `'cr'`.
        """
        canonical = self._registry.resolve_railway_name(name)
        if canonical is None:
            supported = ", ".join(repr(k) for k in self.railways())
            raise UnknownRailwayError(
                f"Unknown railway {name!r}. Supported railways: {supported}."
            )
        if canonical not in self._railway_cache:
            r_spec = self._registry.railways[canonical]
            d_spec = self._registry.datasets[r_spec.dataset_key]
            self._railway_cache[canonical] = Railway(r_spec, d_spec, self._loader)
        return self._railway_cache[canonical]

    def trains(
        self,
        railway: str | None = None,
        *,
        direction: str | None = None,
        corridor: str | None = None,
        service_type: str | None = None,
        origin: str | None = None,
        destination: str | None = None,
    ) -> pd.DataFrame:
        """Return scheduled suburban trains for a specific railway or all railways combined.

        Parameters
        ----------
        railway : str, optional
            `'western'` (`'wr'`) for Dataset #002A, `'central'` (`'cr'`) for Dataset #002B,
            or `None` to return a unified table across all registered railways with a
            leading `'railway'` column.
        """
        if railway is not None:
            return self.railway(railway).trains(
                direction=direction,
                corridor=corridor,
                service_type=service_type,
                origin=origin,
                destination=destination,
            )

        frames = []
        for r_name in self.railways():
            df = self.railway(r_name).trains(
                direction=direction,
                corridor=corridor,
                service_type=service_type,
                origin=origin,
                destination=destination,
            )
            df.insert(0, "railway", r_name)
            frames.append(df)
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    def stop_times(
        self,
        railway: str,
        *,
        train_id: str | None = None,
        train_number: str | None = None,
        station: str | None = None,
    ) -> pd.DataFrame:
        """Return stop-level timetable records for the requested railway."""
        return self.railway(railway).stop_times(
            train_id=train_id,
            train_number=train_number,
            station=station,
        )

    def __repr__(self) -> str:
        return f"MumbaiAtlas(data_root={str(self._data_root)!r}, railways={self.railways()!r})"
