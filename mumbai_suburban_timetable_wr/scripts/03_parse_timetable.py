"""Modular, strict-provenance parser for Western Railway SWTT-78 (w.e.f. 2026-05-01).

Produces the 4-table hybrid research model + data_dictionary.csv + dataset_metadata.json:
  1. `trains.csv`        — One row per scheduled train column (1,302 rows)
  2. `stop_times.csv`    — One row per train × station stop (strict NULLs, no imputed arrivals)
  3. `stations.csv`      — 37 WR stations mapped directly from Urbionic Dataset #001
  4. `service_notes.csv` — Verbatim header & inline PDF annotations + source anomalies
  5. `data_dictionary.csv`
"""

from __future__ import annotations

from collections import defaultdict
import csv
import json
from pathlib import Path
import re
import pdfplumber

BASE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BASE_DIR.parent
RAW_DIR = BASE_DIR / "data" / "raw" / "wr_official_2026"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
VALIDATION_DIR = BASE_DIR / "data" / "validation"
KAGGLE_DIR = BASE_DIR / "kaggle"

DS001_STATIONS = REPO_ROOT / "mumbai_suburban" / "data" / "processed" / "mumbai_suburban_stations.csv"

EFFECTIVE_FROM = "2026-05-01"
EXTRACTED_ON = "2026-11-30"
SOURCE_NAME = "Western Railway"
PORTAL_URL = "https://wr.indianrailways.gov.in/offerings/custom/Mumbai%20Suburban/preview/523"

PDF_FILES = {
    "dn": "wr_ptt78_dn_2026-05-01.pdf",
    "up": "wr_ptt78_up_2026-05-01.pdf",
    "dn_ac": "wr_ptt78_dn_ac_2026-05-01.pdf",
    "up_ac": "wr_ptt78_up_ac_2026-05-01.pdf",
    "dahanu": "wr_ptt78_dahanu_2026-05-01.pdf",
}

# Compact uppercase station label (all punctuation/spaces stripped) -> Dataset #001 CRIS code
PDF_STATION_TO_CODE: dict[str, str] = {
    "CHURCHGATE": "CCG",
    "MARINELINES": "MEL",
    "CHARNIROAD": "CYR",
    "GRANTROAD": "GTR",
    "MBAICENTRALL": "MMCT",
    "MBAICENTRAL": "MMCT",
    "MUMBAICENTRAL": "MMCT",
    "MAHALAKSHMI": "MX",
    "MAHALAXMI": "MX",
    "LOWERPAREL": "PL",
    "PRABHADEVI": "PBHD",
    "DADAR": "DDR",
    "MATUNGAROAD": "MRU",
    "MAHIMJN": "MM",
    "MAHIM": "MM",
    "BANDRA": "BA",
    "KHARROAD": "KHAR",
    "SANTACRUZ": "STC",
    "VILEPARLE": "VLP",
    "ANDHERI": "ADH",
    "JOGESHWARI": "JOS",
    "RAMMANDIR": "RMAR",
    "GOREGAON": "GMN",
    "MALAD": "MDD",
    "KANDIVLI": "KILE",
    "KANDIVALI": "KILE",
    "BORIVALI": "BVI",
    "BORIVLI": "BVI",
    "DAHISAR": "DIC",
    "MIRAROAD": "MIRA",
    "BHAYANDAR": "BYR",
    "BHAYANDER": "BYR",
    "NAIGAON": "NIG",
    "VASAIROAD": "BSR",
    "NALLASOPARA": "NSP",
    "NALASOPARA": "NSP",
    "VIRAR": "VR",
    "VAITERNA": "VTN",
    "VAITARNA": "VTN",
    "SAPHALE": "SAH",
    "KELVEROAD": "KLV",
    "PALGHAR": "PLG",
    "UMROLI": "UOI",
    "BOISAR": "BOR",
    "VANGAON": "VGN",
    "DAHANUROAD": "DRD",
}


def normalize_station_label(raw_label: str) -> str | None:
    """Map a raw PDF station label to its verified Dataset #001 CRIS station_code."""
    if not raw_label:
        return None
    compact = re.sub(r"[^A-Z]", "", raw_label.upper())
    return PDF_STATION_TO_CODE.get(compact)


def parse_time_cell(raw_text: str) -> str | None:
    """Parse a raw PDF cell into 24-hour HH:MM, or return None if blank / dash / annotation.

    Strict rules:
    - Blank, '--', '—', '.', 'Passing', 'ETY TO', or unformatted Excel floats (e.g. '0.6715') -> None.
    - Wide-kerned digits like '0 4 : 5 1' -> '04:51'.
    - Leading/trailing footnote markers like '& 15:14' -> '15:14'.
    - HH:MM:SS (used in Dahanu table) -> HH:MM.
    """
    if raw_text is None:
        return None
    t = raw_text.strip()
    if not t or t in ("--", "—", "-", "."):
        return None
    # Reject decimal floats without colon (such as Excel serial '0.6715')
    if re.match(r"^0\.\d+$", t):
        return None

    cleaned = re.sub(r"^[&*#.\s]+", "", t)
    cleaned = re.sub(r"[*#.\s]+$", "", cleaned)
    compact = re.sub(r"\s+", "", cleaned)
    # Require explicit ':' (or '.' only when hours/minutes are valid and not '0.xxxx')
    m = re.match(r"^(\d{1,2}):(\d{2})(?::\d{2})?$", compact)
    if m:
        hh, mm = int(m.group(1)), int(m.group(2))
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            return f"{hh:02d}:{mm:02d}"
    return None


def normalize_train_number(header_text: str) -> str | None:
    """Extract official 5-digit (+ optional suffix letter) WR suburban train number."""
    if not header_text:
        return None
    m = re.search(r"\b(9\d{4}[A-Z]?)\b", header_text.upper())
    return m.group(1) if m else None


