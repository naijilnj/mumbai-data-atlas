"""Automated test suite for Mumbai Atlas Dataset #003 (Mumbai Transit Interchange Network)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

DATASET_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = DATASET_DIR / "data" / "processed"
STATIONS_CSV = (
    DATASET_DIR.parent / "mumbai_suburban" / "data" / "processed" / "mumbai_suburban_stations.csv"
)


def _load_csv(name: str) -> list[dict[str, str]]:
    with (PROCESSED_DIR / name).open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_validation_report_passes() -> None:
    report = json.loads((PROCESSED_DIR / "validation_report.json").read_text(encoding="utf-8"))
    assert report["validation_status"] == "PASS"
    assert report["error_count"] == 0


def test_core_tables_and_primary_keys() -> None:
    networks = _load_csv("networks.csv")
    interchanges = _load_csv("interchanges.csv")
    connections = _load_csv("interchange_connections.csv")

    assert len(networks) == 18
    assert "NET_MAHSR" not in {r["network_id"] for r in networks}
    assert len(interchanges) == 48
    assert len(connections) == 113
    assert len({r["network_id"] for r in networks}) == len(networks)
    assert len({r["interchange_id"] for r in interchanges}) == len(interchanges)
    assert len({r["connection_id"] for r in connections}) == len(connections)


def test_suburban_rail_foreign_keys_match_dataset_001() -> None:
    with STATIONS_CSV.open("r", encoding="utf-8", newline="") as handle:
        stations = {r["station_id"]: r for r in csv.DictReader(handle)}

    connections = _load_csv("interchange_connections.csv")
    suburban = [c for c in connections if c["mode"] == "suburban_rail"]
    assert len(suburban) >= 50
    for c in suburban:
        sid = c["external_station_id"]
        assert sid in stations, f"Missing Dataset #001 FK for {c['connection_id']}"
        assert c["external_station_code"] == stations[sid]["station_code"]


def test_monorail_is_temporarily_suspended() -> None:
    connections = _load_csv("interchange_connections.csv")
    mono = [c for c in connections if c["network_id"] == "NET_MONO_L1"]
    assert len(mono) >= 3
    for c in mono:
        assert c["status"] == "temporarily_suspended"
        assert c["effective_to"] == "2025-09-20"


def test_key_multimodal_hubs_present_with_expected_classes() -> None:
    interchanges = {h["canonical_name"]: h for h in _load_csv("interchanges.csv")}
    assert interchanges["Dadar"]["interchange_class"] == "both"
    assert interchanges["Dadar"]["hub_status"] == "operational"
    assert interchanges["CSMT"]["interchange_class"] == "both"
    assert interchanges["Andheri"]["interchange_class"] == "both"
    assert interchanges["Ghatkopar"]["interchange_class"] == "mode"
    assert interchanges["Dahisar East"]["interchange_class"] == "network"
    assert interchanges["CBD Belapur"]["interchange_class"] == "both"
    assert interchanges["BKC"]["interchange_class"] == "network"
    assert interchanges["BKC"]["hub_status"] == "under_construction"
    assert interchanges["Aarey JVLR"]["hub_status"] == "under_construction"
    assert interchanges["JVLR Junction - Jogeshwari East"]["hub_status"] == "under_construction"
    assert interchanges["Thane"]["interchange_class"] == "network"
    assert interchanges["Thane"]["hub_status"] == "operational"
    assert interchanges["Vadala Road"]["hub_status"] == "partial_operational"
    assert interchanges["Mahim Junction"]["district"] == "Mumbai City"


def test_excluded_proximity_candidates_documented() -> None:
    excluded = _load_csv("excluded_proximity_candidates.csv")
    assert len(excluded) >= 5
    reasons = {r["exclusion_reason"] for r in excluded}
    assert "street_proximity_only" in reasons
    assert "intra_network_branch_junction" in reasons
