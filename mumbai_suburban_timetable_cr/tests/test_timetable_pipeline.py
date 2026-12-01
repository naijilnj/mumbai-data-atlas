"""Automated unit and integration tests for Urbionic Dataset #002B (Central Railway Timetable, v1.0.0)."""

from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
PARSER_PATH = BASE_DIR / "scripts" / "03_parse_timetable.py"

spec = importlib.util.spec_from_file_location("cr_parse_timetable", PARSER_PATH)
parser_mod = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(parser_mod)


def test_parse_time_cell() -> None:
    assert parser_mod.parse_time_cell("00:02") == "00:02"
    assert parser_mod.parse_time_cell("3:51") == "03:51"
    assert parser_mod.parse_time_cell("23:59") == "23:59"
    assert parser_mod.parse_time_cell("…") is None
    assert parser_mod.parse_time_cell("...") is None
    assert parser_mod.parse_time_cell("0") is None
    assert parser_mod.parse_time_cell("`") is None
    assert parser_mod.parse_time_cell("R/O") is None
    assert parser_mod.parse_time_cell("0.6715") is None


def test_station_normalization_across_corridors() -> None:
    assert parser_mod.normalize_station_label("Mumbai CSMT") == "CSMT"
    assert parser_mod.normalize_station_label("Umbermalli") == "OMB"
    assert parser_mod.normalize_station_label("Diwa") == "DIVA"
    assert parser_mod.normalize_station_label("Ramnagar") == "RMAR"
    assert parser_mod.normalize_station_label("Seawood Darave Karave") == "SWDK"
    assert parser_mod.normalize_station_label("SNPD") == "SNCR"
    assert parser_mod.normalize_station_label("TARGHAR") == "TRGR"
    assert parser_mod.normalize_station_label("NHAVE SHEVA") == "NESA"
    assert parser_mod.normalize_station_label("UNKNOWN") is None


def test_train_code_and_official_flags() -> None:
    code, flags = parser_mod.extract_train_code_and_flags("97013 CK 7 AC # X", "97013")
    assert code == "CK 7"
    assert flags["is_ac"] is True
    assert flags["has_hash"] is True
    assert flags["has_x"] is True

    code2, flags2 = parser_mod.extract_train_code_and_flags("99011 TPL 11 $", "99011")
    assert code2 == "TPL 11"
    assert flags2["has_ladies_dollar"] is True

    code3, flags3 = parser_mod.extract_train_code_and_flags("95802 DL 4 15 C XX", "95802")
    assert code3 == "DL 4"
    assert flags3["coach_count"] == "15"
    assert flags3["has_xx"] is True


def test_generated_outputs_and_strict_provenance() -> None:
    proc = BASE_DIR / "data" / "processed"
    manifest = json.loads((BASE_DIR / "data" / "raw" / "cr_official_2026" / "source_manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["documents"]) == 12
    assert all(len(d["sha256"]) == 64 for d in manifest["documents"])

    with (proc / "trains.csv").open(encoding="utf-8") as f:
        trains = list(csv.DictReader(f))
    with (proc / "stop_times.csv").open(encoding="utf-8") as f:
        stops = list(csv.DictReader(f))
    with (proc / "stations.csv").open(encoding="utf-8") as f:
        stations = list(csv.DictReader(f))

    assert len(trains) == 1818
    assert len(stations) == 97  # 96 + Borivali (BVI, MSR022) via WBO 1
    assert len(stops) == 32094

    # Strict non-imputation rules
    for tr in trains:
        assert tr["service_type"] in ("Suburban EMU", "AC EMU")
        assert tr["service_days"] != "Daily"
        assert int(tr["stations_in_span_count"]) >= int(tr["stops_count"])

    # Complete stop-level provenance on every stop
    for s in stops:
        assert s["source"] == "Central Railway"
        assert s["source_document"].endswith(".pdf")
        assert s["source_page"].isdigit() and int(s["source_page"]) >= 1
        assert s["timetable_effective_from"] != ""

    # All 1,818 origin stops populate departure_time and leave arrival_time & halt_minutes NULL
    origins = [s for s in stops if int(s["stop_sequence"]) == 1]
    assert len(origins) == 1818
    assert all(s["departure_time"] != "" and s["arrival_time"] == "" and s["halt_minutes"] == "" for s in origins)

    # Verify stitched Panvel<->Goregaon through-service 98901 at Vadala Road has explicit arrival, departure & halt
    s_98901_vdlr = [s for s in stops if s["train_number"] == "98901" and s["station_code"] == "VDLR"]
    assert len(s_98901_vdlr) == 1
    assert s_98901_vdlr[0]["arrival_time"] == "06:58"
    assert s_98901_vdlr[0]["departure_time"] == "07:02"
    assert s_98901_vdlr[0]["halt_minutes"] == "4"

    # Verify WBO 1 (91491) terminates at Borivali [BVI, MSR022] at 21:50 (not Tilak Nagar)
    t_91491 = [t for t in trains if t["train_number"] == "91491"]
    assert len(t_91491) == 1
    assert t_91491[0]["destination_station_code"] == "BVI"
    assert t_91491[0]["destination_station_id"] == "MSR022"


def test_validation_report_passes() -> None:
    report = json.loads((BASE_DIR / "data" / "validation" / "validation_report.json").read_text(encoding="utf-8"))
    assert report["validation_status"] == "PASS_WITH_DOCUMENTED_SOURCE_ANOMALIES"
    assert report["unresolved_parser_errors"] == 0
    assert report["source_anomalies_total"] == 2
    assert report["source_values_omitted"] == 0
    assert report["reconciliation"]["ac_main_crossref_matched"] == "80/80"
    assert report["reconciliation"]["ac_harbour_crossref_matched"] == "28/28"
    assert report["reconciliation"]["harbour_vadala_through_services_stitched"] == 18
    assert report["reconciliation"]["harbour_thb_crossref_columns_deduplicated"] == 74
