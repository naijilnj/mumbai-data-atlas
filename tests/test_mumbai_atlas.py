"""Comprehensive pytest suite for the `mumbai_atlas` Python library (v0.3.0)."""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import pytest

import mumbai_atlas
from mumbai_atlas import (
    DatasetNotFoundError,
    DatasetRegistry,
    DatasetSpec,
    IncompatibleBundleError,
    MumbaiAtlas,
    Railway,
    TrainNotFoundError,
    UnknownRailwayError,
)
from mumbai_atlas.bundles import (
    VERIFIED_MARKER,
    load_packaged_manifest,
    materialize_bundle,
    resolve_cache_dir,
    validate_bundle_compatibility,
)
import mumbai_atlas.loaders as loaders_mod


def test_package_exports_and_version() -> None:
    assert mumbai_atlas.__version__ == "0.3.0"
    atlas = MumbaiAtlas()
    assert atlas.railways() == ("western", "central")
    ds_df = atlas.datasets()
    assert set(ds_df["key"]) == {"stations", "wr_timetable", "cr_timetable", "interchanges"}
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
        atlas.trains(railway="random")

    with pytest.raises(TrainNotFoundError):
        atlas.railway("western").schedule("99999")

    with pytest.raises(DatasetNotFoundError):
        MumbaiAtlas(data_root=Path("/nonexistent/mumbai_atlas_path_xyz"))

    with pytest.raises(ValueError, match="Invalid source mode"):
        MumbaiAtlas(source="invalid")  # type: ignore[arg-type]


def test_defensive_copy_and_registry_extensibility() -> None:
    atlas = MumbaiAtlas()
    df1 = atlas.stations()
    df1.loc[0, "station_name"] = "MUTATED"
    df2 = atlas.stations()
    assert df2.loc[0, "station_name"] != "MUTATED"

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


def test_packaged_bundle_extraction_caching_and_data_parity(tmp_path: Path) -> None:
    cache_dir = tmp_path / "atlas_cache"
    atlas_bundle = MumbaiAtlas(source="bundle", cache_dir=cache_dir)

    assert atlas_bundle.data_source == "packaged_bundle"
    info = atlas_bundle.bundle_info()
    assert info is not None
    assert info["bundle_version"] == "0.3.0"
    assert info["file_count"] == 23
    assert (atlas_bundle.data_root / VERIFIED_MARKER).is_file()

    # Exact parity against local repo datasets
    atlas_local = MumbaiAtlas(source="local")
    assert atlas_local.data_source == "local_repo"
    assert len(atlas_bundle.stations()) == len(atlas_local.stations()) == 133
    assert len(atlas_bundle.trains(railway="western")) == len(atlas_local.trains(railway="western")) == 1302
    assert len(atlas_bundle.trains(railway="central")) == len(atlas_local.trains(railway="central")) == 1818
    assert len(atlas_bundle.interchanges()) == len(atlas_local.interchanges()) == 48
    assert len(atlas_bundle.interchange_connections()) == len(atlas_local.interchange_connections()) == 113
    assert atlas_bundle.railway("western").schedule("93001").equals(
        atlas_local.railway("western").schedule("93001")
    )

    # Second initialization hits existing verified local cache without re-extracting
    marker_mtime_before = (atlas_bundle.data_root / VERIFIED_MARKER).stat().st_mtime_ns
    atlas_bundle_2 = MumbaiAtlas(source="bundle", cache_dir=cache_dir)
    marker_mtime_after = (atlas_bundle_2.data_root / VERIFIED_MARKER).stat().st_mtime_ns
    assert marker_mtime_before == marker_mtime_after