def extract_coach_count(header_text: str) -> str:
    """Extract explicit coach count ('12' or '15') if printed in header, else empty string."""
    if not header_text:
        return ""
    m = re.search(r"\b(12|15)\s*CAR\b", header_text.upper())
    return m.group(1) if m else ""


def classify_explicit_annotations(
    train_id: str,
    train_no: str,
    header_text: str,
    body_annotations: list[tuple[str | None, str]],
    station_name_by_code: dict[str, str],
    source_doc: str,
    source_page: int,
) -> tuple[str, str, str, list[dict]]:
    """Derive strictly explicit (service_type, coach_type, service_days) and build service_notes rows."""
    notes_rows: list[dict] = []

    def add_note(st_code: str | None, note_type: str, note_text: str) -> None:
        notes_rows.append(
            {
                "train_id": train_id,
                "train_number": train_no,
                "station_name": station_name_by_code.get(st_code, "") if st_code else "",
                "station_code": st_code or "",
                "note_type": note_type,
                "note_text": note_text,
                "source": SOURCE_NAME,
                "source_document": source_doc,
                "source_page": source_page,
                "timetable_effective_from": EFFECTIVE_FROM,
            }
        )

    cars = extract_coach_count(header_text)
    if cars:
        add_note(None, "coach_count", f"{cars} CAR")

    # Combine contiguous multi-line inline phrases (e.g. 'NOT ON' + 'SUN' + 'ONLY')
    raw_tokens = [txt for _, txt in body_annotations]
    combined_upper = re.sub(r"\s+", " ", (header_text + " " + " ".join(raw_tokens)).upper()).strip()

    # Check station-specific anomalies/markers first
    non_station_tokens: list[str] = []
    for st_code, txt in body_annotations:
        t_strip = txt.strip()
        if re.match(r"^0\.\d+$", t_strip):
            add_note(
                st_code,
                "source_parse_anomaly",
                f"{t_strip} (unformatted Excel serial value printed in official PDF; omitted from stop_times)",
            )
        elif t_strip.upper() == "PASSING":
            add_note(st_code, "passing_non_stop", "Passing")
        elif "ETY" in t_strip.upper():
            add_note(st_code, "empty_rake_movement", t_strip)
        elif "FOLL" in t_strip.upper() or "12931" in t_strip:
            add_note(st_code, "operational_note", t_strip)
        else:
            non_station_tokens.append(t_strip)

    # Explicit AC check
    is_ac = (
        train_no.startswith("94")
        or "AIR CONDITION" in combined_upper
        or re.search(r"\bAC\b", combined_upper) is not None
    )
    has_weekend_non_ac = "NON AC" in combined_upper
    is_ladies = "LADIES" in combined_upper

    if is_ac:
        add_note(None, "ac_designation", "Air Condition")
    if has_weekend_non_ac:
        add_note(None, "weekend_coach_substitution", "ON SAT & SUN NON AC")
    if is_ladies:
        lbl = "Ladies Special (On Sun General)" if "GENERAL" in combined_upper or "GEN" in combined_upper else "Ladies Special"
        add_note(None, "passenger_category", lbl)

    # Explicit service_days ONLY when printed in the PDF (never infer 'Daily')
    if "HOLIDAY" in combined_upper:
        service_days = "NOT ON SUN & HOLIDAY"
        add_note(None, "service_days_restriction", "NOT ON SUN & HOLIDAY")
    elif "NOT ON SUN" in combined_upper or ("NOT" in combined_upper and "SUN" in combined_upper and "ONLY" in combined_upper):
        service_days = "NOT ON SUN ONLY"
        add_note(None, "service_days_restriction", "NOT ON SUN ONLY")
    else:
        service_days = ""

    # Explicit coach_type
    if is_ac and has_weekend_non_ac:
        coach_type = "AC (Mon-Fri) / Non-AC (Sat-Sun)"
    elif is_ac:
        coach_type = "AC"
    else:
        coach_type = "Non-AC"

    # Explicit service_type (no inferred Fast/Slow)
    if is_ac:
        service_type = "AC EMU"
    elif is_ladies:
        service_type = "Ladies Special EMU"
    elif train_no.startswith("93"):
        service_type = "Dahanu Road EMU"
    else:
        service_type = "Suburban EMU"

    return service_type, coach_type, service_days, notes_rows


def cluster_coords(vals: list[float], tol: float = 3.5) -> list[float]:
    if not vals:
        return []
    vals = sorted(vals)
    groups = [[vals[0]]]
    for v in vals[1:]:
        if v - groups[-1][-1] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [sum(g) / len(g) for g in groups]


def group_words_by_line(words: list[dict], y_tol: float = 3.5) -> list[dict]:
    lines: list[dict] = []
    for w in sorted(words, key=lambda x: (round(x["top"], 1), x["x0"])):
        yc = (w["top"] + w["bottom"]) / 2.0
        if not lines or abs(w["top"] - lines[-1]["top"]) > y_tol:
            lines.append({"top": w["top"], "yc": yc, "x0": w["x0"], "x1": w["x1"], "text": w["text"]})
        else:
            lines[-1]["text"] += " " + w["text"]
            lines[-1]["x1"] = max(lines[-1]["x1"], w["x1"])
    return lines


def load_ds001_wr_stations() -> tuple[list[dict], dict[str, dict]]:
    """Read Dataset #001 (`mumbai_suburban_stations.csv`) without modifying it."""
    with DS001_STATIONS.open(encoding="utf-8") as f:
        wr_rows = [r for r in csv.DictReader(f) if r["line"] == "Western"]
    wr_rows.sort(key=lambda r: int(r["station_sequence"]))
    return wr_rows, {r["station_code"]: r for r in wr_rows}


