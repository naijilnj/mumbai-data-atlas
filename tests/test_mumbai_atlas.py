"""Comprehensive pytest suite for the `mumbai_atlas` Python library (v0.1.0)."""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import pytest

import mumbai_atlas
from mumbai_atlas import (
    DatasetNotFoundError,
    DatasetRegistry,
    DatasetSpec,
    MumbaiAtlas,
    Railway,
    TrainNotFoundError,
    UnknownRailwayError,
)


def test_package_exports_and_version() -> None:
    assert mumbai_atlas.__version__ == "0.1.0"
    atlas = MumbaiAtlas()
    assert atlas.railways() == ("western", "central")
    ds_df = atlas.datasets()
    assert set(ds_df["key"]) == {"stations", "wr_timetable", "cr_timetable"}
    assert bool(ds_df["available"].all()) is True


def test_stations_dataset_001() -> None:
    atlas = MumbaiAtlas()
    stations = atlas.stations()
    assert isinstance(stations, pd.DataFrame)
    assert len(stations) == 133
    assert set(["station_id", "station_code", "station_name", "line", "latitude", "longitude"]).issubset(
        stations.columns
    )

    wr_stations = atlas.stations(line="western")
    assert len(wr_stations) == 37

    lines_df = atlas.station_lines()
    assert len(lines_df) == 213


def test_trains_by_railway_and_combined() -> None:
    atlas = MumbaiAtlas()

    wr_trains = atlas.trains(railway="western")
    assert len(wr_trains) == 1302
    assert str(wr_trains["train_number"].dtype) == "string"

    cr_trains = atlas.trains(railway="central")
    assert len(cr_trains) == 1818
    assert str(cr_trains["train_number"].dtype) == "string"

    # Aliases work seamlessly
    assert len(atlas.trains(railway="wr")) == 1302
    assert len(atlas.trains(railway="CR")) == 1818

    # Combined query across all railways
    combined = atlas.trains()
    assert len(combined) == 1302 + 1818
    assert set(combined["railway"].unique()) == {"western", "central"}

    # Filtered queries
    wr_ac = atlas.trains(railway="western", service_type="AC EMU")
    assert len(wr_ac) == 145
    cr_hb = atlas.trains(railway="central", corridor="Harbour")
    assert len(cr_hb) == 614


def test_railway_interface_western_and_central() -> None:
    atlas = MumbaiAtlas()

    western = atlas.railway("western")
    assert isinstance(western, Railway)
    assert western.name == "western"
    assert western.operator == "Western Railway"
    assert len(western.trains()) == 1302
    assert len(western.stations()) == 37
    assert len(western.stop_times()) == 20751
    assert len(western.service_notes()) == 1648
    assert western.validation_report()["validation_status"] == "PASS_WITH_DOCUMENTED_SOURCE_ANOMALIES"
    assert western.metadata()["dataset_version"] == "1.0.1"

    # Schedule lookup by train_number (93001 at Virar = 04:50)
    s_93001 = western.schedule("93001")
    assert len(s_93001) == 9
    assert s_93001.iloc[0]["station_code"] == "VR"
    assert s_93001.iloc[0]["departure_time"] == "04:50"
    assert pd.isna(s_93001.iloc[0]["arrival_time"])

    # Duplicate printed train_number (92218) returns both services, and train_id disambiguates
    s_92218 = western.schedule("92218")
    assert s_92218["train_id"].nunique() == 2
    s_single = western.schedule("WR_2026_UP_0290")
    assert s_single["train_id"].nunique() == 1

    central = atlas.railway("central")
    assert isinstance(central, Railway)
    assert central.name == "central"
    assert central.operator == "Central Railway"
    assert len(central.trains()) == 1818
    assert len(central.stations()) == 97
    assert len(central.stations(interchange_only=True)) == 29
    assert len(central.stop_times()) == 32094
    assert central.validation_report()["validation_status"] == "PASS_WITH_DOCUMENTED_SOURCE_ANOMALIES"

    # Central Railway stitched through-train schedule check (98901 at Vadala Road)
    s_98901 = central.schedule("98901")
    vdlr = s_98901[s_98901["station_code"] == "VDLR"]
    assert len(vdlr) == 1
    assert vdlr.iloc[0]["arrival_time"] == "06:58"
    assert vdlr.iloc[0]["departure_time"] == "07:02"
    assert int(vdlr.iloc[0]["halt_minutes"]) == 4


def test_invalid_inputs_raise_clean_errors() -> None:
    atlas = MumbaiAtlas()

    with pytest.raises(UnknownRailwayError, match="Supported railways"):
        atlas.railway("northern")

    with pytest.raises(UnknownRailwayError):
        atlas.trains(railway="metro")

    with pytest.raises(TrainNotFoundError):
        atlas.railway("western").schedule("00000")

    with pytest.raises(DatasetNotFoundError):
        MumbaiAtlas(data_root=Path("/nonexistent/mumbai_atlas_path_xyz"))


def test_defensive_copy_and_registry_extensibility() -> None:
    atlas = MumbaiAtlas()
    df1 = atlas.stations()
    df1.loc[0, "station_name"] = "MUTATED"
    df2 = atlas.stations()
    assert df2.loc[0, "station_name"] != "MUTATED"

    # Future dataset extensibility (e.g., Metro) without breaking public API
    reg = DatasetRegistry()
    reg.register_dataset(
        DatasetSpec(
            key="metro_stations",
            dataset_id="Urbionic Dataset #003",
            title="Mumbai Metro Stations (Planned)",
            domain="metro_infrastructure",
            relative_dir="mumbai_metro/data/processed",
        )
    )
    custom_atlas = MumbaiAtlas(registry=reg)
    assert "metro_stations" in set(custom_atlas.datasets()["key"])
