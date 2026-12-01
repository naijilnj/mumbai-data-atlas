"""Railway-scoped interface (`atlas.railway("western")` / `atlas.railway("central")`)."""

from __future__ import annotations

from typing import Any
import pandas as pd

from .exceptions import TrainNotFoundError
from .loaders import DataLoader
from .registry import DatasetSpec, RailwaySpec


class Railway:
    """High-level interface for a single Mumbai suburban railway operator."""

    def __init__(
        self,
        spec: RailwaySpec,
        dataset_spec: DatasetSpec,
        loader: DataLoader,
    ) -> None:
        self._spec = spec
        self._dataset_spec = dataset_spec
        self._loader = loader

    @property
    def name(self) -> str:
        """Canonical railway key (e.g. `'western'`, `'central'`)."""
        return self._spec.name

    @property
    def operator(self) -> str:
        """Official railway operator name (e.g. `'Western Railway'`)."""
        return self._spec.operator

    @property
    def dataset_id(self) -> str:
        """Underlying Urbionic Mumbai Atlas dataset identifier."""
        return self._spec.dataset_id

    def _table_path(self, table_key: str) -> str:
        filename = self._dataset_spec.primary_files[table_key]
        return f"{self._dataset_spec.relative_dir}/{filename}"

    def trains(
        self,
        *,
        direction: str | None = None,
        corridor: str | None = None,
        service_type: str | None = None,
        origin: str | None = None,
        destination: str | None = None,
    ) -> pd.DataFrame:
        """Return scheduled train services for this railway, with optional filters.

        Parameters
        ----------
        direction : str, optional
            Case-insensitive travel direction filter (e.g. `'Down'`, `'Up'`, `'Through'`).
        corridor : str, optional
            Case-insensitive corridor/line filter (e.g. `'Central Main'`, `'Harbour'`,
            `'Trans-Harbour'`, `'Port Line'`, `'Western'`).
        service_type : str, optional
            Case-insensitive explicit service category filter (e.g. `'AC EMU'`, `'Suburban EMU'`).
        origin : str, optional
            Origin station CRIS code (e.g. `'CCG'`, `'CSMT'`) or station name (case-insensitive).
        destination : str, optional
            Destination station CRIS code or station name (case-insensitive).
        """
        df = self._loader.load_csv(self._table_path("trains"))
        if direction is not None:
            df = df[df["direction"].str.lower() == direction.strip().lower()]
        if corridor is not None:
            corr_col = "corridor" if "corridor" in df.columns else "line"
            df = df[df[corr_col].str.lower() == corridor.strip().lower()]
        if service_type is not None:
            df = df[df["service_type"].str.lower() == service_type.strip().lower()]
        if origin is not None:
            key = origin.strip().lower()
            mask = (df["origin_station_code"].str.lower() == key) | (
                df["origin_station"].str.lower() == key
            )
            df = df[mask]
        if destination is not None:
            key = destination.strip().lower()
            mask = (df["destination_station_code"].str.lower() == key) | (
                df["destination_station"].str.lower() == key
            )
            df = df[mask]
        return df.reset_index(drop=True)

    def stations(self, *, interchange_only: bool = False) -> pd.DataFrame:
        """Return the station master table for this railway."""
        df = self._loader.load_csv(self._table_path("stations"))
        if interchange_only and "is_interchange" in df.columns:
            df = df[df["is_interchange"].astype(str).str.lower() == "true"]
        return df.reset_index(drop=True)

    def stop_times(
        self,
        *,
        train_id: str | None = None,
        train_number: str | None = None,
        station: str | None = None,
    ) -> pd.DataFrame:
        """Return normalized stop-level timetable records for this railway."""
        df = self._loader.load_csv(self._table_path("stop_times"))
        if train_id is not None:
            df = df[df["train_id"] == train_id.strip()]
        if train_number is not None:
            df = df[df["train_number"] == str(train_number).strip()]
        if station is not None:
            key = station.strip().lower()
            mask = (
                (df["station_code"].str.lower() == key)
                | (df["station_name"].str.lower() == key)
                | (df["station_id"].str.lower() == key)
            )
            df = df[mask]
        return df.reset_index(drop=True)

    def service_notes(
        self,
        *,
        train_id: str | None = None,
        train_number: str | None = None,
        note_type: str | None = None,
    ) -> pd.DataFrame:
        """Return verbatim operational annotations and documented source anomalies."""
        df = self._loader.load_csv(self._table_path("service_notes"))
        if train_id is not None:
            df = df[df["train_id"] == train_id.strip()]
        if train_number is not None:
            df = df[df["train_number"] == str(train_number).strip()]
        if note_type is not None:
            df = df[df["note_type"].str.lower() == note_type.strip().lower()]
        return df.reset_index(drop=True)

    def schedule(self, train_ref: str) -> pd.DataFrame:
        """Return the ordered stop-by-stop schedule for a train_id or printed train_number.

        Accepts either a unique dataset `train_id` (e.g. `'WR_2026_DN_0001'`) or a
        printed `train_number` (e.g. `'93001'`). When a printed `train_number` maps to
        multiple official services (e.g. Western Railway duplicate header `'92218'`),
        all matching services are returned ordered by `train_id, stop_sequence`.
        """
        ref = str(train_ref).strip()
        if not ref:
            raise TrainNotFoundError("train_ref must be a non-empty train_id or train_number.")

        stops = self._loader.load_csv(self._table_path("stop_times"))
        by_id = stops[stops["train_id"] == ref]
        if not by_id.empty:
            result = by_id
        else:
            result = stops[stops["train_number"] == ref]

        if result.empty:
            raise TrainNotFoundError(
                f"Train '{ref}' was not found in {self.operator} ({self.dataset_id})."
            )

        return result.sort_values(["train_id", "stop_sequence"]).reset_index(drop=True)

    def data_dictionary(self) -> pd.DataFrame:
        """Return the machine-readable schema dictionary for this railway's dataset."""
        return self._loader.load_csv(self._table_path("data_dictionary"))

    def metadata(self) -> dict[str, Any]:
        """Return dataset-level provenance metadata JSON."""
        if not self._dataset_spec.metadata_file:
            return {}
        return self._loader.load_json(self._dataset_spec.metadata_file)

    def validation_report(self) -> dict[str, Any]:
        """Return the automated validation report JSON for this railway's dataset."""
        if not self._dataset_spec.validation_file:
            return {}
        return self._loader.load_json(self._dataset_spec.validation_file)

    def __repr__(self) -> str:
        return f"Railway(name={self.name!r}, operator={self.operator!r}, dataset_id={self.dataset_id!r})"
