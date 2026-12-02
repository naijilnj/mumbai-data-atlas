"""Extensible dataset and railway registry for Mumbai Atlas.

Designed so future Mumbai Atlas datasets (Metro, BEST buses, BMC wards,
roads, multimodal interchanges) can be registered cleanly without breaking
the public `MumbaiAtlas` API.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class DatasetSpec:
    """Declarative specification for a registered Mumbai Atlas dataset."""

    key: str
    dataset_id: str
    title: str
    domain: str
    relative_dir: str
    primary_files: dict[str, str] = field(default_factory=dict)
    metadata_file: str | None = None
    validation_file: str | None = None


@dataclass(frozen=True)
class RailwaySpec:
    """Declarative specification for a suburban railway timetable module."""

    name: str
    operator: str
    dataset_key: str
    dataset_id: str
    aliases: tuple[str, ...] = ()


DEFAULT_DATASETS: dict[str, DatasetSpec] = {
    "stations": DatasetSpec(
        key="stations",
        dataset_id="Urbionic Dataset #001",
        title="Mumbai Suburban Railway Stations - Master Geo-Reference",
        domain="rail_infrastructure",
        relative_dir="mumbai_suburban/data/processed",
        primary_files={
            "stations": "mumbai_suburban_stations.csv",
            "station_lines": "mumbai_suburban_station_lines.csv",
        },
    ),
    "wr_timetable": DatasetSpec(
        key="wr_timetable",
        dataset_id="Urbionic Dataset #002A",
        title="Mumbai Western Railway Suburban Train Timetable - 2026 (SWTT-78)",
        domain="rail_timetable",
        relative_dir="mumbai_suburban_timetable_wr/data/processed",
        primary_files={
            "trains": "trains.csv",
            "stop_times": "stop_times.csv",
            "stations": "stations.csv",
            "service_notes": "service_notes.csv",
            "data_dictionary": "data_dictionary.csv",
        },
        metadata_file="mumbai_suburban_timetable_wr/data/processed/dataset_metadata.json",
        validation_file="mumbai_suburban_timetable_wr/data/validation/validation_report.json",
    ),
    "cr_timetable": DatasetSpec(
        key="cr_timetable",
        dataset_id="Urbionic Dataset #002B",
        title="Mumbai Central Railway Suburban Train Timetable - 2026",
        domain="rail_timetable",
        relative_dir="mumbai_suburban_timetable_cr/data/processed",
        primary_files={
            "trains": "trains.csv",
            "stop_times": "stop_times.csv",
            "stations": "stations.csv",
            "service_notes": "service_notes.csv",
            "data_dictionary": "data_dictionary.csv",
        },
        metadata_file="mumbai_suburban_timetable_cr/data/processed/dataset_metadata.json",
        validation_file="mumbai_suburban_timetable_cr/data/validation/validation_report.json",
    ),
    "interchanges": DatasetSpec(
        key="interchanges",
        dataset_id="Urbionic Dataset #003",
        title="Mumbai Transit Interchange Network (2026)",
        domain="multimodal_interchange",
        relative_dir="mumbai_transit_interchanges/data/processed",
        primary_files={
            "networks": "networks.csv",
            "interchanges": "interchanges.csv",
            "connections": "interchange_connections.csv",
            "excluded_candidates": "excluded_proximity_candidates.csv",
            "data_dictionary": "data_dictionary.csv",
        },
        metadata_file="mumbai_transit_interchanges/data/processed/source_manifest.json",
        validation_file="mumbai_transit_interchanges/data/processed/validation_report.json",
    ),
}

DEFAULT_RAILWAYS: dict[str, RailwaySpec] = {
    "western": RailwaySpec(
        name="western",
        operator="Western Railway",
        dataset_key="wr_timetable",
        dataset_id="Urbionic Dataset #002A",
        aliases=("wr", "western_railway", "western-railway"),
    ),
    "central": RailwaySpec(
        name="central",
        operator="Central Railway",
        dataset_key="cr_timetable",
        dataset_id="Urbionic Dataset #002B",
        aliases=("cr", "central_railway", "central-railway"),
    ),
}


class DatasetRegistry:
    """Registry holding dataset and railway specifications for an Atlas instance."""

    def __init__(
        self,
        datasets: dict[str, DatasetSpec] | None = None,
        railways: dict[str, RailwaySpec] | None = None,
    ) -> None:
        self._datasets: dict[str, DatasetSpec] = dict(datasets or DEFAULT_DATASETS)
        self._railways: dict[str, RailwaySpec] = dict(railways or DEFAULT_RAILWAYS)
        self._railway_aliases: dict[str, str] = {}
        for spec in self._railways.values():
            self._railway_aliases[spec.name.lower()] = spec.name
            for alias in spec.aliases:
                self._railway_aliases[alias.lower()] = spec.name

    @property
    def datasets(self) -> dict[str, DatasetSpec]:
        return dict(self._datasets)

    @property
    def railways(self) -> dict[str, RailwaySpec]:
        return dict(self._railways)

    def register_dataset(self, spec: DatasetSpec) -> None:
        """Register an additional dataset specification (for future Atlas modules)."""
        self._datasets[spec.key] = spec

    def register_railway(self, spec: RailwaySpec) -> None:
        """Register an additional railway operator specification."""
        self._railways[spec.name] = spec
        self._railway_aliases[spec.name.lower()] = spec.name
        for alias in spec.aliases:
            self._railway_aliases[alias.lower()] = spec.name

    def resolve_railway_name(self, name: str) -> str | None:
        if not isinstance(name, str):
            return None
        return self._railway_aliases.get(name.strip().lower())
