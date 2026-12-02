"""Primary public entry point (`MumbaiAtlas`) for the Mumbai Atlas Python library."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence
import pandas as pd

from .analytics import (
    compute_headways,
    compute_hourly_frequency,
    find_direct_trains,
    get_departures,
)
from .exceptions import UnknownRailwayError
from .gtfs import export_gtfs_feed
from .loaders import DataLoader, DataSourceMode, resolve_data_location
from .railway import Railway
from .registry import DatasetRegistry
from .routing import plan_route

LIBRARY_VERSION = "0.3.0"


class MumbaiAtlas:
    """Unified Python entry point to validated Mumbai Data Atlas datasets.

    Mumbai Atlas is an open urban-data project under **Urbionic**.

    By default (`source="auto"`), `MumbaiAtlas()` checks an explicit `data_root`,
    then `MUMBAI_ATLAS_DATA_DIR`, then a local repository checkout, and otherwise
    automatically verifies and extracts the packaged versioned data bundle into
    a local cache directory so `pip install mumbai-atlas` works out of the box
    with zero network access required.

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
        cache_dir: str | Path | None = None,
        source: DataSourceMode = "auto",
        registry: DatasetRegistry | None = None,
    ) -> None:
        resolved_root, resolved_source, bundle_manifest = resolve_data_location(
            data_root=data_root,
            cache_dir=cache_dir,
            source=source,
            library_version=LIBRARY_VERSION,
        )
        self._data_root = resolved_root
        self._data_source = resolved_source
        self._bundle_manifest = bundle_manifest
        self._registry = registry or DatasetRegistry()
        self._loader = DataLoader(self._data_root)
        self._railway_cache: dict[str, Railway] = {}

    @property
    def data_root(self) -> Path:
        """Resolved local filesystem root containing Mumbai Atlas datasets."""
        return self._data_root

    @property
    def data_source(self) -> str:
        """Active data source ('explicit_path', 'env_data_dir', 'local_repo', or 'packaged_bundle')."""
        return self._data_source

    @property
    def registry(self) -> DatasetRegistry:
        """Active dataset/railway registry (extensible for future Atlas modules)."""
        return self._registry

    def bundle_info(self) -> dict[str, Any] | None:
        """Return a defensive copy of the active bundle manifest when using a packaged bundle."""
        if self._bundle_manifest is None:
            return None
        return json.loads(json.dumps(self._bundle_manifest))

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

    def networks(
        self,
        *,
        mode: str | None = None,
        status: str | None = None,
    ) -> pd.DataFrame:
        """Return the Mumbai transit networks registry from Dataset #003."""
        spec = self._registry.datasets["interchanges"]
        rel_path = f"{spec.relative_dir}/{spec.primary_files['networks']}"
        df = self._loader.load_csv(rel_path)
        if mode is not None:
            df = df[df["mode"].str.lower() == mode.strip().lower()]
        if status is not None:
            df = df[df["network_status"].str.lower() == status.strip().lower()]
        return df.reset_index(drop=True)

    def interchanges(
        self,
        *,
        interchange_class: str | None = None,
        status: str | None = None,
        municipality: str | None = None,
        operational_only: bool = False,
    ) -> pd.DataFrame:
        """Return physical transit interchange hubs from Dataset #003.

        Parameters
        ----------
        interchange_class : str, optional
            Filter by `'mode'`, `'network'`, or `'both'`.
        status : str, optional
            Filter by `hub_status` (`'operational'`, `'partial_operational'`, `'under_construction'`).
        municipality : str, optional
            Case-insensitive municipality filter (e.g. `'Mumbai'`, `'Thane'`, `'Navi Mumbai'`).
        operational_only : bool, default False
            If True, keep only hubs with active cross-network/mode transfers (`operational` or `partial_operational`).
        """
        spec = self._registry.datasets["interchanges"]
        rel_path = f"{spec.relative_dir}/{spec.primary_files['interchanges']}"
        df = self._loader.load_csv(rel_path)
        if interchange_class is not None:
            df = df[df["interchange_class"].str.lower() == interchange_class.strip().lower()]
        if status is not None:
            df = df[df["hub_status"].str.lower() == status.strip().lower()]
        if municipality is not None:
            df = df[df["municipality"].str.lower() == municipality.strip().lower()]
        if operational_only:
            df = df[df["hub_status"].isin(["operational", "partial_operational"])]
        return df.reset_index(drop=True)

    def interchange_connections(
        self,
        *,
        interchange: str | None = None,
        network_id: str | None = None,
        mode: str | None = None,
        status: str | None = None,
        station: str | None = None,
    ) -> pd.DataFrame:
        """Return hub-to-network participation records from Dataset #003.

        Parameters
        ----------
        interchange : str, optional
            Matches `interchange_id` (e.g. `'MTI007'`) or case-insensitive `canonical_name` (e.g. `'Dadar'`).
        network_id : str, optional
            Filter by network ID (e.g. `'NET_MM_L3'`, `'NET_WR_SUB'`).
        mode : str, optional
            Filter by transport mode (`'suburban_rail'`, `'metro'`, `'monorail'`).
        status : str, optional
            Filter by connection status (`'operational'`, `'temporarily_suspended'`, `'under_construction'`).
        station : str, optional
            Matches Dataset #001 `external_station_id` (e.g. `'MSR009'`) or `external_station_code` (e.g. `'DDR'`).
        """
        spec = self._registry.datasets["interchanges"]
        rel_path = f"{spec.relative_dir}/{spec.primary_files['connections']}"
        df = self._loader.load_csv(rel_path)
        if interchange is not None:
            needle = interchange.strip().lower()
            hubs = self.interchanges()
            matched_ids = set(
                hubs.loc[
                    (hubs["interchange_id"].str.lower() == needle)
                    | (hubs["canonical_name"].str.lower() == needle),
                    "interchange_id",
                ]
            )
            df = df[df["interchange_id"].isin(matched_ids)]
        if network_id is not None:
            df = df[df["network_id"].str.lower() == network_id.strip().lower()]
        if mode is not None:
            df = df[df["mode"].str.lower() == mode.strip().lower()]
        if status is not None:
            df = df[df["status"].str.lower() == status.strip().lower()]
        if station is not None:
            s_needle = station.strip().lower()
            sid_col = df["external_station_id"].fillna("").astype(str).str.lower()
            code_col = df["external_station_code"].fillna("").astype(str).str.lower()
            df = df[(sid_col == s_needle) | (code_col == s_needle)]
        return df.reset_index(drop=True)

    def excluded_interchange_candidates(self) -> pd.DataFrame:
        """Return the audit table of excluded proximity/branch candidates from Dataset #003."""
        spec = self._registry.datasets["interchanges"]
        rel_path = f"{spec.relative_dir}/{spec.primary_files['excluded_candidates']}"
        return self._loader.load_csv(rel_path).reset_index(drop=True)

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

    def departures(
        self,
        station: str,
        *,
        railway: str | None = None,
        direction: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
    ) -> pd.DataFrame:
        """Return chronological scheduled departures at `station` across WR and/or CR."""
        return get_departures(
            self,
            station,
            railway=railway,
            direction=direction,
            start_time=start_time,
            end_time=end_time,
        )

    def headways(
        self,
        station: str,
        *,
        railway: str | None = None,
        direction: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
    ) -> pd.DataFrame:
        """Compute scheduled headway statistics (mean, median, min, max minutes) at `station`."""
        return compute_headways(
            self,
            station,
            railway=railway,
            direction=direction,
            start_time=start_time,
            end_time=end_time,
        )

    def hourly_frequency(
        self,
        station: str,
        *,
        railway: str | None = None,
        direction: str | None = None,
    ) -> pd.DataFrame:
        """Return scheduled departure counts per hour (0..23) at `station`."""
        return compute_hourly_frequency(
            self,
            station,
            railway=railway,
            direction=direction,
        )

    def direct_trains(
        self,
        origin: str,
        destination: str,
        *,
        railway: str | None = None,
        after: str | None = None,
        before: str | None = None,
    ) -> pd.DataFrame:
        """Find all direct (0-transfer) trains calling at `origin` before `destination`."""
        return find_direct_trains(
            self,
            origin,
            destination,
            railway=railway,
            after=after,
            before=before,
        )

    def route(
        self,
        origin: str,
        destination: str,
        *,
        departure_time: str = "08:00",
        max_transfers: int = 1,
        min_transfer_minutes: int = 5,
        max_transfer_minutes: int = 45,
        max_results: int = 5,
    ) -> list[dict[str, Any]]:
        """Plan earliest-arrival 0-transfer or 1-transfer itineraries across WR and CR.

        Supports transfers at shared physical hubs (Bandra, Andheri, Goregaon, Vadala Road,
        Kurla, Thane, Nerul, Kalyan, etc.) and the Dadar Western <-> Dadar Central
        pedestrian interchange bridge (`DDR` <-> `DR`).
        """
        return plan_route(
            self,
            origin,
            destination,
            departure_time=departure_time,
            max_transfers=max_transfers,
            min_transfer_minutes=min_transfer_minutes,
            max_transfer_minutes=max_transfer_minutes,
            max_results=max_results,
        )

    def export_gtfs(
        self,
        output_path: str | Path,
        *,
        railways: Sequence[str] | None = None,
        as_zip: bool = False,
        feed_start_date: str = "20260501",
        feed_end_date: str = "20270430",
    ) -> Path:
        """Export Western Railway, Central Railway, or unified MMR suburban timetables to GTFS Static."""
        return export_gtfs_feed(
            self,
            output_path,
            railways=railways,
            as_zip=as_zip,
            feed_start_date=feed_start_date,
            feed_end_date=feed_end_date,
        )

    def __repr__(self) -> str:
        return (
            f"MumbaiAtlas(data_source={self._data_source!r}, "
            f"data_root={str(self._data_root)!r}, railways={self.railways()!r})"
        )