def test_clean_install_auto_fallback_and_env_overrides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Simulate running outside a cloned repo with no MUMBAI_ATLAS_DATA_DIR set
    monkeypatch.delenv("MUMBAI_ATLAS_DATA_DIR", raising=False)
    monkeypatch.setenv("MUMBAI_ATLAS_CACHE_DIR", str(tmp_path / "env_cache"))
    monkeypatch.setattr(loaders_mod, "_find_local_repo_root", lambda: None)

    assert resolve_cache_dir() == (tmp_path / "env_cache").resolve()

    # source='auto' falls back cleanly to the packaged versioned bundle
    atlas = MumbaiAtlas()
    assert atlas.data_source == "packaged_bundle"
    assert len(atlas.stations()) == 133
    assert len(atlas.trains(railway="western")) == 1302
    assert len(atlas.trains(railway="central")) == 1818

    # source='local' fails cleanly when no local data exists
    with pytest.raises(DatasetNotFoundError):
        MumbaiAtlas(source="local")

    # MUMBAI_ATLAS_DATA_DIR pointing to an empty directory fails cleanly
    empty_dir = tmp_path / "empty_data"
    empty_dir.mkdir()
    monkeypatch.setenv("MUMBAI_ATLAS_DATA_DIR", str(empty_dir))
    with pytest.raises(DatasetNotFoundError, match="MUMBAI_ATLAS_DATA_DIR"):
        MumbaiAtlas()


def test_bundle_compatibility_and_integrity_failures(tmp_path: Path) -> None:
    manifest = load_packaged_manifest()

    # Compatible version passes
    validate_bundle_compatibility(manifest, "0.3.0")
    validate_bundle_compatibility(manifest, "0.3.5")

    # Out-of-range library versions fail cleanly
    with pytest.raises(IncompatibleBundleError, match="requires mumbai-atlas"):
        validate_bundle_compatibility(manifest, "0.2.0")
    with pytest.raises(IncompatibleBundleError, match="requires mumbai-atlas"):
        validate_bundle_compatibility(manifest, "0.4.0")

    # Unsupported schema_version fails cleanly
    bad_schema = dict(manifest, schema_version=99)
    with pytest.raises(IncompatibleBundleError, match="schema_version"):
        validate_bundle_compatibility(bad_schema, "0.3.0")

    # Archive SHA-256 tamper fails cleanly
    with pytest.raises(IncompatibleBundleError, match="SHA-256 mismatch"):
        materialize_bundle(
            library_version="0.3.0",
            cache_dir=tmp_path / "tamper_cache",
            manifest=manifest,
            archive_bytes=b"corrupted-zip-bytes",
        )


def test_departures_headways_and_hourly_frequency() -> None:
    atlas = MumbaiAtlas()

    # Shared WR + CR Harbour station (Bandra) returns departures and headways for both railways
    deps_ba = atlas.departures("Bandra", start_time="08:00", end_time="09:00")
    assert not deps_ba.empty
    assert set(deps_ba["railway"].unique()) == {"western", "central"}

    hw_ba = atlas.headways("Bandra", start_time="08:00", end_time="10:00")
    assert set(hw_ba["railway"].unique()) == {"western", "central"}
    assert (hw_ba["departures_count"] > 0).all()
    assert (hw_ba["mean_headway_min"] > 0).all()

    freq_ccg = atlas.hourly_frequency("CCG", railway="western", direction="Down")
    assert not freq_ccg.empty
    assert int(freq_ccg["departures_count"].sum()) > 300


def test_direct_trains_and_cross_railway_routing() -> None:
    atlas = MumbaiAtlas()

    # Direct trains on Western and Central
    wr_direct = atlas.direct_trains("CCG", "BVI", after="08:00", before="09:00")
    assert len(wr_direct) > 5
    assert (wr_direct["railway"] == "western").all()
    assert (wr_direct["travel_minutes"] > 0).all()

    cr_direct = atlas.direct_trains("CSMT", "TNA", after="08:00", before="09:00")
    assert len(cr_direct) > 5
    assert (cr_direct["railway"] == "central").all()

    # Direct 0-transfer routing
    direct_routes = atlas.route("CCG", "BVI", departure_time="08:00", max_transfers=0, max_results=3)
    assert len(direct_routes) == 3
    assert all(r["transfers"] == 0 and len(r["legs"]) == 1 for r in direct_routes)

    # Cross-railway 1-transfer routing (Churchgate -> CSMT via Dadar WR <-> CR bridge)
    cross_routes = atlas.route("CCG", "CSMT", departure_time="09:00", max_transfers=1, max_results=3)
    assert len(cross_routes) >= 1
    first = cross_routes[0]
    assert first["transfers"] == 1
    assert len(first["legs"]) == 2
    assert first["legs"][0]["railway"] == "western"
    assert first["legs"][1]["railway"] == "central"
    assert first["transfer_from"] == "DDR"
    assert first["transfer_to"] == "DR"
    assert first["transfer_wait_minutes"] >= 8
    assert first["total_minutes"] > 0

    with pytest.raises(ValueError, match="max_transfers"):
        atlas.route("CCG", "CSMT", max_transfers=2)


