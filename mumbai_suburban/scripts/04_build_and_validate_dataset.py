"""Build and validate Urbionic Dataset #001 — Mumbai Suburban Railway Stations.

Outputs (written to both `data/processed/` and `kaggle/`):
  1. `mumbai_suburban_stations.csv` (133 unique stations across all 6 corridors)
  2. `mumbai_suburban_station_lines.csv` (ordered station sequence per corridor/branch)
  3. `data/processed/validation_report.json` (automated QA & geospatial checks)
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import re

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"
INTERIM_DIR = BASE_DIR / "data" / "interim"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
KAGGLE_DIR = BASE_DIR / "kaggle"

VERIFIED_DATE = "2026-11-29"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


# Verified passenger platform counts across all 133 stations
# Cross-checked against OSM `railway=platform` geometries, Wikipedia Infoboxes, and WR/CR / PIB releases.
# Convention: Active passenger platforms within the railway station complex (e.g. Dadar WR=7, Dadar CR=7;
# CSMT=18 [7 suburban + 11 mainline]; Mumbai Central=9 [4 suburban + 5 mainline]; Mankhurd=2 active [2 retired];
# Digha Gaon=2 active [2 future/uncommissioned]).
VERIFIED_PLATFORMS: dict[str, tuple[int, str, str]] = {
    # Western Line (37)
    "WR_CCG": (4, "OSM Platform Geometry + Wikipedia Infobox (WR Verified)", "High"),
    "WR_MEL": (4, "OSM Platform Geometry + Wikipedia Infobox (WR Verified)", "High"),
    "WR_CYR": (4, "OSM Platform Geometry + Wikipedia Infobox (WR Verified)", "High"),
    "WR_GTR": (4, "OSM Platform Geometry + Wikipedia Infobox (WR Verified)", "High"),
    "WR_MMCT": (9, "OSM Platform Geometry + Wikipedia Infobox (4 suburban + 5 mainline)", "High"),
    "WR_MX": (3, "WR Suburban Layout + Secondary Rail References (OSM maps 2 island/side ways)", "High"),
    "WR_PL": (3, "OSM Platform Geometry + Wikipedia Infobox (WR Verified)", "High"),
    "WR_PBHD": (2, "OSM Platform Geometry + Wikipedia Infobox (WR Verified)", "High"),
    "WR_DDR": (7, "OSM Platform Geometry + WR/CR 2024 Renumbering Release (Platforms 1-7)", "High"),
    "WR_MRU": (2, "Wikipedia Infobox + WR Suburban Corridor Layout", "High"),
    "WR_MM": (6, "OSM Platform Geometry + Wikipedia Infobox (4 Western + 2 Harbour)", "High"),
    "WR_BA": (7, "OSM Platform Geometry + Wikipedia Infobox (5 Western + 2 Harbour)", "High"),
    "WR_KHAR": (6, "OSM Platform Geometry + Wikipedia Infobox (WR/Harbour Verified)", "High"),
    "WR_STC": (6, "OSM Platform Geometry + Wikipedia Infobox (WR/Harbour Verified)", "High"),
    "WR_VLP": (6, "Wikipedia Infobox + WR/Harbour Corridor Layout", "High"),
    "WR_ADH": (9, "OSM Platform Geometry + Wikipedia Infobox (WR/Harbour/Mainline)", "High"),
    "WR_JOS": (6, "OSM Platform Geometry + Wikipedia Infobox + PIB Capacity Release", "High"),
    "WR_RMAR": (4, "Wikipedia Infobox + WR/Harbour Commissioned Layout", "High"),
    "WR_GMN": (7, "OSM Platform Geometry + Wikipedia Infobox (5 Western + 2 Harbour)", "High"),
    "WR_MDD": (4, "WR Suburban Corridor Layout + Secondary Rail References", "High"),
    "WR_KILE": (4, "Wikipedia Infobox + WR Quadruple Corridor Layout", "High"),
    "WR_BVI": (10, "OSM Platform Geometry + Wikipedia Infobox (WR Verified)", "High"),
    "WR_DIC": (4, "OSM Platform Geometry + Wikipedia Infobox (WR Verified)", "High"),
    "WR_MIRA": (4, "OSM Platform Geometry + Wikipedia Infobox (WR Verified)", "High"),
    "WR_BYR": (6, "OSM Platform Geometry + Wikipedia Infobox (WR Verified)", "High"),
    "WR_NIG": (4, "OSM Platform Geometry (Refs 1-4; WR Quadruple Corridor)", "High"),
    "WR_BSR": (7, "OSM Platform Geometry + Wikipedia Infobox + PIB Release", "High"),
    "WR_NSP": (4, "Wikipedia Infobox + WR Quadruple Corridor Layout", "High"),
    "WR_VR": (8, "Wikipedia Infobox + WR Suburban Terminus Layout", "High"),
    "WR_VTN": (2, "OSM Platform Geometry + WR Dahanu Section Layout", "High"),
    "WR_SAH": (2, "Wikipedia Infobox + WR Dahanu Section Layout", "High"),
    "WR_KLV": (3, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "WR_PLG": (3, "OSM Platform Geometry + Wikipedia Infobox (WR Verified)", "High"),
    "WR_UOI": (2, "OSM Platform Geometry + WR Dahanu Section Layout", "High"),
    "WR_BOR": (3, "Wikipedia Infobox + WR Dahanu Section Layout", "High"),
    "WR_VGN": (3, "OSM Platform Geometry + Wikipedia Infobox (WR Verified)", "High"),
    "WR_DRD": (5, "Wikipedia Infobox + WR Suburban Terminus Layout", "High"),

    # Central Main Line: CSMT -> Kalyan (26)
    "CR_CSMT": (18, "OSM Platform Geometry + Wikidata + CR Official (7 suburban + 11 mainline)", "High"),
    "CR_MSD": (4, "OSM Platform Geometry + Wikipedia Infobox (2 Central + 2 Harbour)", "High"),
    "CR_SNRD": (4, "OSM Platform Geometry + Wikipedia Infobox (2 Ground CR + 2 Elevated Harbour)", "High"),
    "CR_BY": (4, "OSM Platform Geometry + CR Quadruple Corridor Layout", "High"),
    "CR_CHG": (2, "OSM Platform Geometry (Slow-line only station, Refs 1-2)", "High"),
    "CR_CRD": (2, "OSM Platform Geometry + Wikipedia Infobox (Slow-line only, Refs 1-2)", "High"),
    "CR_PR": (5, "OSM Platform Geometry + Wikipedia Infobox + PIB Parel Terminus Release", "High"),
    "CR_DR": (7, "OSM Platform Geometry + CR 2024 Renumbering Release (Platforms 8-14)", "High"),
    "CR_MTN": (4, "OSM Platform Geometry (Refs 1-4; CR Fast/Slow Corridor)", "High"),
    "CR_SION": (4, "OSM Platform Geometry + CR Fast/Slow Corridor Layout", "High"),
    "CR_CLA": (8, "OSM Platform Geometry + Wikipedia Infobox (6 Central + 2 Harbour)", "High"),
    "CR_VVH": (2, "OSM Platform Geometry + Wikidata + Wikipedia Infobox (Slow-line only)", "High"),
    "CR_GC": (4, "OSM Platform Geometry + Wikipedia Infobox (CR Verified)", "High"),
    "CR_VK": (4, "OSM Platform Geometry + Wikipedia Infobox (CR Verified)", "High"),
    "CR_KJMG": (2, "OSM Platform Geometry + Wikipedia Infobox (Refs 1-2)", "High"),
    "CR_BND": (4, "OSM Platform Geometry + Wikipedia Infobox (CR Verified)", "High"),
    "CR_NHU": (2, "OSM Platform Geometry + Wikipedia Infobox (Slow-line only, Refs 1-2)", "High"),
    "CR_MLND": (4, "OSM Platform Geometry + Wikipedia Infobox (CR Verified)", "High"),
    "CR_TNA": (10, "OSM Platform Geometry + Wikipedia Infobox (8 Main/Suburban + 2 Trans-Harbour)", "High"),
    "CR_KLVA": (4, "OSM Platform Geometry + Wikipedia Infobox (Thane-Diva 5th/6th Line Upgrade)", "High"),
    "CR_MBQ": (4, "Wikipedia Infobox + CR Thane-Diva 5th/6th Line Upgrade", "High"),
    "CR_DIVA": (8, "OSM Platform Geometry + Wikipedia Infobox (CR 5th/6th Line + Vasai-Panvel)", "High"),
    "CR_KOPR": (4, "OSM Platform Geometry + Wikipedia (2 Lower Central + 2 Upper Vasai-Panvel)", "High"),
    "CR_DI": (5, "OSM Platform Geometry + Wikipedia Infobox (Platforms 1A, 1, 2, 3, 4, 5 -> 5 faces/tracks)", "High"),
    "CR_THK": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_KYN": (8, "OSM Platform Geometry + Wikipedia Infobox + PIB Kalyan Remodelling Note", "High"),

    # Central NE Branch: Kalyan -> Kasara (11)
    "CR_SHAD": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_ABY": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_TLA": (3, "OSM Platform Geometry + Wikipedia Infobox (CR Verified)", "High"),
    "CR_KDV": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_VSD": (2, "OSM Platform Geometry + CR Kasara Corridor Layout", "High"),
    "CR_ASO": (2, "OSM Platform Geometry + CR Kasara Corridor Layout", "High"),
    "CR_ATG": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_THS": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_KE": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_OMB": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_KSRA": (4, "OSM Platform Geometry + Wikipedia Infobox (CR Verified)", "High"),

    # Central SE Branch: Kalyan -> Khopoli (14)
    "CR_VLDI": (2, "OSM Platform Geometry + CR Karjat Corridor Layout", "High"),
    "CR_ULNR": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_ABH": (3, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_BUD": (3, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_VGI": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_SHLU": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_NRL": (3, "OSM Platform Geometry + CR Layout (2 Broad Gauge + 1 Narrow Gauge Matheran)", "High"),
    "CR_BVS": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_KJT": (4, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_PDI": (2, "OSM Platform Geometry + CR Khopoli Branch Layout", "High"),
    "CR_KLY": (1, "OSM Platform Geometry + Wikipedia Infobox (Single-line halt)", "High"),
    "CR_DLV": (1, "OSM Platform Geometry + Wikipedia Infobox (Single-line halt)", "High"),
    "CR_LWJ": (1, "Wikipedia Infobox (Single-line halt on Karjat-Khopoli section)", "High"),
    "CR_KHPI": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),

    # Harbour Unique Stations (22)
    "CR_DKRD": (2, "Harbour Double-Line Layout + Secondary Rail References", "High"),
    "CR_RRD": (2, "OSM Platform Geometry + Harbour Double-Line Layout", "High"),
    "CR_CTGN": (2, "Wikipedia Infobox + Harbour Double-Line Layout", "High"),
    "CR_SVE": (2, "Harbour Double-Line Layout + Secondary Rail References", "High"),
    "CR_VDLR": (4, "OSM Platform Geometry + Wikipedia Infobox (Harbour Junction)", "High"),
    "CR_KCE": (2, "OSM Platform Geometry + Harbour Double-Line Layout", "High"),
    "CR_GTBN": (2, "Wikipedia Infobox + Harbour Double-Line Layout", "High"),
    "CR_CHF": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_TKNG": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_CMBR": (2, "Wikipedia Infobox + Harbour Double-Line Layout", "High"),
    "CR_GV": (2, "Wikipedia Infobox + Harbour Double-Line Layout", "High"),
    "CR_MNKD": (2, "Wikipedia Infobox (2 active Harbour platforms; 2 older terminus platforms retired)", "High"),
    "CR_VSH": (4, "OSM Platform Tags & Geometry + Wikipedia Infobox (CIDCO/CR Verified)", "High"),
    "CR_SNCR": (4, "OSM Platform Tags & Geometry + Wikipedia Infobox", "High"),
    "CR_JNJ": (6, "OSM Platform Tags & Geometry (platforms=6; Refs 1-6 across Harbour/Trans-Harbour)", "High"),
    "CR_NEU": (6, "OSM Platform Tags & Geometry + Wikipedia Infobox (Harbour/Trans-Harbour/Uran)", "High"),
    "CR_SWDV": (4, "OSM Platform Tags & Geometry + Wikipedia Infobox", "High"),
    "CR_BEPR": (4, "OSM Platform Tags & Geometry + Wikipedia Infobox", "High"),
    "CR_KHAG": (4, "OSM Platform Tags & Geometry + Wikipedia Infobox", "High"),
    "CR_MANR": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_KNDS": (2, "OSM Platform Geometry + Wikipedia Infobox", "High"),
    "CR_PNVL": (7, "Wikipedia Infobox (4 Suburban + 3 Mainline/MEMU Platforms)", "High"),

    # Trans-Harbour Unique Stations (6)
    "CR_DGHA": (2, "Wikipedia Infobox + CR Jan 2024 Commissioning Release (2 active; 2 future)", "High"),
    "CR_AIRL": (2, "OSM Platform Tags & Geometry + Wikipedia Infobox", "High"),
    "CR_RABE": (2, "OSM Platform Tags & Geometry + Wikipedia Infobox", "High"),
    "CR_GNSL": (2, "OSM Platform Tags & Geometry + Wikipedia Infobox", "High"),
    "CR_KPHN": (2, "OSM Platform Tags & Geometry + Wikipedia Infobox", "High"),
    "CR_TUH": (4, "OSM Platform Tags & Geometry + Wikipedia Infobox", "High"),

    # Nerul-Uran (Port Line) Unique Stations (8)
    "CR_TRGR": (2, "OSM Platform Geometry + Wikipedia Infobox + CR Commissioning Release", "High"),
    "CR_BMDR": (2, "OSM Platform Tags & Geometry + Wikipedia Infobox", "High"),
    "CR_KARP": (2, "OSM Platform Tags & Geometry + Wikipedia Infobox", "High"),
    "CR_GAVAN": (2, "CR Nerul-Uran Commissioning Release + CIDCO Station Design (Double-discharge)", "Medium"),
    "CR_SEMK": (2, "Wikipedia Infobox + CR Nerul-Uran Commissioning Release", "High"),
    "CR_NHVSV": (2, "Wikipedia Infobox + CR Nerul-Uran Commissioning Release", "High"),
    "CR_DRNGR": (2, "Wikipedia Infobox + CR Nerul-Uran Commissioning Release", "High"),
    "CR_URAN": (2, "Wikipedia Infobox + CR Nerul-Uran Commissioning Release", "High"),

    # Vasai Road - Diva - Panvel Unique Stations (9)
    "CR_JCNR": (2, "CR Vasai-Diva Double-Line Layout + Secondary Rail References", "High"),
    "CR_KARD": (3, "Wikipedia Infobox + CR Vasai-Diva Section", "Medium"),
    "CR_KHBV": (4, "Wikipedia Infobox + CR Vasai-Diva Section", "Medium"),
    "CR_BIRD": (5, "Wikipedia Infobox + CR Bhiwandi Terminus/Crossing Layout", "High"),
    "CR_DTVL": (3, "Wikipedia Infobox + CR Diva-Panvel Section", "Medium"),
    "CR_NIIJ": (2, "Wikipedia Infobox + CR Diva-Panvel Section", "High"),
    "CR_TPND": (2, "Wikipedia Infobox + CR Diva-Panvel Section", "High"),
    "CR_NVRD": (3, "Wikipedia Infobox + CR Diva-Panvel Section", "Medium"),
    "CR_KLMC": (2, "Wikipedia Infobox + CR Diva-Panvel Section", "High"),
}

# Corrected official CRIS / Indian Railways station codes (where raw audit used pre-commissioning codes)
CODE_OVERRIDES = {
    "CR_DGHA": "DIGH",
    "CR_GAVAN": "GAVN",
    "CR_NHVSV": "NESA",
    "CR_DRNGR": "DRGI",
    "CR_SWDV": "SWDK",
}

NAME_OVERRIDES = {
    "CR_SWDV": "Seawoods-Darave-Karave",
}

# Ordered corridor & branch sequences (using internal `sid` keys)
CORRIDOR_BRANCHES: list[tuple[str, str, list[str]]] = [
    (
        "Western",
        "Churchgate - Dahanu Road",
        [
            "WR_CCG", "WR_MEL", "WR_CYR", "WR_GTR", "WR_MMCT", "WR_MX", "WR_PL", "WR_PBHD",
            "WR_DDR", "WR_MRU", "WR_MM", "WR_BA", "WR_KHAR", "WR_STC", "WR_VLP", "WR_ADH",
            "WR_JOS", "WR_RMAR", "WR_GMN", "WR_MDD", "WR_KILE", "WR_BVI", "WR_DIC", "WR_MIRA",
            "WR_BYR", "WR_NIG", "WR_BSR", "WR_NSP", "WR_VR", "WR_VTN", "WR_SAH", "WR_KLV",
            "WR_PLG", "WR_UOI", "WR_BOR", "WR_VGN", "WR_DRD",
        ],
    ),
    (
        "Central",
        "CSMT - Kasara",
        [
            "CR_CSMT", "CR_MSD", "CR_SNRD", "CR_BY", "CR_CHG", "CR_CRD", "CR_PR", "CR_DR",
            "CR_MTN", "CR_SION", "CR_CLA", "CR_VVH", "CR_GC", "CR_VK", "CR_KJMG", "CR_BND",
            "CR_NHU", "CR_MLND", "CR_TNA", "CR_KLVA", "CR_MBQ", "CR_DIVA", "CR_KOPR", "CR_DI",
            "CR_THK", "CR_KYN", "CR_SHAD", "CR_ABY", "CR_TLA", "CR_KDV", "CR_VSD", "CR_ASO",
            "CR_ATG", "CR_THS", "CR_KE", "CR_OMB", "CR_KSRA",
        ],
    ),
    (
        "Central",
        "CSMT - Khopoli",
        [
            "CR_CSMT", "CR_MSD", "CR_SNRD", "CR_BY", "CR_CHG", "CR_CRD", "CR_PR", "CR_DR",
            "CR_MTN", "CR_SION", "CR_CLA", "CR_VVH", "CR_GC", "CR_VK", "CR_KJMG", "CR_BND",
            "CR_NHU", "CR_MLND", "CR_TNA", "CR_KLVA", "CR_MBQ", "CR_DIVA", "CR_KOPR", "CR_DI",
            "CR_THK", "CR_KYN", "CR_VLDI", "CR_ULNR", "CR_ABH", "CR_BUD", "CR_VGI", "CR_SHLU",
            "CR_NRL", "CR_BVS", "CR_KJT", "CR_PDI", "CR_KLY", "CR_DLV", "CR_LWJ", "CR_KHPI",
        ],
    ),
    (
        "Harbour",
        "CSMT - Panvel",
        [
            "CR_CSMT", "CR_MSD", "CR_SNRD", "CR_DKRD", "CR_RRD", "CR_CTGN", "CR_SVE", "CR_VDLR",
            "CR_GTBN", "CR_CHF", "CR_CLA", "CR_TKNG", "CR_CMBR", "CR_GV", "CR_MNKD", "CR_VSH",
            "CR_SNCR", "CR_JNJ", "CR_NEU", "CR_SWDV", "CR_BEPR", "CR_KHAG", "CR_MANR", "CR_KNDS",
            "CR_PNVL",
        ],
    ),
    (
        "Harbour",
        "CSMT - Goregaon",
        [
            "CR_CSMT", "CR_MSD", "CR_SNRD", "CR_DKRD", "CR_RRD", "CR_CTGN", "CR_SVE", "CR_VDLR",
            "CR_KCE", "WR_MM", "WR_BA", "WR_KHAR", "WR_STC", "WR_VLP", "WR_ADH", "WR_JOS",
            "WR_RMAR", "WR_GMN",
        ],
    ),
    (
        "Trans-Harbour",
        "Thane - Vashi",
        [
            "CR_TNA", "CR_DGHA", "CR_AIRL", "CR_RABE", "CR_GNSL", "CR_KPHN", "CR_TUH",
            "CR_SNCR", "CR_VSH",
        ],
    ),
    (
        "Trans-Harbour",
        "Thane - Panvel",
        [
            "CR_TNA", "CR_DGHA", "CR_AIRL", "CR_RABE", "CR_GNSL", "CR_KPHN", "CR_TUH",
            "CR_JNJ", "CR_NEU", "CR_SWDV", "CR_BEPR", "CR_KHAG", "CR_MANR", "CR_KNDS", "CR_PNVL",
        ],
    ),
    (
        "Nerul-Uran",
        "Nerul - Uran",
        [
            "CR_NEU", "CR_SWDV", "CR_TRGR", "CR_BMDR", "CR_KARP", "CR_GAVAN",
            "CR_SEMK", "CR_NHVSV", "CR_DRNGR", "CR_URAN",
        ],
    ),
    (
        "Nerul-Uran",
        "CBD Belapur - Uran",
        [
            "CR_BEPR", "CR_TRGR", "CR_BMDR", "CR_KARP", "CR_GAVAN",
            "CR_SEMK", "CR_NHVSV", "CR_DRNGR", "CR_URAN",
        ],
    ),
    (
        "Vasai-Diva-Panvel",
        "Vasai Road - Panvel",
        [
            "WR_BSR", "CR_JCNR", "CR_KARD", "CR_KHBV", "CR_BIRD", "CR_KOPR", "CR_DIVA",
            "CR_DTVL", "CR_NIIJ", "CR_TPND", "CR_NVRD", "CR_KLMC", "CR_PNVL",
        ],
    ),
]

# Cross-complex pedestrian/FOB interchanges between distinct station codes
CROSS_STATION_INTERCHANGES = {
    "WR_DDR", "CR_DR",      # Dadar WR <-> Dadar CR integrated complex
    "WR_PBHD", "CR_PR",     # Prabhadevi <-> Parel FOB interchange
}

# Branching junctions within a single line that act as multi-branch suburban interchanges
INTRA_LINE_JUNCTIONS = {
    "CR_KYN",   # Central Main splits to Kasara & Khopoli
    "CR_VDLR",  # Harbour splits to Panvel & Goregaon
    "CR_TUH",   # Trans-Harbour splits to Vashi & Panvel
    "CR_TRGR",  # Nerul & CBD Belapur arms merge toward Uran
}


def build_osm_id_lookup() -> dict[tuple[float, float], str]:
    osm_raw = json.loads((RAW_DIR / "osm" / "mmr_railway_stations_overpass.json").read_text(encoding="utf-8"))
    lookup = {}
    for el in osm_raw.get("elements", []):
        tags = el.get("tags") or {}
        if tags.get("railway") not in ("station", "halt"):
            continue
        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")
        if lat and lon:
            lookup[(round(lat, 6), round(lon, 6))] = f"https://www.openstreetmap.org/{el['type']}/{el['id']}"
    return lookup


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    KAGGLE_DIR.mkdir(parents=True, exist_ok=True)

    enriched = json.loads((INTERIM_DIR / "enriched_audit.json").read_text(encoding="utf-8"))
    by_sid = {r["sid"]: r for r in enriched}
    osm_url_lookup = build_osm_id_lookup()

    # Compute lines_served, primary line, primary sequence, termini, interchanges
    lines_by_sid: dict[str, list[str]] = {sid: [] for sid in by_sid}
    primary_line_seq: dict[str, tuple[str, int]] = {}
    termini_sids: set[str] = set()

    for line_name, _branch_name, sids in CORRIDOR_BRANCHES:
        termini_sids.add(sids[0])
        termini_sids.add(sids[-1])
        for idx, sid in enumerate(sids, start=1):
            if line_name not in lines_by_sid[sid]:
                lines_by_sid[sid].append(line_name)
            if sid not in primary_line_seq:
                primary_line_seq[sid] = (line_name, idx)

    # Build primary station table (133 rows)
    stations_rows: list[dict] = []
    sid_to_station_id: dict[str, str] = {}

    for num, r in enumerate(enriched, start=1):
        sid = r["sid"]
        station_id = f"MSR{num:03d}"
        sid_to_station_id[sid] = station_id

        sname = NAME_OVERRIDES.get(sid, r["name"])
        scode = CODE_OVERRIDES.get(sid, r["code"])
        zone = "Western" if sid.startswith("WR_") else "Central"
        division = "Mumbai WR" if zone == "Western" else "Mumbai CR"
        prim_line, prim_seq = primary_line_seq[sid]
        served = lines_by_sid[sid]

        lat = round(float(r["lat"]), 6)
        lon = round(float(r["lon"]), 6)
        plat_count, plat_src, conf = VERIFIED_PLATFORMS[sid]

        is_interchange = (
            len(served) > 1
            or sid in CROSS_STATION_INTERCHANGES
            or sid in INTRA_LINE_JUNCTIONS
        )
        is_terminus = sid in termini_sids

        osm_url = osm_url_lookup.get((round(float(r["lat"]), 6), round(float(r["lon"]), 6)))
        wd_url = f"https://www.wikidata.org/wiki/{r['wd_qid']}" if r.get("wd_qid") else None
        if osm_url:
            src_url = osm_url
            src_label = "Indian Railways (WR/CR); OpenStreetMap; Wikidata" if wd_url else "Indian Railways (WR/CR); OpenStreetMap"
        elif wd_url:
            src_url = wd_url
            src_label = "Indian Railways (WR/CR); Wikidata; Wikipedia"
        else:
            src_url = "https://en.wikipedia.org/wiki/Nerul%E2%80%93Uran_line"
            src_label = "Indian Railways (CR Commissioning Release); Wikipedia"

        stations_rows.append(
            {
                "station_id": station_id,
                "station_name": sname,
                "station_code": scode,
                "railway_zone": zone,
                "division": division,
                "line": prim_line,
                "lines_served": "; ".join(served),
                "station_sequence": prim_seq,
                "latitude": f"{lat:.6f}",
                "longitude": f"{lon:.6f}",
                "platform_count": plat_count,
                "is_interchange": is_interchange,
                "is_terminus": is_terminus,
                "platform_count_source": plat_src,
                "source": src_label,
                "source_url": src_url,
                "confidence": conf,
                "last_verified": VERIFIED_DATE,
            }
        )

    st_by_sid = {r["sid"]: row for r, row in zip(enriched, stations_rows)}

    # Build companion line-sequence table
    line_rows: list[dict] = []
    max_hop_anomalies = []
    for line_name, branch_name, sids in CORRIDOR_BRANCHES:
        prev_lat, prev_lon = None, None
        for seq_idx, sid in enumerate(sids, start=1):
            st = st_by_sid[sid]
            lat, lon = float(st["latitude"]), float(st["longitude"])
            if prev_lat is None:
                dist_km = 0.0
            else:
                dist_km = round(haversine_km(prev_lat, prev_lon, lat, lon), 3)
                if dist_km < 0.35 or dist_km > 12.5:
                    max_hop_anomalies.append((branch_name, seq_idx, st["station_name"], dist_km))
            prev_lat, prev_lon = lat, lon

            line_rows.append(
                {
                    "line": line_name,
                    "corridor_branch": branch_name,
                    "station_sequence": seq_idx,
                    "station_id": st["station_id"],
                    "station_code": st["station_code"],
                    "station_name": st["station_name"],
                    "railway_zone": st["railway_zone"],
                    "latitude": st["latitude"],
                    "longitude": st["longitude"],
                    "distance_from_prev_km": f"{dist_km:.3f}",
                    "is_interchange": st["is_interchange"],
                    "is_terminus": seq_idx in (1, len(sids)),
                }
            )

    # Write CSVs to both processed/ and kaggle/
    for target_dir in (PROCESSED_DIR, KAGGLE_DIR):
        st_csv = target_dir / "mumbai_suburban_stations.csv"
        with st_csv.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(stations_rows[0].keys()))
            writer.writeheader()
            writer.writerows(stations_rows)

        ln_csv = target_dir / "mumbai_suburban_station_lines.csv"
        with ln_csv.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(line_rows[0].keys()))
            writer.writeheader()
            writer.writerows(line_rows)

    # Run strict validation suite
    errors: list[str] = []
    codes = [r["station_code"] for r in stations_rows]
    if len(codes) != len(set(codes)):
        dups = sorted({c for c in codes if codes.count(c) > 1})
        errors.append(f"Duplicate station_code values: {dups}")

    for r in stations_rows:
        for k, v in r.items():
            if v is None or str(v).strip() == "":
                errors.append(f"Null/empty field {k} in {r['station_id']}")
        lat, lon = float(r["latitude"]), float(r["longitude"])
        if not (18.75 <= lat <= 20.02 and 72.72 <= lon <= 73.50):
            errors.append(f"Out-of-bounds coord for {r['station_name']}: ({lat}, {lon})")
        pc = int(r["platform_count"])
        if not (1 <= pc <= 18):
            errors.append(f"Invalid platform_count for {r['station_name']}: {pc}")

    # Referential check
    valid_ids = {r["station_id"] for r in stations_rows}
    covered_ids = {r["station_id"] for r in line_rows}
    if valid_ids != covered_ids:
        errors.append(f"Uncovered stations in line sequences: {valid_ids ^ covered_ids}")

    report = {
        "dataset": "Urbionic Dataset #001 — Mumbai Suburban Railway Stations",
        "verified_date": VERIFIED_DATE,
        "total_unique_stations": len(stations_rows),
        "total_corridor_stop_records": len(line_rows),
        "corridor_branches_count": len(CORRIDOR_BRANCHES),
        "stations_by_zone": {
            "Western": sum(1 for r in stations_rows if r["railway_zone"] == "Western"),
            "Central": sum(1 for r in stations_rows if r["railway_zone"] == "Central"),
        },
        "stations_by_primary_line": {
            ln: sum(1 for r in stations_rows if r["line"] == ln)
            for ln in ("Western", "Central", "Harbour", "Trans-Harbour", "Nerul-Uran", "Vasai-Diva-Panvel")
        },
        "interchange_stations_count": sum(1 for r in stations_rows if r["is_interchange"]),
        "terminus_stations_count": sum(1 for r in stations_rows if r["is_terminus"]),
        "total_platforms_across_network": sum(int(r["platform_count"]) for r in stations_rows),
        "confidence_breakdown": {
            "High": sum(1 for r in stations_rows if r["confidence"] == "High"),
            "Medium": sum(1 for r in stations_rows if r["confidence"] == "Medium"),
        },
        "inter_station_distance_outliers_gt_12_5km_or_lt_0_35km": max_hop_anomalies,
        "validation_errors": errors,
        "validation_passed": len(errors) == 0,
    }

    (PROCESSED_DIR / "validation_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
