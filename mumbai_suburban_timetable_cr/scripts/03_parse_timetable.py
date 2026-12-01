"""Modular, strict-provenance parser for Central Railway Mumbai Suburban Timetables (Dataset #002B).

Parses all 4 official Central Railway Mumbai Suburban corridors:
  1. Central Main Line (CSMT–Kalyan–Kasara/Karjat/Khopoli): cr_ptt_dn_main_2024-10-05.pdf & cr_ptt_up_main_2024-10-05.pdf
     + cross-validated with cr_ptt_ac_main_2025-04-16.pdf (80 AC services) & cr_ptt_main_15car_2026-08-15.pdf (15-car rakes)
  2. Harbour Line (CSMT/Vadala–Panvel/Goregaon): cr_ptt_dn_harbour_2026-05-01.pdf & cr_ptt_up_harbour_2026-05-01.pdf
     + cross-validated with cr_ptt_ac_harbour_2026-05-01.pdf (28 AC services)
     + stitches 18 Panvel<->Goregaon (98901–98918) through-services at Vadala Road with explicit arrival/departure/halt
     + deduplicates 74 Trans-Harbour TPL cross-reference columns (represented in full by Trans-Harbour PTT)
  3. Trans-Harbour Line (Thane–Vashi/Nerul/Panvel): cr_ptt_trans_harbour_2024-01-13.pdf (262 services)
  4. Port Line (Nerul/Belapur–Uran): cr_ptt_port_line_2025-12-15.pdf (50 services, including Targhar)

Produces the 4-table hybrid research model + data_dictionary.csv + dataset_metadata.json + origin_time_audit.json:
  1. `trains.csv`
  2. `stop_times.csv`
  3. `stations.csv`
  4. `service_notes.csv`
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
RAW_DIR = BASE_DIR / "data" / "raw" / "cr_official_2026"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
VALIDATION_DIR = BASE_DIR / "data" / "validation"
KAGGLE_DIR = BASE_DIR / "kaggle"

DS001_STATIONS = REPO_ROOT / "mumbai_suburban" / "data" / "processed" / "mumbai_suburban_stations.csv"
DS001_LINES = REPO_ROOT / "mumbai_suburban" / "data" / "processed" / "mumbai_suburban_station_lines.csv"

SOURCE_NAME = "Central Railway"
EXTRACTED_ON = "2026-12-01"
PORTAL_URL = "https://cr.indianrailways.gov.in/offerings/schemes-and-services/preview/1122"
ARCHIVE_PORTAL_URL = "https://oldcr.indianrailways.gov.in/view_section.jsp?lang=0&id=0,5,2360"

PDF_FILES = {
    "dn_main": ("cr_ptt_dn_main_2024-10-05.pdf", "2024-10-05"),
    "up_main": ("cr_ptt_up_main_2024-10-05.pdf", "2024-10-05"),
    "dn_harbour": ("cr_ptt_dn_harbour_2026-05-01.pdf", "2026-05-01"),
    "up_harbour": ("cr_ptt_up_harbour_2026-05-01.pdf", "2026-05-01"),
    "trans_harbour": ("cr_ptt_trans_harbour_2024-01-13.pdf", "2024-01-13"),
    "port_line": ("cr_ptt_port_line_2025-12-15.pdf", "2025-12-15"),
    "ac_main": ("cr_ptt_ac_main_2025-04-16.pdf", "2025-04-16"),
    "ac_harbour": ("cr_ptt_ac_harbour_2026-05-01.pdf", "2026-05-01"),
    "main_15car": ("cr_ptt_main_15car_2026-08-15.pdf", "2026-08-15"),
}

# Compact uppercase label (non-letters stripped) -> Dataset #001 CRIS station_code
PDF_STATION_TO_CODE: dict[str, str] = {
    # Central Main Line (51)
    "CSMT": "CSMT",
    "MUMBAICSMT": "CSMT",
    "MASJID": "MSD",
    "MSD": "MSD",
    "SANDHURSTROAD": "SNRD",
    "SNRD": "SNRD",
    "BYCULLA": "BY",
    "BY": "BY",
    "CHINCHPOKLI": "CHG",
    "CHG": "CHG",
    "CURREYROAD": "CRD",
    "CRD": "CRD",
    "PAREL": "PR",
    "PR": "PR",
    "DADAR": "DR",
    "DR": "DR",
    "MATUNGA": "MTN",
    "MTN": "MTN",
    "SION": "SION",
    "KURLA": "CLA",
    "CLA": "CLA",
    "VIDYAVIHAR": "VVH",
    "VVH": "VVH",
    "GHATKOPAR": "GC",
    "GC": "GC",
    "VIKHROLI": "VK",
    "VK": "VK",
    "KANJURMARG": "KJMG",
    "KJMG": "KJMG",
    "KJRD": "KJMG",
    "BHANDUP": "BND",
    "BND": "BND",
    "NAHUR": "NHU",
    "NHU": "NHU",
    "MULUND": "MLND",
    "MLND": "MLND",
    "THANE": "TNA",
    "TNA": "TNA",
    "KALVA": "KLVA",
    "KALWA": "KLVA",
    "KLVA": "KLVA",
    "MUMBRA": "MBQ",
    "MBQ": "MBQ",
    "DIVA": "DIVA",
    "DIWA": "DIVA",
    "KOPAR": "KOPR",
    "KOPR": "KOPR",
    "DOMBIVLI": "DI",
    "DI": "DI",
    "THAKURLI": "THK",
    "THK": "THK",
    "KALYAN": "KYN",
    "KYN": "KYN",
    "VITHALWADI": "VLDI",
    "VITTHALWADI": "VLDI",
    "VLDI": "VLDI",
    "ULHASNAGAR": "ULNR",
    "ULNR": "ULNR",
    "AMBERNATH": "ABH",
    "ABH": "ABH",
    "BADLAPUR": "BUD",
    "BUD": "BUD",
    "VANGANI": "VGI",
    "VGI": "VGI",
    "SHELU": "SHLU",
    "SHLU": "SHLU",
    "NERAL": "NRL",
    "NRL": "NRL",
    "BHIVPURIROAD": "BVS",
    "BVS": "BVS",
    "KARJAT": "KJT",
    "KJT": "KJT",
    "PALASDHARI": "PDI",
    "PALASDARI": "PDI",
    "PDI": "PDI",
    "KELAVLI": "KLY",
    "KLY": "KLY",
    "DOLAVLI": "DLV",
    "DLY": "DLV",
    "DLV": "DLV",
    "LOWJEE": "LWJ",
    "LWJ": "LWJ",
    "KHOPOLI": "KHPI",
    "KHPI": "KHPI",
    "SHAHAD": "SHAD",
    "SHAD": "SHAD",
    "AMBIVLI": "ABY",
    "ABY": "ABY",
    "TITWALA": "TLA",
    "TLA": "TLA",
    "KHADAVLI": "KDV",
    "KDV": "KDV",
    "VASIND": "VSD",
    "VSD": "VSD",
    "ASANGAON": "ASO",
    "ASO": "ASO",
    "ATGAON": "ATG",
    "ATG": "ATG",
    "THANSIT": "THS",
    "THS": "THS",
    "KHARDI": "KE",
    "KE": "KE",
    "UMBERMALI": "OMB",
    "UMBERMALLI": "OMB",
    "OMB": "OMB",
    "KASARA": "KSRA",
    "KSRA": "KSRA",
    # Harbour Line CR-exclusive (22)
    "DOCKYARDROAD": "DKRD",
    "DKRD": "DKRD",
    "REAYROAD": "RRD",
    "RRD": "RRD",
    "COTTONGREEN": "CTGN",
    "CTGN": "CTGN",
    "SEWRI": "SVE",
    "SVE": "SVE",
    "VADALAROAD": "VDLR",
    "WADALAROAD": "VDLR",
    "VDLR": "VDLR",
    "KINGSCIRCLE": "KCE",
    "KCE": "KCE",
    "GTBNAGAR": "GTBN",
    "GTBN": "GTBN",
    "CHUNABHATTI": "CHF",
    "CHF": "CHF",
    "TILAKNAGAR": "TKNG",
    "TKNG": "TKNG",
    "CHEMBUR": "CMBR",
    "CMBR": "CMBR",
    "GOVANDI": "GV",
    "GV": "GV",
    "MANKHURD": "MNKD",
    "MNKD": "MNKD",
    "VASHI": "VSH",
    "VSH": "VSH",
    "SANPADA": "SNCR",
    "SNPD": "SNCR",
    "SNCR": "SNCR",
    "JUINAGAR": "JNJ",
    "JNJ": "JNJ",
    "NERUL": "NEU",
    "NEU": "NEU",
    "SEAWOODSDARAVEKARAVE": "SWDK",
    "SEAWOODDARAVEKARAVE": "SWDK",
    "SWDV": "SWDK",
    "SWDK": "SWDK",
    "BELAPURCBD": "BEPR",
    "BELAPUR": "BEPR",
    "CBDBELAPUR": "BEPR",
    "BEPR": "BEPR",
    "KHARGHAR": "KHAG",
    "KHAG": "KHAG",
    "MANSAROVAR": "MANR",
    "MANR": "MANR",
    "KHANDESHWAR": "KNDS",
    "KNDS": "KNDS",
    "PANVEL": "PNVL",
    "PNVL": "PNVL",
    # Harbour Line shared Western corridor (9)
    "MAHIMJN": "MM",
    "MAHIM": "MM",
    "MM": "MM",
    "BANDRA": "BA",
    "BA": "BA",
    "KHARROAD": "KHAR",
    "KHAR": "KHAR",
    "SANTACRUZ": "STC",
    "STC": "STC",
    "VILEPARLE": "VLP",
    "VLP": "VLP",
    "ANDHERI": "ADH",
    "ADH": "ADH",
    "JOGESHWARI": "JOS",
    "JOS": "JOS",
    "RAMNAGAR": "RMAR",
    "RAMMANDIR": "RMAR",
    "RMAR": "RMAR",
    "GOREGAON": "GMN",
    "GMN": "GMN",
    # Trans-Harbour Line (6 exclusive)
    "DIGH": "DIGH",
    "DIGHAGAON": "DIGH",
    "AIRL": "AIRL",
    "AIROLI": "AIRL",
    "RABE": "RABE",
    "RABALE": "RABE",
    "GNSL": "GNSL",
    "GHANSOLI": "GNSL",
    "KPHN": "KPHN",
    "KOPARKHAIRANE": "KPHN",
    "TUH": "TUH",
    "TURBHE": "TUH",
    # Port Line (8 exclusive)
    "TARGHAR": "TRGR",
    "TRGR": "TRGR",
    "BAMANDONGRI": "BMDR",
    "BMDR": "BMDR",
    "KHARKOPAR": "KARP",
    "KARP": "KARP",
    "GAVHAN": "GAVN",
    "GAVN": "GAVN",
    "SHEMATIKHAR": "SEMK",
    "SEMK": "SEMK",
    "NHAVESHEVA": "NESA",
    "NHAVASHEVA": "NESA",
    "NESA": "NESA",
    "DRONAGIRI": "DRGI",
    "DRGI": "DRGI",
    "URAN": "URAN",
}

# Canonical physical station chains for computing exact stations_in_span_count along branches
MAIN_TRUNK = [
    "CSMT", "MSD", "SNRD", "BY", "CHG", "CRD", "PR", "DR", "MTN", "SION",
    "CLA", "VVH", "GC", "VK", "KJMG", "BND", "NHU", "MLND", "TNA", "KLVA",
    "MBQ", "DIVA", "KOPR", "DI", "THK", "KYN",
]
MAIN_KHOPOLI = MAIN_TRUNK + ["VLDI", "ULNR", "ABH", "BUD", "VGI", "SHLU", "NRL", "BVS", "KJT", "PDI", "KLY", "DLV", "LWJ", "KHPI"]
MAIN_KASARA = MAIN_TRUNK + ["SHAD", "ABY", "TLA", "KDV", "VSD", "ASO", "ATG", "THS", "KE", "OMB", "KSRA"]
HB_PANVEL = ["CSMT", "MSD", "SNRD", "DKRD", "RRD", "CTGN", "SVE", "VDLR", "GTBN", "CHF", "CLA", "TKNG", "CMBR", "GV", "MNKD", "VSH", "SNCR", "JNJ", "NEU", "SWDK", "BEPR", "KHAG", "MANR", "KNDS", "PNVL"]
HB_GOREGAON = ["CSMT", "MSD", "SNRD", "DKRD", "RRD", "CTGN", "SVE", "VDLR", "KCE", "MM", "BA", "KHAR", "STC", "VLP", "ADH", "JOS", "RMAR", "GMN"]
HB_BORIVALI = HB_GOREGAON + ["MDD", "KILE", "BVI"]
HB_PLGN = list(reversed(HB_PANVEL[7:])) + HB_GOREGAON[8:]  # PNVL..VDLR..GMN
THB_PANVEL = ["TNA", "DIGH", "AIRL", "RABE", "GNSL", "KPHN", "TUH", "SNCR", "JNJ", "NEU", "SWDK", "BEPR", "KHAG", "MANR", "KNDS", "PNVL"]
THB_VASHI = ["TNA", "DIGH", "AIRL", "RABE", "GNSL", "KPHN", "TUH", "SNCR", "VSH"]
PORT_NERUL = ["NEU", "SWDK", "TRGR", "BMDR", "KARP", "GAVN", "SEMK", "NESA", "DRGI", "URAN"]
PORT_BELAPUR = ["BEPR", "TRGR", "BMDR", "KARP", "GAVN", "SEMK", "NESA", "DRGI", "URAN"]

ALL_CHAINS = [
    MAIN_KHOPOLI,
    MAIN_KASARA,
    HB_PANVEL,
    HB_GOREGAON,
    HB_BORIVALI,
    HB_PLGN,
    THB_PANVEL,
    THB_VASHI,
    PORT_NERUL,
    PORT_BELAPUR,
]


def normalize_station_label(raw_label: str) -> str | None:
    if not raw_label:
        return None
    compact = re.sub(r"[^A-Z]", "", raw_label.upper())
    return PDF_STATION_TO_CODE.get(compact)


def parse_time_cell(raw_text: str) -> str | None:
    """Parse a raw PDF cell into strict 24-hour HH:MM, or None if blank/passing/annotation."""
    if raw_text is None:
        return None
    t = raw_text.replace("\n", " ").strip()
    if not t or t in ("…", "...", "--", "-", "—", ".", "`", "0"):
        return None
    if re.match(r"^0\.\d+$", t):
        return None
    m = re.match(r"^(\d{1,2}):(\d{2})(?::\d{2})?$", t)
    if m:
        hh, mm = int(m.group(1)), int(m.group(2))
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            return f"{hh:02d}:{mm:02d}"
    return None


def time_to_min(hhmm: str) -> int:
    h, m = map(int, hhmm.split(":"))
    return h * 60 + m


def compute_span_count(orig: str, dest: str, stop_codes: list[str]) -> int:
    """Compute physical stations_in_span_count along the matching corridor branch."""
    stop_set = set(stop_codes)
    best = None
    for chain in ALL_CHAINS:
        if orig in chain and dest in chain:
            i, j = chain.index(orig), chain.index(dest)
            lo, hi = min(i, j), max(i, j)
            seg = set(chain[lo : hi + 1])
            if stop_set.issubset(seg):
                return hi - lo + 1
            if best is None:
                best = hi - lo + 1
    return best if best is not None else len(stop_codes)


def extract_train_code_and_flags(header_text: str, train_no: str) -> tuple[str, dict]:
    """Extract official CR short train code (e.g. 'A 1', 'PL 5', 'TPL 1') and explicit printed flags."""
    clean = re.sub(r"\s+", " ", header_text.replace("\n", " ")).strip()
    rest = re.sub(rf"\b{re.escape(train_no)}\b", "", clean, count=1).strip()

    # Official CR symbols (from cr_abbreviations.pdf & AC PDFs):
    # XX = Not on Sat/Sun/Holiday; X = Not on Sun/Holiday; AC = Air Conditioned; # = Non-AC on Sat/Sun/Holiday;
    # $ = 3 coaches reserved for Ladies Only; 15 C / 15 CAR = 15-car rake
    tokens = rest.split()
    flags = {
        "is_ac": False,
        "has_hash": False,
        "has_x": False,
        "has_xx": False,
        "has_ladies_dollar": False,
        "coach_count": "",
    }
    code_tokens = []
    i = 0
    while i < len(tokens):
        tk = tokens[i]
        u = tk.upper()
        if u == "AC" or u == "AC#":
            flags["is_ac"] = True
            if "#" in u:
                flags["has_hash"] = True
        elif u == "#":
            flags["has_hash"] = True
        elif u == "XX":
            flags["has_xx"] = True
        elif u == "X":
            flags["has_x"] = True
        elif u == "$":
            flags["has_ladies_dollar"] = True
        elif u == "15" and i + 1 < len(tokens) and tokens[i + 1].upper() in ("C", "CAR"):
            flags["coach_count"] = "15"
            i += 1
        elif u in ("15C", "15CAR"):
            flags["coach_count"] = "15"
        elif u == "12" and i + 1 < len(tokens) and tokens[i + 1].upper() in ("C", "CAR"):
            flags["coach_count"] = "12"
            i += 1
        elif u == "0":
            pass
        else:
            # Strip trailing # or $ glued to token
            if tk.endswith("#"):
                flags["has_hash"] = True
                tk = tk[:-1]
            if tk.endswith("$"):
                flags["has_ladies_dollar"] = True
                tk = tk[:-1]
            if tk:
                code_tokens.append(tk)
        i += 1
    train_code = " ".join(code_tokens).strip()
    return train_code, flags


def split_merged_up_main_col(page, tbl, hdr_row_idx: int, col_idx: int, observed_labels: dict[str, set[str]]) -> list[dict]:
    """Split the single merged column on cr_ptt_up_main_2024-10-05.pdf Page 2 Col 11 (95802 & 97202) cleanly."""
    # Header cell has '95802 97202\nDL 4 DL 2\n15 C X' and data cells have '06:14 05:56' or '… 06:00'
    hdr_raw = (tbl[hdr_row_idx][col_idx] or "").replace("\n", " ").strip()
    tnos = re.findall(r"\b(9\d{4}[A-Z]?)\b", hdr_raw)
    if len(tnos) != 2:
        raise RuntimeError(f"Expected 2 train numbers in merged cell, got {tnos}")
    # Inspect words in page around these two train numbers to confirm exact left/right headers
    words = page.extract_words(x_tolerance=1.5, y_tolerance=2)
    w_t0 = [w for w in words if w["text"] == tnos[0]][0]
    w_t1 = [w for w in words if w["text"] == tnos[1]][0]
    mid_x = (w_t0["x1"] + w_t1["x0"]) / 2.0

    # Determine column bbox from adjacent columns or word bounds
    left_x = w_t0["x0"] - 8.0
    right_x = w_t1["x1"] + 8.0
    hdr_top = w_t0["top"] - 4.0
    # Find Kasara row top
    st_words = [w for w in words if w["x0"] < 80 and normalize_station_label(w["text"]) == "KSRA"]
    body_top = (st_words[0]["top"] - 4.0) if st_words else (w_t0["bottom"] + 24.0)

    h0_words = sorted([w for w in words if left_x <= w["x0"] < mid_x and hdr_top <= w["top"] < body_top], key=lambda w: (round(w["top"], 1), w["x0"]))
    h1_words = sorted([w for w in words if mid_x <= w["x0"] <= right_x and hdr_top <= w["top"] < body_top], key=lambda w: (round(w["top"], 1), w["x0"]))
    h0 = " ".join(w["text"] for w in h0_words)
    h1 = " ".join(w["text"] for w in h1_words)

    stops0: list[tuple[str, str]] = []
    stops1: list[tuple[str, str]] = []
    for row in tbl[hdr_row_idx + 1:]:
        raw_lbl = (row[0] or "").replace("\n", " ").strip()
        st_code = normalize_station_label(raw_lbl)
        if not st_code:
            continue
        observed_labels[st_code].add(raw_lbl)
        cell = (row[col_idx] or "").replace("\n", " ").strip()
        if not cell:
            continue
        parts = cell.split()
        if len(parts) == 2:
            t0 = parse_time_cell(parts[0])
            t1 = parse_time_cell(parts[1])
            if t0:
                stops0.append((st_code, t0))
            if t1:
                stops1.append((st_code, t1))
        elif len(parts) == 1:
            # Single token: resolve side via x-coordinate on page
            tm = parse_time_cell(parts[0])
            if tm:
                # Find matching word in this x-range
                cand = [w for w in words if left_x <= w["x0"] <= right_x and parse_time_cell(w["text"]) == tm]
                if cand and cand[0]["x0"] < mid_x:
                    stops0.append((st_code, tm))
                else:
                    stops1.append((st_code, tm))
    return [
        {"train_number": tnos[0], "header_text": h0, "stops": stops0, "body_annotations": [], "merged_split": True},
        {"train_number": tnos[1], "header_text": h1, "stops": stops1, "body_annotations": [], "merged_split": True},
    ]


def parse_standard_table_pdf(
    pdf_path: Path,
    corridor: str,
    effective_from: str,
    direction_mode: str,  # 'Down', 'Up', or 'auto_by_first_station'
    observed_labels: dict[str, set[str]],
) -> list[dict]:
    """Parse standard ruled-table Central Railway PDFs (Main, Harbour, Trans-Harbour, AC)."""
    doc_name = pdf_path.name
    records: list[dict] = []

    with pdfplumber.open(pdf_path) as pdf:
        for pi, page in enumerate(pdf.pages):
            p_num = pi + 1
            for tbl in page.extract_tables():
                if not tbl or len(tbl) < 3:
                    continue
                # Find all header row indices (Port Line has 2 stacked tables in 1 grid)
                hdr_indices = []
                for ri, row in enumerate(tbl):
                    matches = [c for c in row if c and re.search(r"\b9\d{4}[A-Z]?\b", c)]
                    if len(matches) >= 2:
                        hdr_indices.append(ri)
                if not hdr_indices:
                    continue

                for h_pos, hdr_idx in enumerate(hdr_indices):
                    end_row = hdr_indices[h_pos + 1] if h_pos + 1 < len(hdr_indices) else len(tbl)
                    hdr_row = tbl[hdr_idx]

                    st_col = 0
                    if not (hdr_row[0] or "").strip() and len(hdr_row) > 1 and (hdr_row[1] or "").strip():
                        st_col = 1

                    # Determine direction for this block
                    if direction_mode in ("Down", "Up"):
                        block_dir = direction_mode
                    else:
                        first_st = None
                        for r in tbl[hdr_idx + 1 : end_row]:
                            lbl = (r[st_col] or "").replace("\n", " ").strip()
                            code = normalize_station_label(lbl)
                            if code:
                                first_st = code
                                break
                        if first_st in ("CSMT", "TNA", "NEU", "BEPR"):
                            block_dir = "Down"
                        else:
                            block_dir = "Up"

                    for ci in range(st_col + 1, len(hdr_row)):
                        cell_hdr = (hdr_row[ci] or "").replace("\n", " ").strip()
                        tnos = re.findall(r"\b(9\d{4}[A-Z]?)\b", cell_hdr)
                        if not tnos:
                            continue
                        if len(tnos) > 1:
                            split_cols = split_merged_up_main_col(page, tbl, hdr_idx, ci, observed_labels)
                            for sc in split_cols:
                                records.append(
                                    {
                                        **sc,
                                        "corridor": corridor,
                                        "direction": block_dir,
                                        "source_document": doc_name,
                                        "source_page": p_num,
                                        "timetable_effective_from": effective_from,
                                    }
                                )
                            continue

                        tno = tnos[0]
                        stops: list[tuple[str, str]] = []
                        body_annots: list[tuple[str | None, str]] = []
                        pending_station_override: str | None = None
                        for r in tbl[hdr_idx + 1 : end_row]:
                            raw_lbl = (r[st_col] or "").replace("\n", " ").strip()
                            st_code = normalize_station_label(raw_lbl)
                            if not st_code:
                                continue
                            observed_labels[st_code].add(raw_lbl)
                            if ci >= len(r):
                                continue
                            raw_val = (r[ci] or "").replace("\n", " ").strip()
                            if raw_val.upper() == "BVI":
                                pending_station_override = "BVI"
                                observed_labels["BVI"].add("BVI")
                                body_annots.append(("BVI", f"Inline station override 'BVI' printed in {raw_lbl} row; following terminal time mapped to Borivali [BVI, MSR022] without fabricating intermediate stops."))
                                continue
                            tm = parse_time_cell(raw_val)
                            if tm:
                                target_code = pending_station_override or st_code
                                pending_station_override = None
                                stops.append((target_code, tm))
                            elif raw_val and raw_val not in ("…", "...", "--", "-", "—", ".", "`", "0"):
                                body_annots.append((st_code, raw_val))

                        records.append(
                            {
                                "train_number": tno,
                                "header_text": cell_hdr,
                                "stops": stops,
                                "body_annotations": body_annots,
                                "corridor": corridor,
                                "direction": block_dir,
                                "source_document": doc_name,
                                "source_page": p_num,
                                "timetable_effective_from": effective_from,
                                "merged_split": False,
                            }
                        )
    return records


def parse_15car_train_numbers(pdf_path: Path) -> set[str]:
    """Extract all 5-digit train numbers explicitly listed in the official 15-Car Main Line PTT."""
    found: set[str] = set()
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            for tbl in page.extract_tables():
                for row in tbl[:3]:
                    for cell in row:
                        if cell:
                            found.update(re.findall(r"\b(9\d{4}[A-Z]?)\b", cell))
    return found


def build_data_dictionary() -> list[dict]:
    return [
        # trains.csv
        {"column_name": "train_id", "dataset_file": "trains.csv", "data_type": "string", "description": "Unique dataset-level primary key for each scheduled Central Railway suburban service (CR_2026_<CORR>_<DIR>_NNNN)", "example": "CR_2026_ML_DN_0001", "nullable": "False", "source": "Generated primary key"},
        {"column_name": "train_number", "dataset_file": "trains.csv", "data_type": "string", "description": "Exact 5-digit (+ optional suffix) train number verbatim as printed in official Central Railway PTT PDF", "example": "96301", "nullable": "False", "source": "Central Railway Official PTT PDF"},
        {"column_name": "train_code", "dataset_file": "trains.csv", "data_type": "string", "description": "Official Central Railway short route/destination code printed below train number (e.g., A 1, PL 5, TPL 1, UBR 1)", "example": "A 1", "nullable": "True", "source": "Central Railway Official PTT PDF"},
        {"column_name": "corridor", "dataset_file": "trains.csv", "data_type": "string", "description": "Official Central Railway suburban corridor (Central Main, Harbour, Trans-Harbour, Port Line)", "example": "Central Main", "nullable": "False", "source": "Central Railway Official PTT PDF"},
        {"column_name": "direction", "dataset_file": "trains.csv", "data_type": "string", "description": "Travel direction (Down = outbound from CSMT/Thane/Nerul; Up = inbound toward CSMT/Thane/Nerul; Through = Panvel<->Goregaon reversing at Vadala Road)", "example": "Down", "nullable": "False", "source": "Central Railway Official PTT PDF"},
        {"column_name": "origin_station_id", "dataset_file": "trains.csv", "data_type": "string", "description": "Canonical Urbionic Mumbai Atlas station_id (Dataset #001) of first scheduled stop", "example": "MSR038", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "origin_station_code", "dataset_file": "trains.csv", "data_type": "string", "description": "Official CRIS station code of originating station", "example": "CSMT", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "origin_station", "dataset_file": "trains.csv", "data_type": "string", "description": "Canonical station name of originating station", "example": "Chhatrapati Shivaji Maharaj Terminus", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "destination_station_id", "dataset_file": "trains.csv", "data_type": "string", "description": "Canonical Urbionic Mumbai Atlas station_id (Dataset #001) of final scheduled stop", "example": "MSR077", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "destination_station_code", "dataset_file": "trains.csv", "data_type": "string", "description": "Official CRIS station code of terminating station", "example": "ABH", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "destination_station", "dataset_file": "trains.csv", "data_type": "string", "description": "Canonical station name of terminating station", "example": "Ambernath", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "service_type", "dataset_file": "trains.csv", "data_type": "string", "description": "Explicitly printed EMU service category (Suburban EMU or AC EMU; no inferred Fast/Slow)", "example": "Suburban EMU", "nullable": "False", "source": "Central Railway Official PTT PDF"},
        {"column_name": "coach_type", "dataset_file": "trains.csv", "data_type": "string", "description": "Explicit rolling stock air-conditioning class (Non-AC, AC, or AC (Mon-Fri) / Non-AC (Sat-Sun-Hol) for AC# services)", "example": "Non-AC", "nullable": "False", "source": "Central Railway Official PTT PDF"},
        {"column_name": "coach_count", "dataset_file": "trains.csv", "data_type": "integer", "description": "Explicitly printed coach formation (15 when marked 15 C or listed in official 15-Car PTT; NULL when unprinted)", "example": "15", "nullable": "True", "source": "Central Railway Official PTT PDF"},
        {"column_name": "service_days", "dataset_file": "trains.csv", "data_type": "string", "description": "Explicitly printed operating day restriction (X -> NOT ON SUN & HOLIDAY; XX -> NOT ON SAT, SUN & HOLIDAY; NULL when unannotated — never inferred as Daily)", "example": "NOT ON SUN & HOLIDAY", "nullable": "True", "source": "Central Railway Official PTT PDF"},
        {"column_name": "stops_count", "dataset_file": "trains.csv", "data_type": "integer", "description": "Factual count of scheduled passenger station stops emitted for this train_id in stop_times.csv", "example": "29", "nullable": "False", "source": "Counted from stop_times.csv"},
        {"column_name": "stations_in_span_count", "dataset_file": "trains.csv", "data_type": "integer", "description": "Total physical corridor stations between origin and destination inclusive (stops_count == stations_in_span_count indicates all-stop run without inferring Fast/Slow)", "example": "29", "nullable": "False", "source": "Derived from corridor topology"},
        {"column_name": "notes", "dataset_file": "trains.csv", "data_type": "string", "description": "Semicolon-separated verbatim operational annotations for this train", "example": "Ladies 3-coach reserve ($); NOT ON SUN & HOLIDAY (X)", "nullable": "True", "source": "Central Railway Official PTT PDF"},
        {"column_name": "source", "dataset_file": "trains.csv", "data_type": "string", "description": "Authoritative railway operator (Central Railway)", "example": "Central Railway", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "source_document", "dataset_file": "trains.csv", "data_type": "string", "description": "Exact raw official PDF filename(s) in data/raw/cr_official_2026/", "example": "cr_ptt_dn_main_2024-10-05.pdf", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "source_page", "dataset_file": "trains.csv", "data_type": "integer", "description": "1-based page number in primary source PDF", "example": "1", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "timetable_effective_from", "dataset_file": "trains.csv", "data_type": "date", "description": "Official effective date of the source corridor timetable (ISO-8601)", "example": "2024-10-05", "nullable": "False", "source": "Central Railway Official PTT PDF"},
        {"column_name": "data_extracted_on", "dataset_file": "trains.csv", "data_type": "date", "description": "Date pipeline extracted records from raw PDFs (ISO-8601)", "example": "2026-12-01", "nullable": "False", "source": "Provenance metadata"},

        # stop_times.csv
        {"column_name": "train_id", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Foreign key referencing trains.csv", "example": "CR_2026_ML_DN_0001", "nullable": "False", "source": "Generated key"},
        {"column_name": "train_number", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Official printed CR train number", "example": "96301", "nullable": "False", "source": "Central Railway Official PTT PDF"},
        {"column_name": "corridor", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Central Main, Harbour, Trans-Harbour, or Port Line", "example": "Central Main", "nullable": "False", "source": "Central Railway Official PTT PDF"},
        {"column_name": "stop_sequence", "dataset_file": "stop_times.csv", "data_type": "integer", "description": "1..K sequential stop order along this train's journey", "example": "1", "nullable": "False", "source": "Derived from timetable order"},
        {"column_name": "station_sequence", "dataset_file": "stop_times.csv", "data_type": "integer", "description": "1..K monotonic station order along this train's journey", "example": "1", "nullable": "False", "source": "Derived from corridor order"},
        {"column_name": "station_id", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Foreign key referencing stations.csv & Urbionic Dataset #001 (MSR011–MSR124)", "example": "MSR038", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "station_name", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Canonical station name from Dataset #001", "example": "Chhatrapati Shivaji Maharaj Terminus", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "station_code", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Official CRIS station code", "example": "CSMT", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "arrival_time", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Scheduled arrival HH:MM (populated at terminal stop or Vadala Road reversal on PLGN/GNPL through-trains; NULL otherwise)", "example": "01:30", "nullable": "True", "source": "Central Railway Official PTT PDF"},
        {"column_name": "departure_time", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Scheduled departure HH:MM (populated at origin and en-route stops; NULL at terminal stop)", "example": "00:02", "nullable": "True", "source": "Central Railway Official PTT PDF"},
        {"column_name": "halt_minutes", "dataset_file": "stop_times.csv", "data_type": "integer", "description": "Explicit dwell minutes when separate arrival and departure timestamps are printed (e.g., Vadala Road reversal); NULL otherwise", "example": "4", "nullable": "True", "source": "Central Railway Official PTT PDF"},
        {"column_name": "direction", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Down, Up, or Through", "example": "Down", "nullable": "False", "source": "Central Railway Official PTT PDF"},
        {"column_name": "service_type", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Explicit EMU service category from trains.csv", "example": "Suburban EMU", "nullable": "False", "source": "Central Railway Official PTT PDF"},
        {"column_name": "coach_type", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Explicit air-conditioning class from trains.csv", "example": "Non-AC", "nullable": "False", "source": "Central Railway Official PTT PDF"},
        {"column_name": "notes", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Stop-specific source anomaly note if applicable", "example": "", "nullable": "True", "source": "Validator / PDF audit"},
        {"column_name": "source", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Central Railway", "example": "Central Railway", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "source_document", "dataset_file": "stop_times.csv", "data_type": "string", "description": "Exact raw PDF filename from which this stop timestamp was extracted", "example": "cr_ptt_dn_main_2024-10-05.pdf", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "source_page", "dataset_file": "stop_times.csv", "data_type": "integer", "description": "Exact 1-based page number in source_document where this stop timestamp appears", "example": "1", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "timetable_effective_from", "dataset_file": "stop_times.csv", "data_type": "date", "description": "Official timetable effective date for this stop's source document", "example": "2024-10-05", "nullable": "False", "source": "Central Railway Official PTT PDF"},

        # stations.csv
        {"column_name": "station_id", "dataset_file": "stations.csv", "data_type": "string", "description": "Canonical non-overlapping Urbionic Atlas primary key from Dataset #001 (MSR038–MSR124 for CR corridors; MSR011–MSR019 for 9 shared WR/Harbour corridor stations)", "example": "MSR038", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "station_code", "dataset_file": "stations.csv", "data_type": "string", "description": "Official CRIS station code", "example": "CSMT", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "station_name", "dataset_file": "stations.csv", "data_type": "string", "description": "Canonical station name from Dataset #001", "example": "Chhatrapati Shivaji Maharaj Terminus", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "canonical_station_name", "dataset_file": "stations.csv", "data_type": "string", "description": "Standardized English station name", "example": "Chhatrapati Shivaji Maharaj Terminus", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "pdf_station_labels", "dataset_file": "stations.csv", "data_type": "string", "description": "Exact station label spellings observed in official CR PTT PDFs", "example": "CSMT; Mumbai CSMT", "nullable": "False", "source": "Central Railway Official PTT PDF"},
        {"column_name": "latitude", "dataset_file": "stations.csv", "data_type": "float", "description": "WGS84 decimal latitude from Dataset #001", "example": "18.939821", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "longitude", "dataset_file": "stations.csv", "data_type": "float", "description": "WGS84 decimal longitude from Dataset #001", "example": "72.835468", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "platform_count", "dataset_file": "stations.csv", "data_type": "integer", "description": "Active passenger platform count from Dataset #001", "example": "18", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "primary_corridor", "dataset_file": "stations.csv", "data_type": "string", "description": "Primary Dataset #001 corridor assignment for this physical station", "example": "Central", "nullable": "False", "source": "Urbionic Dataset #001"},
        {"column_name": "corridors_served", "dataset_file": "stations.csv", "data_type": "string", "description": "Semicolon-separated list of CR suburban corridors serving this station in Dataset #002B", "example": "Central Main; Harbour", "nullable": "False", "source": "Derived from stop_times.csv"},
        {"column_name": "is_interchange", "dataset_file": "stations.csv", "data_type": "boolean", "description": "True if this physical station serves multiple corridors or is shared with Western Railway", "example": "True", "nullable": "False", "source": "Derived from Dataset #001 + stop_times.csv"},
        {"column_name": "interchange_note", "dataset_file": "stations.csv", "data_type": "string", "description": "Explicit explanation of multi-corridor or WR/CR shared-station identity", "example": "Shared WR/CR Harbour corridor (canonical Dataset #001 ID preserved)", "nullable": "True", "source": "Atlas station-ID reconciliation"},

        # service_notes.csv
        {"column_name": "train_id", "dataset_file": "service_notes.csv", "data_type": "string", "description": "Foreign key referencing trains.csv", "example": "CR_2026_ML_DN_0001", "nullable": "False", "source": "Generated key"},
        {"column_name": "train_number", "dataset_file": "service_notes.csv", "data_type": "string", "description": "Official printed CR train number", "example": "96301", "nullable": "False", "source": "Central Railway Official PTT PDF"},
        {"column_name": "station_name", "dataset_file": "service_notes.csv", "data_type": "string", "description": "Station name if note applies to a specific stop; NULL for train-level notes", "example": "Vadala Road", "nullable": "True", "source": "Urbionic Dataset #001"},
        {"column_name": "station_code", "dataset_file": "service_notes.csv", "data_type": "string", "description": "CRIS station code if station-specific; NULL for train-level notes", "example": "VDLR", "nullable": "True", "source": "Urbionic Dataset #001"},
        {"column_name": "note_type", "dataset_file": "service_notes.csv", "data_type": "string", "description": "Structured category of the annotation, reconciliation, or source anomaly", "example": "service_days_restriction", "nullable": "False", "source": "Parser classification"},
        {"column_name": "note_text", "dataset_file": "service_notes.csv", "data_type": "string", "description": "Verbatim or minimally normalized annotation text from official CR PDF", "example": "NOT ON SUN & HOLIDAY (marked 'X')", "nullable": "False", "source": "Central Railway Official PTT PDF"},
        {"column_name": "source", "dataset_file": "service_notes.csv", "data_type": "string", "description": "Central Railway", "example": "Central Railway", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "source_document", "dataset_file": "service_notes.csv", "data_type": "string", "description": "Exact source PDF filename", "example": "cr_ptt_dn_main_2024-10-05.pdf", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "source_page", "dataset_file": "service_notes.csv", "data_type": "integer", "description": "1-based page number in source PDF", "example": "1", "nullable": "False", "source": "Provenance metadata"},
        {"column_name": "timetable_effective_from", "dataset_file": "service_notes.csv", "data_type": "date", "description": "Official timetable effective date of source_document", "example": "2024-10-05", "nullable": "False", "source": "Central Railway Official PTT PDF"},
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

    with DS001_STATIONS.open(encoding="utf-8") as f:
        ds001_rows = list(csv.DictReader(f))
    ds001_by_code = {r["station_code"]: r for r in ds001_rows}

    observed_labels: dict[str, set[str]] = defaultdict(set)

    # 1. Parse all 6 primary corridor PDFs
    dn_main = parse_standard_table_pdf(RAW_DIR / PDF_FILES["dn_main"][0], "Central Main", PDF_FILES["dn_main"][1], "Down", observed_labels)
    up_main = parse_standard_table_pdf(RAW_DIR / PDF_FILES["up_main"][0], "Central Main", PDF_FILES["up_main"][1], "Up", observed_labels)
    dn_hb = parse_standard_table_pdf(RAW_DIR / PDF_FILES["dn_harbour"][0], "Harbour", PDF_FILES["dn_harbour"][1], "Down", observed_labels)
    up_hb = parse_standard_table_pdf(RAW_DIR / PDF_FILES["up_harbour"][0], "Harbour", PDF_FILES["up_harbour"][1], "Up", observed_labels)
    thb_all = parse_standard_table_pdf(RAW_DIR / PDF_FILES["trans_harbour"][0], "Trans-Harbour", PDF_FILES["trans_harbour"][1], "auto_by_first_station", observed_labels)
    port_all = parse_standard_table_pdf(RAW_DIR / PDF_FILES["port_line"][0], "Port Line", PDF_FILES["port_line"][1], "auto_by_first_station", observed_labels)

    # 2. Parse AC & 15-Car supplement PDFs for cross-validation & enrichment
    ac_main_recs = parse_standard_table_pdf(RAW_DIR / PDF_FILES["ac_main"][0], "Central Main", PDF_FILES["ac_main"][1], "auto_by_first_station", observed_labels)
    ac_hb_recs = parse_standard_table_pdf(RAW_DIR / PDF_FILES["ac_harbour"][0], "Harbour", PDF_FILES["ac_harbour"][1], "auto_by_first_station", observed_labels)
    c15_main_tnos = parse_15car_train_numbers(RAW_DIR / PDF_FILES["main_15car"][0])

    ac_main_map = {r["train_number"]: r for r in ac_main_recs}
    ac_hb_map = {r["train_number"]: r for r in ac_hb_recs}
    thb_tnos = {r["train_number"] for r in thb_all}

    # 3. Deduplicate 74 Trans-Harbour TPL cross-reference columns from Harbour PDFs
    hb_thb_dedup_count = 0
    dn_hb_clean = []
    for r in dn_hb:
        if r["train_number"] in thb_tnos:
            hb_thb_dedup_count += 1
            continue
        dn_hb_clean.append(r)
    up_hb_clean = []
    for r in up_hb:
        if r["train_number"] in thb_tnos:
            hb_thb_dedup_count += 1
            continue
        up_hb_clean.append(r)

    # 4. Stitch 18 Panvel<->Goregaon (PLGN/GNPL, 98901–98918) through-services at Vadala Road
    dn_hb_by_tno = {r["train_number"]: r for r in dn_hb_clean}
    up_hb_by_tno = {r["train_number"]: r for r in up_hb_clean}
    shared_hb_tnos = sorted(set(dn_hb_by_tno) & set(up_hb_by_tno))

    stitched_hb: list[dict] = []
    for tno in shared_hb_tnos:
        leg_up = up_hb_by_tno[tno]
        leg_dn = dn_hb_by_tno[tno]
        # Leg 1 is always UP (into Vadala Road), Leg 2 is always DN (out of Vadala Road)
        combined_stops: list[tuple[str, str, str, int, str]] = []
        for st_c, tm in leg_up["stops"]:
            combined_stops.append((st_c, tm, leg_up["source_document"], leg_up["source_page"], leg_up["timetable_effective_from"]))
        for idx2, (st_c, tm) in enumerate(leg_dn["stops"]):
            if idx2 == 0 and combined_stops and combined_stops[-1][0] == st_c:
                # Dual arrival|departure at Vadala Road!
                prev_c, prev_tm, prev_doc, prev_pg, prev_eff = combined_stops[-1]
                combined_stops[-1] = (prev_c, f"{prev_tm}|{tm}", f"{prev_doc}; {leg_dn['source_document']}", prev_pg, prev_eff)
            else:
                combined_stops.append((st_c, tm, leg_dn["source_document"], leg_dn["source_page"], leg_dn["timetable_effective_from"]))
        stitched_hb.append(
            {
                "train_number": tno,
                "header_text": leg_up["header_text"],
                "stops_rich": combined_stops,
                "body_annotations": leg_up["body_annotations"] + leg_dn["body_annotations"],
                "corridor": "Harbour",
                "direction": "Through",
                "source_document": f"{leg_up['source_document']}; {leg_dn['source_document']}",
                "source_page": leg_up["source_page"],
                "timetable_effective_from": leg_up["timetable_effective_from"],
                "stitched_vadala": (leg_up["source_page"], leg_dn["source_page"]),
                "merged_split": False,
            }
        )

    dn_hb_final = [r for r in dn_hb_clean if r["train_number"] not in shared_hb_tnos]
    up_hb_final = [r for r in up_hb_clean if r["train_number"] not in shared_hb_tnos]

    all_records = dn_main + up_main + dn_hb_final + up_hb_final + stitched_hb + thb_all + port_all

    # 5. Emit 4 normalized CSV tables
    trains_rows: list[dict] = []
    stop_times_rows: list[dict] = []
    service_notes_rows: list[dict] = []

    counters: dict[tuple[str, str], int] = defaultdict(int)
    corr_prefix = {
        "Central Main": "ML",
        "Harbour": "HB",
        "Trans-Harbour": "THB",
        "Port Line": "PT",
    }
    dir_prefix = {"Down": "DN", "Up": "UP", "Through": "TH"}

    station_corridors: dict[str, set[str]] = defaultdict(set)
    origin_records_audited = 0
    ac_main_matched = 0
    ac_hb_matched = 0
    c15_matched = 0

    for rec in all_records:
        corr = rec["corridor"]
        direction = rec["direction"]
        tno = rec["train_number"]
        counters[(corr, direction)] += 1
        train_id = f"CR_2026_{corr_prefix[corr]}_{dir_prefix[direction]}_{counters[(corr, direction)]:04d}"

        if "stops_rich" in rec:
            stops_rich = rec["stops_rich"]
        else:
            stops_rich = [
                (st_c, tm, rec["source_document"], rec["source_page"], rec["timetable_effective_from"])
                for st_c, tm in rec["stops"]
            ]

        if not stops_rich:
            continue

        train_code, flags = extract_train_code_and_flags(rec["header_text"], tno)
        col_notes: list[dict] = []

        def add_note(st_code: str | None, note_type: str, note_text: str, src_doc: str = rec["source_document"], src_pg: int = rec["source_page"], eff: str = rec["timetable_effective_from"]) -> None:
            col_notes.append(
                {
                    "train_id": train_id,
                    "train_number": tno,
                    "station_name": ds001_by_code[st_code]["station_name"] if st_code else "",
                    "station_code": st_code or "",
                    "note_type": note_type,
                    "note_text": note_text,
                    "source": SOURCE_NAME,
                    "source_document": src_doc,
                    "source_page": src_pg,
                    "timetable_effective_from": eff,
                }
            )

        # Cross-validate AC Main (w.e.f. 2025-04-16) and AC Harbour (w.e.f. 2026-05-01)
        if corr == "Central Main" and tno in ac_main_map:
            ac_main_matched += 1
            _, ac_flags = extract_train_code_and_flags(ac_main_map[tno]["header_text"], tno)
            if not flags["is_ac"]:
                flags["is_ac"] = True
                add_note(
                    None,
                    "ac_upgrade_crossref",
                    f"Converted to AC EMU per official cr_ptt_ac_main_2025-04-16.pdf (Page {ac_main_map[tno]['source_page']}).",
                    src_doc=PDF_FILES["ac_main"][0],
                    src_pg=ac_main_map[tno]["source_page"],
                    eff=PDF_FILES["ac_main"][1],
                )
            if ac_flags["has_hash"]:
                flags["has_hash"] = True
        if corr == "Harbour" and tno in ac_hb_map:
            ac_hb_matched += 1
            flags["is_ac"] = True

        # Cross-validate 15-Car Main Line (w.e.f. 2026-08-15)
        if corr == "Central Main" and tno in c15_main_tnos:
            c15_matched += 1
            if not flags["coach_count"]:
                flags["coach_count"] = "15"
                add_note(
                    None,
                    "coach_count_15car_crossref",
                    "15 CAR formation per official cr_ptt_main_15car_2026-08-15.pdf (w.e.f. 2026-08-15).",
                    src_doc=PDF_FILES["main_15car"][0],
                    src_pg=1 if direction == "Down" else 2,
                    eff=PDF_FILES["main_15car"][1],
                )
        if flags["coach_count"]:
            add_note(None, "coach_count", f"{flags['coach_count']} CAR")

        if flags["is_ac"]:
            service_type = "AC EMU"
            add_note(None, "ac_designation", "AC EMU")
            if flags["has_hash"]:
                coach_type = "AC (Mon-Fri) / Non-AC (Sat-Sun-Hol)"
                add_note(None, "weekend_coach_substitution", "AC# — Runs as Non-AC on Saturday/Sunday/Nominated Holidays")
            else:
                coach_type = "AC"
        else:
            service_type = "Suburban EMU"
            coach_type = "Non-AC"

        if flags["has_xx"]:
            service_days = "NOT ON SAT, SUN & HOLIDAY"
            add_note(None, "service_days_restriction", "NOT ON SAT, SUN & HOLIDAY (marked 'XX')")
        elif flags["has_x"]:
            service_days = "NOT ON SUN & HOLIDAY"
            add_note(None, "service_days_restriction", "NOT ON SUN & HOLIDAY (marked 'X')")
        else:
            service_days = ""

        if flags["has_ladies_dollar"]:
            add_note(None, "ladies_coach_reservation", "3 coaches reserved for Ladies Only (marked '$')")

        if rec.get("merged_split"):
            add_note(None, "pdf_merged_column_split", "Separated cleanly from adjacent train column missing vertical PDF border on Up Main Line Page 2.")

        if "stitched_vadala" in rec:
            up_pg, dn_pg = rec["stitched_vadala"]
            add_note(
                "VDLR",
                "harbour_vadala_through_merge",
                f"Merged official Panvel<->Goregaon through-service across Up Harbour (P{up_pg}) and Down Harbour (P{dn_pg}) at Vadala Road reversal.",
            )

        for b_st, b_txt in rec["body_annotations"]:
            if "Ladies only" in b_txt:
                continue
            ntype = "source_table_layout_override" if b_txt.startswith("Inline station override") else "inline_pdf_annotation"
            add_note(b_st, ntype, b_txt)

        orig_code = stops_rich[0][0]
        dest_code = stops_rich[-1][0]
        stop_codes_only = [x[0] for x in stops_rich]
        span_count = compute_span_count(orig_code, dest_code, stop_codes_only)

        train_level_notes = [n["note_text"] for n in col_notes if not n["station_code"]]
        trains_rows.append(
            {
                "train_id": train_id,
                "train_number": tno,
                "train_code": train_code,
                "corridor": corr,
                "direction": direction,
                "origin_station_id": ds001_by_code[orig_code]["station_id"],
                "origin_station_code": orig_code,
                "origin_station": ds001_by_code[orig_code]["station_name"],
                "destination_station_id": ds001_by_code[dest_code]["station_id"],
                "destination_station_code": dest_code,
                "destination_station": ds001_by_code[dest_code]["station_name"],
                "service_type": service_type,
                "coach_type": coach_type,
                "coach_count": flags["coach_count"],
                "service_days": service_days,
                "stops_count": len(stops_rich),
                "stations_in_span_count": span_count,
                "notes": "; ".join(train_level_notes),
                "source": SOURCE_NAME,
                "source_document": rec["source_document"],
                "source_page": rec["source_page"],
                "timetable_effective_from": rec["timetable_effective_from"],
                "data_extracted_on": EXTRACTED_ON,
            }
        )

        # Emit stop_times rows (strict no-fabricated-arrival rule)
        day_offset = 0
        prev_min: int | None = None
        for s_idx, (st_code, raw_tm, s_doc, s_pg, s_eff) in enumerate(stops_rich, start=1):
            station_corridors[st_code].add(corr)
            parts = raw_tm.split("|")
            is_first = s_idx == 1
            is_last = s_idx == len(stops_rich)

            cur_m = time_to_min(parts[0]) + day_offset
            stop_note = ""
            if prev_min is not None and cur_m < prev_min:
                if prev_min - cur_m > 600:
                    day_offset += 1440
                    cur_m += 1440
                else:
                    stop_note = f"Non-monotonic time printed in source PDF ({parts[0]} after {prev_min // 60:02d}:{prev_min % 60:02d})"
                    add_note(st_code, "source_time_anomaly", stop_note, src_doc=s_doc.split(";")[0].strip(), src_pg=s_pg, eff=s_eff)

            if is_first and len(parts) == 1:
                arr_val = ""
                dep_val = parts[0]
                halt_val = ""
                origin_records_audited += 1
            elif len(parts) >= 2:
                arr_val = parts[0]
                dep_val = parts[-1]
                am2, dm2 = time_to_min(arr_val), time_to_min(dep_val)
                if dm2 < am2:
                    dm2 += 1440
                halt_val = str(dm2 - am2)
                if is_first:
                    origin_records_audited += 1
            elif is_last:
                arr_val = parts[0]
                dep_val = ""
                halt_val = ""
            else:
                arr_val = ""
                dep_val = parts[0]
                halt_val = ""

            stop_times_rows.append(
                {
                    "train_id": train_id,
                    "train_number": tno,
                    "corridor": corr,
                    "stop_sequence": s_idx,
                    "station_sequence": s_idx,
                    "station_id": ds001_by_code[st_code]["station_id"],
                    "station_name": ds001_by_code[st_code]["station_name"],
                    "station_code": st_code,
                    "arrival_time": arr_val,
                    "departure_time": dep_val,
                    "halt_minutes": halt_val,
                    "direction": direction,
                    "service_type": service_type,
                    "coach_type": coach_type,
                    "notes": stop_note,
                    "source": SOURCE_NAME,
                    "source_document": s_doc.split(";")[0].strip(),
                    "source_page": s_pg,
                    "timetable_effective_from": s_eff,
                }
            )
            prev_min = cur_m

        service_notes_rows.extend(col_notes)

    # 6. Build stations.csv covering all physical stations served by CR suburban services
    served_codes = sorted(station_corridors.keys(), key=lambda c: ds001_by_code[c]["station_id"])
    stations_rows: list[dict] = []
    for code in served_codes:
        r = ds001_by_code[code]
        corrs = sorted(station_corridors[code])
        is_wr_shared = r["line"] == "Western"
        is_interchange = len(corrs) > 1 or is_wr_shared or code in ("DR", "KYN", "DIVA", "PNVL", "TNA", "VDLR", "CLA", "CSMT")
        if is_wr_shared:
            inote = "Shared Western/Harbour corridor physical station (canonical Dataset #001 ID preserved; not duplicated)"
        elif len(corrs) > 1:
            inote = f"Multi-corridor Central Railway interchange ({' / '.join(corrs)})"
        elif code == "DR":
            inote = "Central Main / Western Railway pedestrian interchange (Dadar Central <-> Dadar Western)"
        else:
            inote = ""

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
                "primary_corridor": r["line"],
                "corridors_served": "; ".join(corrs),
                "is_interchange": str(is_interchange),
                "interchange_note": inote,
            }
        )

    dict_rows = build_data_dictionary()

    for target_dir in (PROCESSED_DIR, KAGGLE_DIR):
        write_csv(target_dir / "trains.csv", trains_rows)
        write_csv(target_dir / "stop_times.csv", stop_times_rows)
        write_csv(target_dir / "stations.csv", stations_rows)
        write_csv(target_dir / "service_notes.csv", service_notes_rows)
        write_csv(target_dir / "data_dictionary.csv", dict_rows)

    reconciliation = {
        "extracted_on": EXTRACTED_ON,
        "origin_records_audited": origin_records_audited,
        "harbour_thb_crossref_columns_deduplicated": hb_thb_dedup_count,
        "harbour_vadala_through_services_stitched": len(stitched_hb),
        "ac_main_crossref_matched": f"{ac_main_matched}/{len(ac_main_map)}",
        "ac_harbour_crossref_matched": f"{ac_hb_matched}/{len(ac_hb_map)}",
        "main_15car_crossref_matched": f"{c15_matched}/{len(c15_main_tnos)}",
        "up_main_merged_columns_split": 1,
    }
    (VALIDATION_DIR / "source_reconciliation.json").write_text(json.dumps(reconciliation, indent=2), encoding="utf-8")

    dataset_metadata = {
        "dataset_name": "Mumbai Central Railway Suburban Train Timetable",
        "dataset_id": "Urbionic Dataset #002B",
        "dataset_version": "1.0.0",
        "operator": "Central Railway (Indian Railways — Mumbai Division)",
        "geography": "Mumbai Metropolitan Region (Central Main, Harbour, Trans-Harbour, Port Line)",
        "mode": "Suburban Rail",
        "primary_source": "Central Railway Official Mumbai Suburban Public Time Tables (Main Line ML'24, Harbour Revised 2026-05-01, Trans-Harbour 2024-01-13, Port Line 2025-12-15)",
        "source_portal_url": PORTAL_URL,
        "source_archive_portal_url": ARCHIVE_PORTAL_URL,
        "station_master_reference": "Urbionic Dataset #001 — Mumbai Suburban Railway Stations (canonical non-overlapping MSR038–MSR124 for CR corridors + MSR011–MSR019 for 9 shared WR/Harbour physical stations)",
        "extracted_on": EXTRACTED_ON,
        "corridor_effective_dates": {
            "Central Main": "2024-10-05",
            "Central Main AC Supplement": "2025-04-16",
            "Central Main 15-Car Supplement": "2026-08-15",
            "Harbour": "2026-05-01",
            "Harbour AC Supplement": "2026-05-01",
            "Trans-Harbour": "2024-01-13",
            "Port Line": "2025-12-15",
        },
        "reconciliation_summary": reconciliation,
        "known_limitations": [
            "Represents scheduled public timetable timings across official Central Railway corridor PDFs, not real-time operations.",
            "Different Central Railway corridors carry distinct official effective dates as published on Central Railway's Mumbai Suburban portal (recorded per row in timetable_effective_from).",
            "Single printed en-route timestamps populate departure_time only; arrival_time and halt_minutes are left NULL unless separate arrival and departure timestamps are explicitly printed (such as Vadala Road reversal on Panvel<->Goregaon through-services).",
            "Fast/Slow labels are not inferred in service_type (analysts can compare stops_count vs stations_in_span_count).",
            "Unannotated service_days values are left NULL rather than assumed Daily.",
        ],
    }
    (PROCESSED_DIR / "dataset_metadata.json").write_text(json.dumps(dataset_metadata, indent=2), encoding="utf-8")
    (KAGGLE_DIR / "dataset_metadata.json").write_text(json.dumps(dataset_metadata, indent=2), encoding="utf-8")

    print(
        f"Built Dataset #002B v1.0.0: trains={len(trains_rows)}, stop_times={len(stop_times_rows)}, "
        f"stations={len(stations_rows)}, service_notes={len(service_notes_rows)}, dict_cols={len(dict_rows)}"
    )
    print("Reconciliation:", reconciliation)


if __name__ == "__main__":
    main()
