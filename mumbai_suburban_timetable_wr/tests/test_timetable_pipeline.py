"""Automated unit and integration tests for Urbionic Dataset #002A pipeline.

Covers:
1. Time parsing (normal HH:MM, wide-kerned '0 4 : 5 1', Dahanu HH:MM:SS, blank/'--' -> None, Excel float '0.6715' -> None)
2. Station label normalization against Dataset #001 CRIS codes
3. Train number & coach count extraction
4. Fixture test for explicit service annotations (AC, weekend Non-AC, NOT ON SUN ONLY, Passing, parse anomaly)
5. Output CSV & provenance integrity checks across trains.csv, stop_times.csv, stations.csv, service_notes.csv
"""

from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path
import pytest

BASE_DIR = Path(__file__).resolve().parents[1]
PARSER_PATH = BASE_DIR / "scripts" / "03_parse_timetable.py"

spec = importlib.util.spec_from_file_location("parse_timetable", PARSER_PATH)
parser_mod = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(parser_mod)


def test_parse_time_cell_variants() -> None:
    assert parser_mod.parse_time_cell("04:05") == "04:05"
    assert parser_mod.parse_time_cell("0 4 : 5 1") == "04:51"
    assert parser_mod.parse_time_cell("05:03:00") == "05:03"
    assert parser_mod.parse_time_cell("& 15:14") == "15:14"
    assert parser_mod.parse_time_cell("23:59") == "23:59"
    assert parser_mod.parse_time_cell("00:05") == "00:05"


def test_parse_time_cell_rejects_blanks_and_non_times() -> None:
    assert parser_mod.parse_time_cell("") is None
    assert parser_mod.parse_time_cell("   ") is None
    assert parser_mod.parse_time_cell("--") is None
    assert parser_mod.parse_time_cell("—") is None
    assert parser_mod.parse_time_cell(".") is None
    assert parser_mod.parse_time_cell("Passing") is None
    assert parser_mod.parse_time_cell("Air Condition") is None
    assert parser_mod.parse_time_cell("0.6715") is None
    assert parser_mod.parse_time_cell("25:10") is None


def test_station_normalization() -> None:
    assert parser_mod.normalize_station_label("CHURCHGATE") == "CCG"
    assert parser_mod.normalize_station_label("M'BAI CENTRAL (L)") == "MMCT"
    assert parser_mod.normalize_station_label("M'BAI CENTRAL(L)") == "MMCT"
    assert parser_mod.normalize_station_label("Mahim Jn.") == "MM"
    assert parser_mod.normalize_station_label("N a l l a  S o p a r a") == "NSP"
    assert parser_mod.normalize_station_label("Vaiterna") == "VTN"
    assert parser_mod.normalize_station_label("DAHANU ROAD") == "DRD"
    assert parser_mod.normalize_station_label("UNKNOWN STATION") is None


def test_train_number_and_coach_extraction() -> None:
    assert parser_mod.normalize_train_number("BVI 90001 12 CAR") == "90001"
    assert parser_mod.normalize_train_number("BYR 90007A 12 CAR") == "90007A"
    assert parser_mod.normalize_train_number("STATIONS DN TRAINS") is None
    assert parser_mod.extract_coach_count("VR 92001 15 CAR") == "15"
    assert parser_mod.extract_coach_count("BVI 94005 12 CAR") == "12"
    assert parser_mod.extract_coach_count("VR 90001") == ""


def test_annotation_fixture_extraction() -> None:
    station_map = {"BVI": "Borivali", "PBHD": "Prabhadevi"}
    body_fixture = [
        (None, "Air"),
        (None, "Condition"),
        (None, "ON SAT"),
        (None, "& SUN"),
        (None, "NON AC"),
        (None, "NOT ON"),
        (None, "SUN"),
        (None, "ONLY"),
        ("BVI", "Passing"),
        ("PBHD", "0.6715"),
    ]
    svc_type, coach_type, svc_days, notes = parser_mod.classify_explicit_annotations(
        train_id="WR_TEST_0001",
        train_no="94005",
        header_text="BVI 94005 12 CAR",
        body_annotations=body_fixture,
        station_name_by_code=station_map,
        source_doc="wr_ptt78_dn_2026-05-01.pdf",
        source_page=1,
    )
    assert svc_type == "AC EMU"
    assert coach_type == "AC (Mon-Fri) / Non-AC (Sat-Sun)"
    assert svc_days == "NOT ON SUN ONLY"
    note_types = {n["note_type"] for n in notes}
    assert "coach_count" in note_types
    assert "ac_designation" in note_types
    assert "weekend_coach_substitution" in note_types
    assert "service_days_restriction" in note_types
    assert "passing_non_stop" in note_types
    assert "source_parse_anomaly" in note_types


def test_generated_outputs_strict_provenance() -> None:
    proc = BASE_DIR / "data" / "processed"
    manifest_path = BASE_DIR / "data" / "raw" / "wr_official_2026" / "source_manifest.json"
    assert manifest_path.exists()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(manifest["documents"]) == 5
    assert all(len(d["sha256"]) == 64 for d in manifest["documents"])

    with (proc / "trains.csv").open(encoding="utf-8") as f:
        trains = list(csv.DictReader(f))
    with (proc / "stop_times.csv").open(encoding="utf-8") as f:
        stops = list(csv.DictReader(f))
    with (proc / "stations.csv").open(encoding="utf-8") as f:
        stations = list(csv.DictReader(f))

    assert len(trains) == 1302
    assert len(stations) == 37
    assert len(stops) > 20000

    # Strict rule: No inferred 'Fast'/'Slow' in service_type and no inferred 'Daily' in service_days
    for tr in trains:
        assert tr["service_type"] not in ("Fast", "Slow", "Semi-Fast")
        assert tr["service_days"] != "Daily"

    # Strict rule: Single-timestamp intermediate stops (1 < stop_sequence < stops_count) must leave arrival_time & halt_minutes empty (NULL)
    stops_count_by_tid = {tr["train_id"]: int(tr["stops_count"]) for tr in trains}
    intermediate_sample = [
        s for s in stops
        if 1 < int(s["stop_sequence"]) < stops_count_by_tid[s["train_id"]]
    ][:200]
    assert len(intermediate_sample) == 200
    assert all(s["arrival_time"] == "" and s["departure_time"] != "" and s["halt_minutes"] == "" for s in intermediate_sample)

    # Terminal stops (stop_sequence == stops_count) populate arrival_time and leave departure_time empty
    terminal_sample = [
        s for s in stops
        if int(s["stop_sequence"]) == stops_count_by_tid[s["train_id"]]
    ][:200]
    assert all(s["arrival_time"] != "" and s["departure_time"] == "" and s["halt_minutes"] == "" for s in terminal_sample)
