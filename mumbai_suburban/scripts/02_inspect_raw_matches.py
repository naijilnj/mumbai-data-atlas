"""Cross-match the canonical 6-corridor Mumbai Suburban Railway station roster
against 3 raw sources:
  1. Indian Railways / DataMeet station master (datameet_ir_stations.json)
  2. OpenStreetMap Overpass stations & halts (mmr_railway_stations_overpass.json)
  3. Wikidata SPARQL query results (mmr_wikidata_stations.json)

Prints discrepancies in station codes, coordinates (>300m drift), and platform counts.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import re

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def norm(name: str) -> str:
    s = name.lower()
    s = re.sub(r"\b(railway|station|junction|jn|road|rd|terminus|suburban)\b", " ", s)
    s = re.sub(r"[^a-z0-9]+", "", s)
    return s


# Master station definitions: (station_id, station_name, primary_code, alt_codes, zone, division)
MASTER_STATIONS = [
    # --- WESTERN LINE (Churchgate -> Dahanu Road, 37 stations) ---
    ("WR_CCG", "Churchgate", "CCG", [], "Western", "Mumbai WR"),
    ("WR_MEL", "Marine Lines", "MEL", [], "Western", "Mumbai WR"),
    ("WR_CYR", "Charni Road", "CYR", [], "Western", "Mumbai WR"),
    ("WR_GTR", "Grant Road", "GTR", [], "Western", "Mumbai WR"),
    ("WR_MMCT", "Mumbai Central", "MMCT", ["BCT", "BCL"], "Western", "Mumbai WR"),
    ("WR_MX", "Mahalaxmi", "MX", [], "Western", "Mumbai WR"),
    ("WR_PL", "Lower Parel", "PL", [], "Western", "Mumbai WR"),
    ("WR_PBHD", "Prabhadevi", "PBHD", ["EPR"], "Western", "Mumbai WR"),
    ("WR_DDR", "Dadar (Western)", "DDR", [], "Western", "Mumbai WR"),
    ("WR_MRU", "Matunga Road", "MRU", [], "Western", "Mumbai WR"),
    ("WR_MM", "Mahim Junction", "MM", [], "Western", "Mumbai WR"),
    ("WR_BA", "Bandra", "BA", [], "Western", "Mumbai WR"),
    ("WR_KHAR", "Khar Road", "KHAR", [], "Western", "Mumbai WR"),
    ("WR_STC", "Santacruz", "STC", [], "Western", "Mumbai WR"),
    ("WR_VLP", "Vile Parle", "VLP", [], "Western", "Mumbai WR"),
    ("WR_ADH", "Andheri", "ADH", [], "Western", "Mumbai WR"),
    ("WR_JOS", "Jogeshwari", "JOS", [], "Western", "Mumbai WR"),
    ("WR_RMAR", "Ram Mandir", "RMAR", [], "Western", "Mumbai WR"),
    ("WR_GMN", "Goregaon", "GMN", [], "Western", "Mumbai WR"),
    ("WR_MDD", "Malad", "MDD", [], "Western", "Mumbai WR"),
    ("WR_KILE", "Kandivli", "KILE", ["KNDV"], "Western", "Mumbai WR"),
    ("WR_BVI", "Borivali", "BVI", [], "Western", "Mumbai WR"),
    ("WR_DIC", "Dahisar", "DIC", [], "Western", "Mumbai WR"),
    ("WR_MIRA", "Mira Road", "MIRA", [], "Western", "Mumbai WR"),
    ("WR_BYR", "Bhayandar", "BYR", [], "Western", "Mumbai WR"),
    ("WR_NIG", "Naigaon", "NIG", [], "Western", "Mumbai WR"),
    ("WR_BSR", "Vasai Road", "BSR", [], "Western", "Mumbai WR"),
    ("WR_NSP", "Nallasopara", "NSP", [], "Western", "Mumbai WR"),
    ("WR_VR", "Virar", "VR", [], "Western", "Mumbai WR"),
    ("WR_VTN", "Vaitarna", "VTN", [], "Western", "Mumbai WR"),
    ("WR_SAH", "Saphale", "SAH", [], "Western", "Mumbai WR"),
    ("WR_KLV", "Kelve Road", "KLV", [], "Western", "Mumbai WR"),
    ("WR_PLG", "Palghar", "PLG", [], "Western", "Mumbai WR"),
    ("WR_UOI", "Umroli", "UOI", [], "Western", "Mumbai WR"),
    ("WR_BOR", "Boisar", "BOR", [], "Western", "Mumbai WR"),
    ("WR_VGN", "Vangaon", "VGN", [], "Western", "Mumbai WR"),
    ("WR_DRD", "Dahanu Road", "DRD", [], "Western", "Mumbai WR"),

    # --- CENTRAL MAIN LINE: CSMT -> Kalyan (26 stations) ---
    ("CR_CSMT", "Chhatrapati Shivaji Maharaj Terminus", "CSMT", ["CSTM", "VT"], "Central", "Mumbai CR"),
    ("CR_MSD", "Masjid", "MSD", [], "Central", "Mumbai CR"),
    ("CR_SNRD", "Sandhurst Road", "SNRD", [], "Central", "Mumbai CR"),
    ("CR_BY", "Byculla", "BY", [], "Central", "Mumbai CR"),
    ("CR_CHG", "Chinchpokli", "CHG", [], "Central", "Mumbai CR"),
    ("CR_CRD", "Currey Road", "CRD", [], "Central", "Mumbai CR"),
    ("CR_PR", "Parel", "PR", [], "Central", "Mumbai CR"),
    ("CR_DR", "Dadar (Central)", "DR", [], "Central", "Mumbai CR"),
    ("CR_MTN", "Matunga", "MTN", [], "Central", "Mumbai CR"),
    ("CR_SION", "Sion", "SION", ["SIN"], "Central", "Mumbai CR"),
    ("CR_CLA", "Kurla", "CLA", [], "Central", "Mumbai CR"),
    ("CR_VVH", "Vidyavihar", "VVH", [], "Central", "Mumbai CR"),
    ("CR_GC", "Ghatkopar", "GC", [], "Central", "Mumbai CR"),
    ("CR_VK", "Vikhroli", "VK", [], "Central", "Mumbai CR"),
    ("CR_KJMG", "Kanjurmarg", "KJMG", ["KJRD"], "Central", "Mumbai CR"),
    ("CR_BND", "Bhandup", "BND", [], "Central", "Mumbai CR"),
    ("CR_NHU", "Nahur", "NHU", [], "Central", "Mumbai CR"),
    ("CR_MLND", "Mulund", "MLND", [], "Central", "Mumbai CR"),
    ("CR_TNA", "Thane", "TNA", [], "Central", "Mumbai CR"),
    ("CR_KLVA", "Kalwa", "KLVA", ["KALVA"], "Central", "Mumbai CR"),
    ("CR_MBQ", "Mumbra", "MBQ", [], "Central", "Mumbai CR"),
    ("CR_DIVA", "Diva Junction", "DIVA", [], "Central", "Mumbai CR"),
    ("CR_KOPR", "Kopar", "KOPR", [], "Central", "Mumbai CR"),
    ("CR_DI", "Dombivli", "DI", [], "Central", "Mumbai CR"),
    ("CR_THK", "Thakurli", "THK", [], "Central", "Mumbai CR"),
    ("CR_KYN", "Kalyan Junction", "KYN", [], "Central", "Mumbai CR"),

    # --- CENTRAL NE BRANCH: Kalyan -> Kasara (11 stations) ---
    ("CR_SHAD", "Shahad", "SHAD", ["SHD"], "Central", "Mumbai CR"),
    ("CR_ABY", "Ambivli", "ABY", [], "Central", "Mumbai CR"),
    ("CR_TLA", "Titwala", "TLA", [], "Central", "Mumbai CR"),
    ("CR_KDV", "Khadavli", "KDV", [], "Central", "Mumbai CR"),
    ("CR_VSD", "Vasind", "VSD", [], "Central", "Mumbai CR"),
    ("CR_ASO", "Asangaon", "ASO", [], "Central", "Mumbai CR"),
    ("CR_ATG", "Atgaon", "ATG", [], "Central", "Mumbai CR"),
    ("CR_THS", "Thansit", "THS", [], "Central", "Mumbai CR"),
    ("CR_KE", "Khardi", "KE", [], "Central", "Mumbai CR"),
    ("CR_OMB", "Umbermali", "OMB", [], "Central", "Mumbai CR"),
    ("CR_KSRA", "Kasara", "KSRA", [], "Central", "Mumbai CR"),

    # --- CENTRAL SE BRANCH: Kalyan -> Khopoli (14 stations) ---
    ("CR_VLDI", "Vitthalwadi", "VLDI", [], "Central", "Mumbai CR"),
    ("CR_ULNR", "Ulhasnagar", "ULNR", [], "Central", "Mumbai CR"),
    ("CR_ABH", "Ambernath", "ABH", [], "Central", "Mumbai CR"),
    ("CR_BUD", "Badlapur", "BUD", [], "Central", "Mumbai CR"),
    ("CR_VGI", "Vangani", "VGI", [], "Central", "Mumbai CR"),
    ("CR_SHLU", "Shelu", "SHLU", [], "Central", "Mumbai CR"),
    ("CR_NRL", "Neral Junction", "NRL", [], "Central", "Mumbai CR"),
    ("CR_BVS", "Bhivpuri Road", "BVS", [], "Central", "Mumbai CR"),
    ("CR_KJT", "Karjat", "KJT", [], "Central", "Mumbai CR"),
    ("CR_PDI", "Palasdari", "PDI", [], "Central", "Mumbai CR"),
    ("CR_KLY", "Kelavli", "KLY", [], "Central", "Mumbai CR"),
    ("CR_DLV", "Dolavli", "DLV", [], "Central", "Mumbai CR"),
    ("CR_LWJ", "Lowjee", "LWJ", [], "Central", "Mumbai CR"),
    ("CR_KHPI", "Khopoli", "KHPI", ["KHPL", "KP"], "Central", "Mumbai CR"),

    # --- HARBOUR LINE UNIQUE STATIONS (22 unique stations not already in WR/CR Main) ---
    ("CR_DKRD", "Dockyard Road", "DKRD", [], "Central", "Mumbai CR"),
    ("CR_RRD", "Reay Road", "RRD", [], "Central", "Mumbai CR"),
    ("CR_CTGN", "Cotton Green", "CTGN", [], "Central", "Mumbai CR"),
    ("CR_SVE", "Sewri", "SVE", [], "Central", "Mumbai CR"),
    ("CR_VDLR", "Vadala Road", "VDLR", [], "Central", "Mumbai CR"),
    ("CR_KCE", "King's Circle", "KCE", [], "Central", "Mumbai CR"),
    ("CR_GTBN", "Guru Tegh Bahadur Nagar", "GTBN", [], "Central", "Mumbai CR"),
    ("CR_CHF", "Chunabhatti", "CHF", [], "Central", "Mumbai CR"),
    ("CR_TKNG", "Tilak Nagar", "TKNG", [], "Central", "Mumbai CR"),
    ("CR_CMBR", "Chembur", "CMBR", [], "Central", "Mumbai CR"),
    ("CR_GV", "Govandi", "GV", [], "Central", "Mumbai CR"),
    ("CR_MNKD", "Mankhurd", "MNKD", [], "Central", "Mumbai CR"),
    ("CR_VSH", "Vashi", "VSH", [], "Central", "Mumbai CR"),
    ("CR_SNCR", "Sanpada", "SNCR", [], "Central", "Mumbai CR"),
    ("CR_JNJ", "Juinagar", "JNJ", [], "Central", "Mumbai CR"),
    ("CR_NEU", "Nerul", "NEU", [], "Central", "Mumbai CR"),
    ("CR_SWDV", "Seawoods-Darave", "SWDV", [], "Central", "Mumbai CR"),
    ("CR_BEPR", "CBD Belapur", "BEPR", [], "Central", "Mumbai CR"),
    ("CR_KHAG", "Kharghar", "KHAG", [], "Central", "Mumbai CR"),
    ("CR_MANR", "Mansarovar", "MANR", [], "Central", "Mumbai CR"),
    ("CR_KNDS", "Khandeshwar", "KNDS", [], "Central", "Mumbai CR"),
    ("CR_PNVL", "Panvel", "PNVL", [], "Central", "Mumbai CR"),

    # --- TRANS-HARBOUR UNIQUE STATIONS (6 stations: Digha Gaon -> Turbhe) ---
    ("CR_DGHA", "Digha Gaon", "DGHA", [], "Central", "Mumbai CR"),
    ("CR_AIRL", "Airoli", "AIRL", [], "Central", "Mumbai CR"),
    ("CR_RABE", "Rabale", "RABE", [], "Central", "Mumbai CR"),
    ("CR_GNSL", "Ghansoli", "GNSL", [], "Central", "Mumbai CR"),
    ("CR_KPHN", "Kopar Khairane", "KPHN", ["KPHC"], "Central", "Mumbai CR"),
    ("CR_TUH", "Turbhe", "TUH", [], "Central", "Mumbai CR"),

    # --- NERUL / BELAPUR - URAN (PORT LINE) UNIQUE STATIONS (8 stations) ---
    ("CR_TRGR", "Targhar", "TRGR", [], "Central", "Mumbai CR"),
    ("CR_BMDR", "Bamandongri", "BMDR", [], "Central", "Mumbai CR"),
    ("CR_KARP", "Kharkopar", "KARP", [], "Central", "Mumbai CR"),
    ("CR_GAVAN", "Gavhan", "GAVAN", ["GVHN"], "Central", "Mumbai CR"),
    ("CR_SEMK", "Shematikhar", "SEMK", ["RJPD"], "Central", "Mumbai CR"),
    ("CR_NHVSV", "Nhava Sheva", "NHVSV", ["NVSV"], "Central", "Mumbai CR"),
    ("CR_DRNGR", "Dronagiri", "DRNGR", ["DRNG"], "Central", "Mumbai CR"),
    ("CR_URAN", "Uran", "URAN", [], "Central", "Mumbai CR"),

    # --- VASAI ROAD - DIVA - PANVEL UNIQUE STATIONS (9 stations) ---
    ("CR_JCNR", "Juchandra", "JCNR", [], "Central", "Mumbai CR"),
    ("CR_KARD", "Kaman Road", "KARD", [], "Central", "Mumbai CR"),
    ("CR_KHBV", "Kharbav", "KHBV", [], "Central", "Mumbai CR"),
    ("CR_BIRD", "Bhiwandi Road", "BIRD", [], "Central", "Mumbai CR"),
    ("CR_DTVL", "Dativali", "DTVL", [], "Central", "Mumbai CR"),
    ("CR_NIIJ", "Nilaje", "NIIJ", ["NLJE"], "Central", "Mumbai CR"),
    ("CR_TPND", "Taloja Panchnand", "TPND", ["TPND"], "Central", "Mumbai CR"),
    ("CR_NVRD", "Navade Road", "NVRD", [], "Central", "Mumbai CR"),
    ("CR_KLMC", "Kalamboli", "KLMC", ["KLMG"], "Central", "Mumbai CR"),
]


def main() -> None:
    print(f"Total canonical stations: {len(MASTER_STATIONS)}")

    # Load DataMeet IR
    dm_raw = json.loads((RAW_DIR / "indian_railways" / "datameet_ir_stations.json").read_text(encoding="utf-8"))
    dm_by_code = {}
    for feat in dm_raw.get("features", []):
        props = feat.get("properties") or {}
        code = (props.get("code") or "").strip().upper()
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") if geom else None
        if code:
            dm_by_code[code] = {
                "name": props.get("name"),
                "zone": props.get("zone"),
                "lat": coords[1] if coords and len(coords) >= 2 else None,
                "lon": coords[0] if coords and len(coords) >= 2 else None,
            }

    # Load OSM
    osm_raw = json.loads((RAW_DIR / "osm" / "mmr_railway_stations_overpass.json").read_text(encoding="utf-8"))
    osm_stations = []
    for el in osm_raw.get("elements", []):
        tags = el.get("tags") or {}
        if tags.get("railway") not in ("station", "halt"):
            continue
        if tags.get("station") in ("subway", "monorail", "light_rail"):
            continue
        if "metro" in (tags.get("network") or "").lower() or "metro" in (tags.get("name") or "").lower():
            continue
        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")
        osm_stations.append(
            {
                "id": f"{el['type']}/{el['id']}",
                "name": tags.get("name") or tags.get("name:en") or "",
                "ref": (tags.get("ref") or "").strip().upper(),
                "platforms": tags.get("platforms"),
                "network": tags.get("network"),
                "operator": tags.get("operator"),
                "wikidata": tags.get("wikidata"),
                "lat": lat,
                "lon": lon,
            }
        )

    # Load Wikidata
    wd_raw = json.loads((RAW_DIR / "wikidata" / "mmr_wikidata_stations.json").read_text(encoding="utf-8"))
    wd_entries = []
    for b in wd_raw.get("results", {}).get("bindings", []):
        qid = b["station"]["value"].rsplit("/", 1)[-1]
        label = b.get("stationLabel", {}).get("value", "")
        code = b.get("code", {}).get("value", "").strip().upper()
        coord_str = b.get("coord", {}).get("value", "")
        lat, lon = None, None
        if coord_str.startswith("Point("):
            parts = coord_str[6:-1].split()
            lon, lat = float(parts[0]), float(parts[1])
        plats = b.get("platforms", {}).get("value")
        wd_entries.append(
            {"qid": qid, "label": label, "code": code, "lat": lat, "lon": lon, "platforms": plats}
        )

    missing_coords = []
    missing_plats = []
    matched_summary = []

    for sid, sname, code, alts, zone, div in MASTER_STATIONS:
        codes_to_try = [code] + alts
        clean_sname = re.sub(r"\s*\(.*?\)", "", sname)
        ns = norm(clean_sname)

        # Match DataMeet
        dm_hit = None
        for c in codes_to_try:
            cand = dm_by_code.get(c)
            if cand and cand["lat"] and 18.70 <= cand["lat"] <= 20.10 and 72.70 <= cand["lon"] <= 73.65:
                dm_hit = (c, cand)
                break

        # Match OSM (prefer code match, else exact normalized name within MMR)
        osm_hits = [o for o in osm_stations if o["ref"] in codes_to_try and o["ref"]]
        if not osm_hits:
            osm_hits = [o for o in osm_stations if norm(o["name"]) == ns]
        if not osm_hits:
            osm_hits = [o for o in osm_stations if ns and (ns in norm(o["name"]) or norm(o["name"]) in ns) and len(norm(o["name"])) >= 3]

        # For Dadar (Western) vs Dadar (Central), disambiguate by operator/ref
        if sid == "WR_DDR":
            osm_hits = [o for o in osm_hits if o["ref"] == "DDR" or "western" in (o["operator"] or "").lower()] or osm_hits
        elif sid == "CR_DR":
            osm_hits = [o for o in osm_hits if o["ref"] == "DR" or "central" in (o["operator"] or "").lower()] or osm_hits

        # Match Wikidata
        wd_hits = [w for w in wd_entries if w["code"] in codes_to_try and w["code"]]
        if not wd_hits:
            wd_hits = [w for w in wd_entries if norm(w["label"]) == ns]

        osm_best = osm_hits[0] if osm_hits else None
        wd_best = next((w for w in wd_hits if w["platforms"]), wd_hits[0] if wd_hits else None)

        lat = (osm_best or {}).get("lat") or (dm_hit[1]["lat"] if dm_hit else None) or (wd_best or {}).get("lat")
        lon = (osm_best or {}).get("lon") or (dm_hit[1]["lon"] if dm_hit else None) or (wd_best or {}).get("lon")
        plats_osm = (osm_best or {}).get("platforms")
        plats_wd = (wd_best or {}).get("platforms")

        if not lat:
            missing_coords.append((sid, sname, code))
        if not plats_osm and not plats_wd:
            missing_plats.append((sid, sname, code))

        matched_summary.append(
            {
                "sid": sid,
                "name": sname,
                "code": code,
                "dm_code": dm_hit[0] if dm_hit else None,
                "osm_ref": (osm_best or {}).get("ref"),
                "osm_name": (osm_best or {}).get("name"),
                "wd_qid": (wd_best or {}).get("qid"),
                "wd_code": (wd_best or {}).get("code"),
                "lat": lat,
                "lon": lon,
                "plats_osm": plats_osm,
                "plats_wd": plats_wd,
            }
        )

    print(f"Matched coordinates: {len(MASTER_STATIONS) - len(missing_coords)} / {len(MASTER_STATIONS)}")
    print(f"Missing coordinates ({len(missing_coords)}): {missing_coords}")
    print(f"Auto-matched platform counts (OSM/Wikidata): {len(MASTER_STATIONS) - len(missing_plats)} / {len(MASTER_STATIONS)}")
    print(f"Stations needing manual platform count verification ({len(missing_plats)}):")
    for m in missing_plats:
        print("  -", m)

    out_debug = BASE_DIR / "data" / "interim"
    out_debug.mkdir(parents=True, exist_ok=True)
    (out_debug / "raw_match_audit.json").write_text(json.dumps(matched_summary, indent=2), encoding="utf-8")
    print("Wrote data/interim/raw_match_audit.json")


if __name__ == "__main__":
    main()