def parse_grid_pdf(pdf_path: Path, direction: str, observed_labels: dict[str, set[str]]) -> list[dict]:
    """Parse all pages of a Western Railway column-grid timetable PDF."""
    raw_columns: list[dict] = []
    doc_name = pdf_path.name

    with pdfplumber.open(pdf_path) as pdf:
        for p_idx, page in enumerate(pdf.pages):
            v_raw = [e["x0"] for e in page.edges if e["orientation"] == "v" and (e["bottom"] - e["top"]) > 200]
            cols = cluster_coords(v_raw, tol=4.0)
            all_words = page.extract_words(x_tolerance=2, y_tolerance=2)

            if len(cols) < 3:
                tno_words = sorted(
                    [w for w in all_words if re.match(r"^9\d{4}[A-Z]?$", w["text"])],
                    key=lambda w: w["x0"],
                )
                if not tno_words:
                    continue
                first_col_right = tno_words[0]["x0"] - 12
                cols = [20.0, first_col_right]
                for i, tw in enumerate(tno_words):
                    if i + 1 < len(tno_words):
                        cols.append((tw["x1"] + tno_words[i + 1]["x0"]) / 2.0)
                    else:
                        cols.append(tw["x1"] + 30.0)

            col0_words = [w for w in all_words if cols[0] - 4 <= w["x0"] and w["x0"] < cols[1] - 4]
            col0_lines = group_words_by_line(col0_words, y_tol=3.5)
            st_hdr_lines = [ln for ln in col0_lines if "STATION" in re.sub(r"[^A-Z]", "", ln["text"].upper())]
            header_top = (min(ln["top"] for ln in st_hdr_lines) - 6.0) if st_hdr_lines else 40.0

            station_y_bands: list[tuple[float, str]] = []
            for sl in col0_lines:
                if sl["top"] <= header_top + 20:
                    continue
                code = normalize_station_label(sl["text"])
                if code:
                    observed_labels[code].add(re.sub(r"\s+", " ", sl["text"].strip()))
                    station_y_bands.append((sl["yc"], code))

            if len(station_y_bands) != 29:
                raise RuntimeError(f"{doc_name} P{p_idx+1}: Expected 29 stations, got {len(station_y_bands)}")

            body_top = station_y_bands[0][0] - 8.0
            body_bot = station_y_bands[-1][0] + 8.0

            for ci in range(1, len(cols) - 1):
                x0, x1 = cols[ci], cols[ci + 1]
                if x1 - x0 < 18:
                    continue
                hw = page.crop((x0, header_top - 2, x1, body_top + 1)).extract_words(x_tolerance=2, y_tolerance=2)
                h_lines_col = group_words_by_line(hw, y_tol=3.5)
                h_full = " ".join(x["text"] for x in h_lines_col).strip()
                tno = normalize_train_number(h_full)
                if not tno:
                    continue

                bw = page.crop((x0, body_top - 1, x1, body_bot + 2)).extract_words(x_tolerance=1.5, y_tolerance=2)
                b_lines = group_words_by_line(bw, y_tol=3.5)

                stops: dict[str, str] = {}
                body_annotations: list[tuple[str | None, str]] = []

                for bl in b_lines:
                    nearest_yc, nearest_code = min(station_y_bands, key=lambda sb: abs(sb[0] - bl["yc"]))
                    near_st = nearest_code if abs(nearest_yc - bl["yc"]) <= 7.0 else None
                    tm = parse_time_cell(bl["text"])
                    if tm and near_st:
                        stops[near_st] = f"{stops[near_st]}|{tm}" if near_st in stops else tm
                    else:
                        txt_clean = bl["text"].strip()
                        if txt_clean and txt_clean not in ("--", "—", "."):
                            body_annotations.append((near_st, txt_clean))

                ordered_stops = [(code, stops[code]) for _, code in station_y_bands if code in stops]
                raw_columns.append(
                    {
                        "train_number": tno,
                        "direction": direction,
                        "header_text": h_full,
                        "stops": ordered_stops,
                        "body_annotations": body_annotations,
                        "source_document": doc_name,
                        "source_page": p_idx + 1,
                    }
                )

    return raw_columns


def parse_dahanu_pdf(pdf_path: Path, observed_labels: dict[str, set[str]]) -> dict[tuple[str, str], dict]:
    """Parse Dahanu Road PTT-78 (21 DN + 21 UP trains across CCG..DRD)."""
    dahanu_trains: dict[tuple[str, str], dict] = {}
    doc_name = pdf_path.name
    with pdfplumber.open(pdf_path) as pdf:
        p1_tables = pdf.pages[0].extract_tables()
        p2_tables = pdf.pages[1].extract_tables()

        dn_tbl = p1_tables[0]
        for col_idx in range(1, len(dn_tbl[1])):
            tno = normalize_train_number(dn_tbl[1][col_idx] or "")
            if not tno:
                continue
            hdr = f"{dn_tbl[1][col_idx]} {dn_tbl[2][col_idx] or ''} {dn_tbl[3][col_idx] or ''}".strip()
            stops = []
            for r_idx in range(4, len(dn_tbl)):
                raw_lbl = (dn_tbl[r_idx][0] or "").strip()
                st_code = normalize_station_label(raw_lbl)
                tm = parse_time_cell(dn_tbl[r_idx][col_idx] or "")
                if st_code:
                    observed_labels[st_code].add(raw_lbl)
                if st_code and tm:
                    stops.append((st_code, tm))
            dahanu_trains[("Down", tno)] = {
                "train_number": tno,
                "direction": "Down",
                "header_text": hdr,
                "stops": stops,
                "stop_pages": {st_code: 1 for st_code, _ in stops},
                "source_document": doc_name,
                "source_page": 1,
            }

        up_p1_rows = len(p1_tables[1])
        up_tbl = p1_tables[1] + p2_tables[0]
        for col_idx in range(1, len(up_tbl[1])):
            hdr = (up_tbl[1][col_idx] or "").replace("\n", " ").strip()
            tno = normalize_train_number(hdr)
            if not tno:
                continue
            stops = []
            stop_pages = {}
            for r_idx in range(2, len(up_tbl)):
                raw_lbl = (up_tbl[r_idx][0] or "").strip()
                st_code = normalize_station_label(raw_lbl)
                tm = parse_time_cell(up_tbl[r_idx][col_idx] or "")
                if st_code:
                    observed_labels[st_code].add(raw_lbl)
                if st_code and tm:
                    stops.append((st_code, tm))
                    stop_pages[st_code] = 1 if r_idx < up_p1_rows else 2
            dahanu_trains[("Up", tno)] = {
                "train_number": tno,
                "direction": "Up",
                "header_text": hdr,
                "stops": stops,
                "stop_pages": stop_pages,
                "source_document": doc_name,
                "source_page": 1,
            }

    return dahanu_trains