def test_gtfs_export_unified_directory_and_single_railway_zip(tmp_path: Path) -> None:
    import csv
    import zipfile

    atlas = MumbaiAtlas()

    # Unified WR + CR GTFS directory export
    gtfs_dir = atlas.export_gtfs(tmp_path / "mmr_gtfs")
    expected_files = {
        "agency.txt",
        "stops.txt",
        "routes.txt",
        "calendar.txt",
        "trips.txt",
        "stop_times.txt",
        "feed_info.txt",
    }
    assert expected_files.issubset({p.name for p in gtfs_dir.iterdir()})

    with (gtfs_dir / "agency.txt").open(encoding="utf-8") as f:
        agencies = list(csv.DictReader(f))
    assert {a["agency_id"] for a in agencies} == {"WR", "CR"}

    with (gtfs_dir / "routes.txt").open(encoding="utf-8") as f:
        routes = list(csv.DictReader(f))
    assert {r["route_id"] for r in routes} == {
        "WR_WESTERN",
        "CR_CENTRAL_MAIN",
        "CR_HARBOUR",
        "CR_TRANS_HARBOUR",
        "CR_PORT_LINE",
    }

    with (gtfs_dir / "trips.txt").open(encoding="utf-8") as f:
        trips = list(csv.DictReader(f))
    assert len(trips) == 1302 + 1818

    with (gtfs_dir / "stop_times.txt").open(encoding="utf-8") as f:
        st_rows = list(csv.DictReader(f))
    assert len(st_rows) == 20751 + 32094
    assert all(len(r["arrival_time"]) == 8 and len(r["departure_time"]) == 8 for r in st_rows[:200])

    # Single-railway ZIP export
    wr_zip = atlas.export_gtfs(tmp_path / "wr_gtfs.zip", railways=["western"], as_zip=True)
    assert wr_zip.is_file()
    with zipfile.ZipFile(wr_zip, "r") as zf:
        assert expected_files == set(zf.namelist())


def test_interchanges_dataset_003_api() -> None:
    atlas = MumbaiAtlas()

    nets = atlas.networks()
    assert len(nets) == 18
    assert len(atlas.networks(mode="metro")) == 11
    assert len(atlas.networks(status="temporarily_suspended")) == 1

    hubs = atlas.interchanges()
    assert len(hubs) == 48
    assert len(atlas.interchanges(operational_only=True)) == 41
    assert len(atlas.interchanges(interchange_class="both")) == 8
    assert len(atlas.interchanges(municipality="Thane")) == 3

    conns = atlas.interchange_connections()
    assert len(conns) == 113
    dadar_conns = atlas.interchange_connections(interchange="Dadar")
    assert set(dadar_conns["network_id"]) == {"NET_WR_SUB", "NET_CR_MAIN", "NET_MM_L3"}
    ddr_conns = atlas.interchange_connections(station="DDR")
    assert len(ddr_conns) == 1
    assert ddr_conns.iloc[0]["external_station_id"] == "MSR009"

    mono_conns = atlas.interchange_connections(mode="monorail")
    assert len(mono_conns) == 3
    assert (mono_conns["status"] == "temporarily_suspended").all()

    excluded = atlas.excluded_interchange_candidates()
    assert len(excluded) == 9

    # Verify all 72 suburban_rail connections link cleanly to Dataset #001 stations
    valid_sids = set(atlas.stations()["station_id"])
    sub_conns = atlas.interchange_connections(mode="suburban_rail")
    assert len(sub_conns) == 72
    assert set(sub_conns["external_station_id"]).issubset(valid_sids)
