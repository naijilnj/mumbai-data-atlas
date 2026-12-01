"""Automated unit and integration tests for Urbionic Dataset #002A pipeline (v1.0.1).

Covers:
1. Time parsing (normal HH:MM, wide-kerned '0 4 : 5 1', Dahanu HH:MM:SS, blank/'--' -> None, Excel float '0.6715' -> None)
2. Station label normalization against Dataset #001 CRIS codes
3. Train number & coach count extraction
4. Fixture test for explicit service annotations (AC, weekend Non-AC, NOT ON SUN ONLY, Passing, parse anomaly)
5. Output CSV & stop-level provenance integrity checks (including source_page on stop_times.csv)
6. v1.0.1 audit invariants: all 1,302 origin stops (including 93001 at Virar = 04:50), exact 92218 preservation,
   non-imputation of 90534 Prabhadevi 0.6715, 6 Dahanu 15-car reconciliations, and PASS_WITH_DOCUMENTED_SOURCE_ANOMALIES.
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
    assert len(stops) == 20751

    # Complete 4-field stop provenance on every single stop_times row
    for s in stops:
        assert s["source"] == "Western Railway"
        assert s["source_document"].endswith(".pdf")
        assert s["source_page"].isdigit() and int(s["source_page"]) >= 1
        assert s["timetable_effective_from"] == "2026-05-01"

    # Strict rule: No inferred 'Fast'/'Slow' in service_type and no inferred 'Daily' in service_days
    for tr in trains:
        assert tr["service_type"] not in ("Fast", "Slow", "Semi-Fast")
        assert tr["service_days"] != "Daily"

    # All 1,302 origin stops must populate departure_time and leave arrival_time & halt_minutes NULL
    origins = [s for s in stops if int(s["stop_sequence"]) == 1]
    assert len(origins) == 1302
    assert all(s["departure_time"] != "" and s["arrival_time"] == "" and s["halt_minutes"] == "" for s in origins)

    # Specifically verify Train 93001 at Virar (VR) = 04:50
    origin_93001 = [s for s in origins if s["train_number"] == "93001"]
    assert len(origin_93001) == 1
    assert origin_93001[0]["station_code"] == "VR"
    assert origin_93001[0]["departure_time"] == "04:50"
    assert origin_93001[0]["arrival_time"] == ""
    assert origin_93001[0]["halt_minutes"] == ""

    # Single-timestamp intermediate stops (1 < stop_sequence < stops_count) leave arrival_time & halt_minutes NULL
    stops_count_by_tid = {tr["train_id"]: int(tr["stops_count"]) for tr in trains}
    intermediate_sample = [
        s for s in stops
        if 1 < int(s["stop_sequence"]) < stops_count_by_tid[s["train_id"]]
    ][:200]
    assert len(intermediate_sample) == 200
    assert all(s["arrival_time"] == "" and s["departure_time"] != "" and s["halt_minutes"] == "" for s in intermediate_sample)

    # Terminal stops (stop_sequence == stops_count) populate arrival_time and leave departure_time NULL
    terminal_sample = [
        s for s in stops
        if int(s["stop_sequence"]) == stops_count_by_tid[s["train_id"]]
    ][:200]
    assert all(s["arrival_time"] != "" and s["departure_time"] == "" and s["halt_minutes"] == "" for s in terminal_sample)


def test_v101_anomalies_and_validation_report() -> None:
    proc = BASE_DIR / "data" / "processed"
    val_dir = BASE_DIR / "data" / "validation"

    with (proc / "trains.csv").open(encoding="utf-8") as f:
        trains = list(csv.DictReader(f))
    with (proc / "stop_times.csv").open(encoding="utf-8") as f:
        stops = list(csv.DictReader(f))
    with (proc / "service_notes.csv").open(encoding="utf-8") as f:
        notes = list(csv.DictReader(f))

    # Duplicate 92218 preserved verbatim (never renamed 92218A/92218B) with distinct train_ids
    rows_92218 = [t for t in trains if t["train_number"].startswith("92218")]
    assert len(rows_92218) == 2
    assert all(t["train_number"] == "92218" for t in rows_92218)
    assert len({t["train_id"] for t in rows_92218}) == 2

    # 90534 Prabhadevi 0.6715 omitted (never converted to 16:07 or 15:07) and documented in service_notes
    pbhd_90534 = [s for s in stops if s["train_number"] == "90534" and s["station_code"] == "PBHD"]
    assert len(pbhd_90534) == 0
    note_90534 = [n for n in notes if n["train_number"] == "90534" and n["note_type"] == "source_parse_anomaly"]
    assert len(note_90534) == 1
    assert "0.6715" in note_90534[0]["note_text"]

    # 90280 Mira Road 09:26 preserved verbatim and flagged
    mira_90280 = [s for s in stops if s["train_number"] == "90280" and s["station_code"] == "MIRA"]
    assert len(mira_90280) == 1
    assert mira_90280[0]["departure_time"] == "09:26"

    # Six 12-CAR -> 15-CAR Dahanu reconciliations retained in service_notes
    dahanu_reconciled = [n for n in notes if n["note_type"] == "dahanu_15car_renumbering"]
    assert len(dahanu_reconciled) == 6

    # Validation report v1.0.1 status & metrics
    report = json.loads((val_dir / "validation_report.json").read_text(encoding="utf-8"))
    assert report["validation_status"] == "PASS_WITH_DOCUMENTED_SOURCE_ANOMALIES"
    assert report["unresolved_parser_errors"] == 0
    assert report["source_anomalies_total"] == 9
    assert report["source_parse_anomalies"] == 1
    assert report["source_time_anomalies"] == 1
    assert report["duplicate_source_headers"] == 1
    assert report["source_service_renumbering"] == 6
    assert report["source_values_omitted"] == 1