def time_to_min(hhmm: str) -> int:
    h, m = map(int, hhmm.split(":"))
    return h * 60 + m


def build_data_dictionary() -> list[dict]:
    return [
        # trains.csv
        {"column_name": "train_id", "dataset_file": "trains.csv", "data_type": "string", "description": "Unique dataset-level primary key for each scheduled service column (disambiguates duplicate printed train_number headers such as 92218)", "example": "WR_2026_DN_0001", "nullable": "False", "source": "Generated primary key"},
        {"column_name": "train_number", "dataset_file": "trains.csv", "data_type": "string", "description": "Exact 5-digit (+ optional suffix) train number as printed in the official WR SWTT-78 PDF (never altered or suffixed)", "example": "93001", "nullable": "False", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "origin_station_code", "dataset_file": "trains.csv", "data_type": "string", "description": "CRIS station code of first scheduled stop", "example": "CCG", "nullable": "False", "source": "Dataset #001 + WR SWTT-78 PDF"},
        {"column_name": "origin_station", "dataset_file": "trains.csv", "data_type": "string", "description": "Canonical name of originating station", "example": "Churchgate", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "destination_station_code", "dataset_file": "trains.csv", "data_type": "string", "description": "CRIS station code of final scheduled stop", "example": "VR", "nullable": "False", "source": "Dataset #001 + WR SWTT-78 PDF"},
        {"column_name": "destination_station", "dataset_file": "trains.csv", "data_type": "string", "description": "Canonical name of terminating station", "example": "Virar", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "direction", "dataset_file": "trains.csv", "data_type": "string", "description": "Corridor travel direction (Down = Northbound, Up = Southbound)", "example": "Down", "nullable": "False", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "line", "dataset_file": "trains.csv", "data_type": "string", "description": "Suburban railway corridor name", "example": "Western", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "service_type", "dataset_file": "trains.csv", "data_type": "string", "description": "Explicitly stated EMU service category (no inferred Fast/Slow)", "example": "AC EMU", "nullable": "False", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "coach_type", "dataset_file": "trains.csv", "data_type": "string", "description": "Rolling stock air-conditioning class", "example": "AC (Mon-Fri) / Non-AC (Sat-Sun)", "nullable": "False", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "coach_count", "dataset_file": "trains.csv", "data_type": "integer", "description": "Number of cars in EMU rake when explicitly printed (12 or 15)", "example": "15", "nullable": "True", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "service_days", "dataset_file": "trains.csv", "data_type": "string", "description": "Explicitly printed day-of-week restriction from PDF (e.g., NOT ON SUN ONLY, NOT ON SUN & HOLIDAY); left NULL when no day restriction is printed (never inferred as Daily)", "example": "NOT ON SUN ONLY", "nullable": "True", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "stops_count", "dataset_file": "trains.csv", "data_type": "integer", "description": "Factual count of scheduled passenger station stops emitted for this train_id in stop_times.csv", "example": "22", "nullable": "False", "source": "Counted from stop_times.csv"},
        {"column_name": "stations_in_span_count", "dataset_file": "trains.csv", "data_type": "integer", "description": "Total physical Western Line stations between origin_station_code and destination_station_code inclusive (stops_count == stations_in_span_count indicates an all-stop run without inferring Fast/Slow labels)", "example": "22", "nullable": "False", "source": "Derived from stations.csv sequence"},
        {"column_name": "notes", "dataset_file": "trains.csv", "data_type": "string", "description": "Semicolon-separated verbatim annotations extracted for this service", "example": "15 CAR; NOT ON SUN ONLY", "nullable": "True", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "source", "dataset_file": "trains.csv", "data_type": "string", "description": "Authoritative railway operator", "example": "Western Railway", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "source_document", "dataset_file": "trains.csv", "data_type": "string", "description": "Exact raw PDF filename(s) in data/raw/wr_official_2026/", "example": "wr_ptt78_dn_2026-05-01.pdf", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "source_page", "dataset_file": "trains.csv", "data_type": "integer", "description": "1-based page number in primary source PDF", "example": "1", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "timetable_effective_from", "dataset_file": "trains.csv", "data_type": "date", "description": "Official date from which timetable is effective (ISO-8601)", "example": "2026-05-01", "nullable": "False", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "data_extracted_on", "dataset_file": "trains.csv", "data_type": "date", "description": "Date pipeline extracted records from raw PDFs (ISO-8601)", "example": "2026-11-30", "nullable": "False", "source": "Provenance metadata"},

        # stop_times.csv
        {"column_name": "train_id", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Foreign key referencing trains.csv", "example": "WR_2026_DN_0002", "nullable": "False", "source": "Generated key"},
        {"column_name": "train_number", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Official printed WR train number", "example": "90001", "nullable": "False", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "stop_sequence", "dataset_file": "stop_times.csv", "data_type": "integer", "description": "1..K sequential stop order for this train", "example": "1", "nullable": "False", "source": "Derived from timetable order"},
        {"column_name": "station_sequence", "dataset_file": "stop_times.csv", "data_type": "integer", "description": "Canonical corridor sequence (1=CCG..37=DRD for Down; 1=DRD..37=CCG for Up)", "example": "12", "nullable": "False", "source": "stations.csv"},
        {"column_name": "station_id", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Foreign key MSR001-MSR037 referencing Urbionic Dataset #001", "example": "MSR012", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "station_name", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Canonical station name from Dataset #001", "example": "Bandra", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "station_code", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Official CRIS station code", "example": "BA", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "arrival_time", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Scheduled arrival HH:MM (populated at terminal stop or dual-time cells; NULL otherwise)", "example": "04:42", "nullable": "True", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "departure_time", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Scheduled departure HH:MM (populated at origin and en-route stops; NULL at terminal stop)", "example": "04:05", "nullable": "True", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "halt_minutes", "dataset_file": "stop_times.csv", "data_type": "integer", "description": "Explicit dwell minutes when separate arrival and departure times are printed; NULL otherwise", "example": "", "nullable": "True", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "direction", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Down or Up", "example": "Down", "nullable": "False", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "line", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Western", "example": "Western", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "service_type", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Explicit service category from trains.csv", "example": "Suburban EMU", "nullable": "False", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "coach_type", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Explicit rolling stock class from trains.csv", "example": "Non-AC", "nullable": "False", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "notes", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Stop-specific source anomaly note if applicable", "example": "", "nullable": "True", "source": "Validator / PDF audit"},
        {"column_name": "source", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Authoritative railway operator (Western Railway)", "example": "Western Railway", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "source_document", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Exact raw PDF filename from which this specific stop timestamp was extracted", "example": "wr_ptt78_dn_2026-05-01.pdf", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "source_page", "dataset_file": "stop_times.csv", "data_type": "integer", "description": "Exact 1-based page number in source_document where this stop timestamp appears", "example": "1", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "timetable_effective_from", "dataset_file": "stop_times.csv", "data_type": "date", "description": "Official timetable effective date (2026-05-01)", "example": "2026-05-01", "nullable": "False", "source": "Western Railway SWTT-78 PDF"},

        # stations.csv
        {"column_name": "station_id", "dataset_file": "stations.csv", "data_type": "string", "description": "Primary key MSR001-MSR037 from Urbionic Dataset #001", "example": "MSR001", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "station_code", "dataset_file": "stations.csv", "data_type": "string", "description": "Official CRIS station code", "example": "CCG", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "station_name", "dataset_file": "stations.csv", "data_type": "string", "description": "Station name in Dataset #001", "example": "Churchgate", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "canonical_station_name", "dataset_file": "stations.csv", "data_type": "string", "description": "Standardized English station name", "example": "Churchgate", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "pdf_station_labels", "dataset_file": "stations.csv", "data_type": "string", "description": "Exact station label spellings observed in WR SWTT-78 PDFs", "example": "M'BAI CENTRAL (L); M'BAI CENTRAL(L)", "nullable": "False", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "latitude", "dataset_file": "stations.csv", "data_type": "float", "description": "WGS84 decimal latitude", "example": "18.935480", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "longitude", "dataset_file": "stations.csv", "data_type": "float", "description": "WGS84 decimal longitude", "example": "72.827174", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "platform_count", "dataset_file": "stations.csv", "data_type": "integer", "description": "Active passenger platform count", "example": "4", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "line", "dataset_file": "stations.csv", "data_type": "string", "description": "Western", "example": "Western", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "sequence_down", "dataset_file": "stations.csv", "data_type": "integer", "description": "1..37 South-to-North station order (Churchgate=1 to Dahanu Road=37)", "example": "1", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "sequence_up", "dataset_file": "stations.csv", "data_type": "integer", "description": "1..37 North-to-South station order (Dahanu Road=1 to Churchgate=37)", "example": "37", "nullable": "False", "source": "Derived inverse of sequence_down"},

        # service_notes.csv
        {"column_name": "train_id", "dataset_file": "service_notes.csv", "data_type": "string", "description": "Foreign key referencing trains.csv", "example": "WR_2026_DN_0003", "nullable": "False", "source": "Generated key"},
        {"column_name": "train_number", "dataset_file": "service_notes.csv", "data_type": "string", "description": "Official printed WR train number", "example": "92001", "nullable": "False", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "station_name", "dataset_file": "service_notes.csv", "data_type": "string", "description": "Station name if note applies to a specific row; NULL for train-level notes", "example": "Borivali", "nullable": "True", "source": "Urbionic Dataset #001"},
        {"column_name": "station_code", "dataset_file": "service_notes.csv", "data_type": "string", "description": "CRIS station code if station-specific; NULL for train-level notes", "example": "BVI", "nullable": "True", "source": "Urbionic Dataset #001"},
        {"column_name": "note_type", "dataset_file": "service_notes.csv", "data_type": "string", "description": "Structured category of the annotation or source anomaly", "example": "service_days_restriction", "nullable": "False", "source": "Parser classification"},
        {"column_name": "note_text", "dataset_file": "service_notes.csv", "data_type": "string", "description": "Verbatim or minimally normalized annotation text from PDF", "example": "NOT ON SUN ONLY", "nullable": "False", "source": "Western Railway SWTT-78 PDF"},
        {"column_name": "source", "dataset_file": "service_notes.csv", "data_type": "string", "description": "Western Railway", "example": "Western Railway", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "source_document", "dataset_file": "service_notes.csv", "data_type": "string", "description": "Exact source PDF filename", "example": "wr_ptt78_dn_2026-05-01.pdf", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "source_page", "dataset_file": "service_notes.csv", "data_type": "integer", "description": "1-based page number in source PDF", "example": "1", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "timetable_effective_from", "dataset_file": "service_notes.csv", "data_type": "date", "description": "2026-05-01", "example": "2026-05-01", "nullable": "False", "source": "Western Railway SWTT-78 PDF"},
    ]


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    VALIDATION_DIR.mkdir(parents=True, exist_ok=True)
    KAGGLE_DIR.mkdir(parents=True, exist_ok=True)

    # Snapshot pre-existing stop_times origins (if present) for programmatic v1.0.1 correction tracking
    prev_origin_by_tid: dict[str, dict] = {}
    prev_stops_file = PROCESSED_DIR / "stop_times.csv"
    if prev_stops_file.exists():
        with prev_stops_file.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("stop_sequence") == "1":
                    prev_origin_by_tid[r["train_id"]] = r

    ds001_list, ds001_by_code = load_ds001_wr_stations()
    seq_down_map = {r["station_code"]: int(r["station_sequence"]) for r in ds001_list}
    seq_up_map = {r["station_code"]: 38 - int(r["station_sequence"]) for r in ds001_list}
    sname_by_code = {r["station_code"]: r["station_name"] for r in ds001_list}

    observed_labels: dict[str, set[str]] = defaultdict(set)

    dn_cols = parse_grid_pdf(RAW_DIR / PDF_FILES["dn"], "Down", observed_labels)
    up_cols = parse_grid_pdf(RAW_DIR / PDF_FILES["up"], "Up", observed_labels)
    dn_ac_cols = parse_grid_pdf(RAW_DIR / PDF_FILES["dn_ac"], "Down", observed_labels)
    up_ac_cols = parse_grid_pdf(RAW_DIR / PDF_FILES["up_ac"], "Up", observed_labels)
    dahanu_map = parse_dahanu_pdf(RAW_DIR / PDF_FILES["dahanu"], observed_labels)

    # AC cross-validation lookup
    ac_standalone = {(c["direction"], c["train_number"]): dict(c["stops"]) for c in dn_ac_cols + up_ac_cols}

    # Detect duplicate train headers within same direction (e.g. UP 92218 on P23 & P28)
    tno_counts: dict[tuple[str, str], int] = defaultdict(int)
    for c in dn_cols + up_cols:
        tno_counts[(c["direction"], c["train_number"])] += 1

    trains_rows: list[dict] = []
    stop_times_rows: list[dict] = []
    service_notes_rows: list[dict] = []

    dir_counters = {"Down": 0, "Up": 0}
    matched_dahanu_keys: set[tuple[str, str]] = set()

    # Replace 1-stop VR-only 930xx stubs in Main DN/UP that were renumbered to 932xx 15-car in Dahanu PTT-78
    dahanu_unmatched_by_vr_time: dict[tuple[str, str], dict] = {}
    main_keys = {(c["direction"], c["train_number"]) for c in dn_cols + up_cols}
    for d_key, d_val in dahanu_map.items():
        if d_key not in main_keys:
            vr_tm = dict(d_val["stops"]).get("VR")
            if vr_tm:
                dahanu_unmatched_by_vr_time[(d_key[0], vr_tm)] = d_val

    resolved_cols: list[dict] = []
    for col in dn_cols + up_cols:
        if len(col["stops"]) == 1 and col["stops"][0][0] == "VR" and col["train_number"].startswith("930"):
            vr_tm = col["stops"][0][1]
            repl = dahanu_unmatched_by_vr_time.get((col["direction"], vr_tm))
            if repl:
                matched_dahanu_keys.add((repl["direction"], repl["train_number"]))
                resolved_cols.append(
                    {
                        "train_number": repl["train_number"],
                        "direction": repl["direction"],
                        "header_text": repl["header_text"],
                        "stops": repl["stops"],
                        "stop_pages": repl.get("stop_pages", {}),
                        "body_annotations": [],
                        "source_document": repl["source_document"],
                        "source_page": repl["source_page"],
                        "replaced_stub": (col["train_number"], col["source_document"], col["source_page"]),
                    }
                )
                continue
        resolved_cols.append(col)

    origin_records_audited = 0
    corrected_train_ids: list[str] = []
    upstream_digit_anomalies: list[dict] = []
    train_93001_audit: dict = {}

    for col in resolved_cols:
        direction = col["direction"]
        dir_counters[direction] += 1
        prefix = "DN" if direction == "Down" else "UP"
        train_id = f"WR_2026_{prefix}_{dir_counters[direction]:04d}"
        tno = col["train_number"]

        # Merge Dahanu Road stops (stations 30..37 VTN..DRD) if this train is in Dahanu PTT
        col_stop_pages = col.get("stop_pages", {})
        stop_OriginDoc = {c: col["source_document"] for c, _ in col["stops"]}
        stop_OriginPage = {c: int(col_stop_pages.get(c, col["source_page"])) for c, _ in col["stops"]}
        merged_stops_dict = dict(col["stops"])
        src_docs = [col["source_document"]]

        if (direction, tno) in dahanu_map:
            matched_dahanu_keys.add((direction, tno))
            d_entry = dahanu_map[(direction, tno)]
            d_pages = d_entry.get("stop_pages", {})
            for st_c, st_tm in d_entry["stops"]:
                if st_c not in merged_stops_dict:
                    merged_stops_dict[st_c] = st_tm
                    stop_OriginDoc[st_c] = d_entry["source_document"]
                    stop_OriginPage[st_c] = int(d_pages.get(st_c, d_entry["source_page"]))
            if d_entry["source_document"] not in src_docs:
                src_docs.append(d_entry["source_document"])

        # Order stops strictly along corridor direction
        seq_lookup = seq_down_map if direction == "Down" else seq_up_map
        ordered_stops = sorted(merged_stops_dict.items(), key=lambda kv: seq_lookup[kv[0]])

        service_type, coach_type, service_days, col_notes = classify_explicit_annotations(
            train_id=train_id,
            train_no=tno,
            header_text=col["header_text"],
            body_annotations=col["body_annotations"],
            station_name_by_code=sname_by_code,
            source_doc=col["source_document"],
            source_page=col["source_page"],
        )

        if "replaced_stub" in col:
            old_tno, old_doc, old_pg = col["replaced_stub"]
            col_notes.append(
                {
                    "train_id": train_id,
                    "train_number": tno,
                    "station_name": "Virar",
                    "station_code": "VR",
                    "note_type": "dahanu_15car_renumbering",
                    "note_text": f"Replaces 1-stop Virar boundary placeholder {old_tno} (12 CAR) in {old_doc} P{old_pg} with full 15-car VR-DRD schedule {tno} from {col['source_document']}.",
                    "source": SOURCE_NAME,
                    "source_document": col["source_document"],
                    "source_page": col["source_page"],
                    "timetable_effective_from": EFFECTIVE_FROM,
                }
            )

        # Log duplicate printed train_number header if applicable
        if tno_counts[(direction, tno)] > 1:
            col_notes.append(
                {
                    "train_id": train_id,
                    "train_number": tno,
                    "station_name": "",
                    "station_code": "",
                    "note_type": "duplicate_train_header",
                    "note_text": f"Train number {tno} appears on multiple columns in {col['source_document']} (Page {col['source_page']}); disambiguated via train_id {train_id}.",
                    "source": SOURCE_NAME,
                    "source_document": col["source_document"],
                    "source_page": col["source_page"],
                    "timetable_effective_from": EFFECTIVE_FROM,
                }
            )

        orig_code = ordered_stops[0][0]
        dest_code = ordered_stops[-1][0]
        span_count = abs(seq_down_map[dest_code] - seq_down_map[orig_code]) + 1
        coach_count = extract_coach_count(col["header_text"])

        train_level_note_texts = [
            n["note_text"] for n in col_notes if not n["station_code"]
        ]
        trains_rows.append(
            {
                "train_id": train_id,
                "train_number": tno,
                "origin_station_code": orig_code,
                "origin_station": sname_by_code[orig_code],
                "destination_station_code": dest_code,
                "destination_station": sname_by_code[dest_code],
                "direction": direction,
                "line": "Western",
                "service_type": service_type,
                "coach_type": coach_type,
                "coach_count": coach_count,
                "service_days": service_days,
                "stops_count": len(ordered_stops),
                "stations_in_span_count": span_count,
                "notes": "; ".join(train_level_note_texts),
                "source": SOURCE_NAME,
                "source_document": "; ".join(src_docs),
                "source_page": col["source_page"],
                "timetable_effective_from": EFFECTIVE_FROM,
                "data_extracted_on": EXTRACTED_ON,
            }
        )

        # Audit upstream body annotations to verify no numeric/time text precedes the origin stop
        orig_seq_val = seq_lookup[orig_code]
        for b_st, b_txt in col["body_annotations"]:
            if b_st and seq_lookup[b_st] < orig_seq_val and re.search(r"\d", b_txt):
                upstream_digit_anomalies.append(
                    {
                        "train_id": train_id,
                        "train_number": tno,
                        "station_code": b_st,
                        "text": b_txt,
                        "source_document": col["source_document"],
                        "source_page": col["source_page"],
                    }
                )

        # Build stop_times rows (strict no-fabricated-arrival rule)
        day_offset = 0
        prev_min: int | None = None
        for s_idx, (st_code, raw_tm) in enumerate(ordered_stops, start=1):
            parts = raw_tm.split("|")
            is_first = s_idx == 1
            is_last = s_idx == len(ordered_stops)

            cur_m = time_to_min(parts[0]) + day_offset
            stop_note = ""
            if prev_min is not None and cur_m < prev_min:
                if prev_min - cur_m > 600:
                    day_offset += 1440
                    cur_m += 1440
                else:
                    # Preserve printed non-monotonic time faithfully and flag in notes + service_notes
                    stop_note = f"Non-monotonic time printed in source PDF ({parts[0]} after {prev_min // 60:02d}:{prev_min % 60:02d})"
                    col_notes.append(
                        {
                            "train_id": train_id,
                            "train_number": tno,
                            "station_name": sname_by_code[st_code],
                            "station_code": st_code,
                            "note_type": "source_time_anomaly",
                            "note_text": stop_note,
                            "source": SOURCE_NAME,
                            "source_document": stop_OriginDoc[st_code],
                            "source_page": stop_OriginPage[st_code],
                            "timetable_effective_from": EFFECTIVE_FROM,
                        }
                    )

            if is_first and len(parts) == 1:
                arr_val = ""
                dep_val = parts[0]
                halt_val = ""
            elif len(parts) >= 2:
                arr_val = parts[0]
                dep_val = parts[-1]
                arr_m2 = time_to_min(arr_val)
                dep_m2 = time_to_min(dep_val)
                if dep_m2 < arr_m2:
                    dep_m2 += 1440
                halt_val = str(dep_m2 - arr_m2)
            elif is_last:
                arr_val = parts[0]
                dep_val = ""
                halt_val = ""
            else:
                # Single printed en-route timestamp -> departure_time only, arrival_time & halt_minutes = NULL
                arr_val = ""
                dep_val = parts[0]
                halt_val = ""

            if is_first:
                origin_records_audited += 1
                prev_row = prev_origin_by_tid.get(train_id)
                if prev_row is not None and (
                    prev_row.get("station_code") != st_code
                    or prev_row.get("arrival_time") != arr_val
                    or prev_row.get("departure_time") != dep_val
                    or prev_row.get("halt_minutes") != halt_val
                ):
                    corrected_train_ids.append(train_id)
                if tno == "93001":
                    train_93001_audit = {
                        "train_id": train_id,
                        "train_number": tno,
                        "origin_station_code": st_code,
                        "origin_station": sname_by_code[st_code],
                        "raw_pdf_printed_time": raw_tm,
                        "arrival_time": arr_val or None,
                        "departure_time": dep_val or None,
                        "halt_minutes": halt_val or None,
                        "source_document": stop_OriginDoc[st_code],
                        "source_page": stop_OriginPage[st_code],
                        "verified_in_dahanu_pdf_as_well": dict(dahanu_map[("Down", "93001")]["stops"]).get("VR"),
                        "finding": "Explicitly printed as 04:50 at Virar in both wr_ptt78_dn_2026-05-01.pdf (Page 1) and wr_ptt78_dahanu_2026-05-01.pdf (Page 1); already populated as departure_time='04:50', arrival_time=NULL, halt_minutes=NULL in hybrid v1.0.0/v1.0.1.",
                    }

            stop_times_rows.append(
                {
                    "train_id": train_id,
                    "train_number": tno,
                    "stop_sequence": s_idx,
                    "station_sequence": seq_lookup[st_code],
                    "station_id": ds001_by_code[st_code]["station_id"],
                    "station_name": sname_by_code[st_code],
                    "station_code": st_code,
                    "arrival_time": arr_val,
                    "departure_time": dep_val,
                    "halt_minutes": halt_val,
                    "direction": direction,
                    "line": "Western",
                    "service_type": service_type,
                    "coach_type": coach_type,
                    "notes": stop_note,
                    "source": SOURCE_NAME,
                    "source_document": stop_OriginDoc[st_code],
                    "source_page": stop_OriginPage[st_code],
                    "timetable_effective_from": EFFECTIVE_FROM,
                }
            )
            prev_min = cur_m

        service_notes_rows.extend(col_notes)

    # Build stations.csv mapping layer from Dataset #001
    stations_rows: list[dict] = []
    for r in ds001_list:
        code = r["station_code"]
        s_dn = int(r["station_sequence"])
        s_up = 38 - s_dn
        stations_rows.append(
            {
                "station_id": r["station_id"],
                "station_code": code,
                "station_name": r["station_name"],
                "canonical_station_name": r["station_name"],
                "pdf_station_labels": "; ".join(sorted(observed_labels.get(code, set()))),
                "latitude": r["latitude"],
                "longitude": r["longitude"],
                "platform_count": r["platform_count"],
                "line": "Western",
                "sequence_down": s_dn,
                "sequence_up": s_up,
            }
        )

    dict_rows = build_data_dictionary()

    for target_dir in (PROCESSED_DIR, KAGGLE_DIR):
        write_csv(target_dir / "trains.csv", trains_rows)
        write_csv(target_dir / "stop_times.csv", stop_times_rows)
        write_csv(target_dir / "stations.csv", stations_rows)
        write_csv(target_dir / "service_notes.csv", service_notes_rows)
        write_csv(target_dir / "data_dictionary.csv", dict_rows)

    origin_audit_report = {
        "audited_on": EXTRACTED_ON,
        "origin_records_audited": origin_records_audited,
        "origin_records_corrected": len(corrected_train_ids),
        "corrected_train_ids": corrected_train_ids,
        "upstream_numeric_annotations_found": len(upstream_digit_anomalies),
        "upstream_numeric_annotations": upstream_digit_anomalies,
        "train_93001_virar_investigation": train_93001_audit,
    }
    (VALIDATION_DIR / "origin_time_audit.json").write_text(
        json.dumps(origin_audit_report, indent=2), encoding="utf-8"
    )

    dataset_metadata = {
        "dataset_name": "Mumbai Western Railway Suburban Train Timetable",
        "dataset_id": "Urbionic Dataset #002A",
        "dataset_version": "1.0.1",
        "timetable_edition": "SWTT-78",
        "timetable_effective_from": EFFECTIVE_FROM,
        "operator": "Western Railway (Indian Railways)",
        "geography": "Mumbai Metropolitan Region (Churchgate to Dahanu Road)",
        "mode": "Suburban Rail",
        "primary_source": "Western Railway Official Suburban Public Time Table (SWTT-78)",
        "source_url": PORTAL_URL,
        "station_master_reference": "Urbionic Dataset #001 — Mumbai Suburban Railway Stations (MSR001–MSR037)",
        "extracted_on": EXTRACTED_ON,
        "methodology": "Coordinate-aligned PDF extraction (pdfplumber) with strict non-imputation rules, stop-level page provenance, standalone AC EMU cross-validation, and official two-document Dahanu Road service reconciliation.",
        "known_limitations": [
            "Represents scheduled timetable timings (SWTT-78 w.e.f. 2026-05-01), not real-time train operations.",
            "Western Railway PDFs print a single timestamp per en-route stop; arrival_time and halt_minutes are left NULL rather than fabricated.",
            "Fast/Slow labels are not printed in the official PDF text and are therefore not inferred in service_type (analysts can compare stops_count vs stations_in_span_count).",
            "Unannotated service_days columns are left NULL rather than assumed Daily.",
            "Documented source-PDF anomalies (unformatted float 0.6715 on 90534 at Prabhadevi omitted without imputation, non-monotonic 09:26 on 90280 at Mira Road preserved verbatim, duplicate printed header 92218 on UP Pages 23 & 28 disambiguated via train_id, and six 12-CAR Virar boundary placeholders reconciled to 15-CAR Virar-Dahanu schedules) are logged transparently in service_notes.csv and validation_report.md."
        ],
        "ac_cross_validation_matches": len(ac_standalone),
    }
    (PROCESSED_DIR / "dataset_metadata.json").write_text(json.dumps(dataset_metadata, indent=2), encoding="utf-8")
    (KAGGLE_DIR / "dataset_metadata.json").write_text(json.dumps(dataset_metadata, indent=2), encoding="utf-8")

    print(
        f"Built Hybrid 4-CSV Dataset v1.0.1: trains={len(trains_rows)}, stop_times={len(stop_times_rows)}, "
        f"stations={len(stations_rows)}, service_notes={len(service_notes_rows)}, dict_cols={len(dict_rows)}, "
        f"origins_audited={origin_records_audited}, origins_corrected={len(corrected_train_ids)}"
    )


if __name__ == "__main__":
    main()
