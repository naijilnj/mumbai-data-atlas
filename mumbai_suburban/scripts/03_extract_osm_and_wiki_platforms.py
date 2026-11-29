"""Extract structured station infobox fields (code, platforms, tracks, coordinates)
via Wikimedia / English Wikipedia API (batched) + OSM physical platform ways (`railway=platform`)
around all 133 Mumbai Suburban Railway stations for multi-source verification.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
import urllib.parse
import urllib.request

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"
INTERIM_DIR = BASE_DIR / "data" / "interim"
WIKI_DIR = RAW_DIR / "wikipedia"

HEADERS = {
    "User-Agent": "UrbionicDatasetBuilder/1.0 (Mumbai Suburban Railway Open Dataset; Python/3.10)"
}


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def fetch_json(url: str, data: bytes | None = None, timeout: int = 90) -> dict:
    req = urllib.request.Request(url, data=data, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def fetch_osm_platforms() -> list[dict]:
    out_path = RAW_DIR / "osm" / "mmr_platforms_overpass.json"
    if not out_path.exists():
        query = """
        [out:json][timeout:90];
        (
          way["railway"="platform"](18.78,72.72,20.02,73.56);
          node["railway"="platform"](18.78,72.72,20.02,73.56);
          relation["railway"="platform"](18.78,72.72,20.02,73.56);
        );
        out center tags;
        """
        data = urllib.parse.urlencode({"data": query}).encode("utf-8")
        parsed = {"elements": []}
        for ep in (
            "https://lz4.overpass-api.de/api/interpreter",
            "https://overpass.kumi.systems/api/interpreter",
            "https://overpass-api.de/api/interpreter",
        ):
            try:
                parsed = fetch_json(ep, data=data)
                out_path.write_text(json.dumps(parsed), encoding="utf-8")
                print(f"[OSM Platforms] Downloaded {len(parsed.get('elements', []))} platform elements from {ep}")
                break
            except Exception as exc:
                print(f"[OSM Platforms] {ep} failed: {exc}")
    else:
        parsed = json.loads(out_path.read_text(encoding="utf-8"))
    plats = []
    for el in parsed.get("elements", []):
        tags = el.get("tags") or {}
        if "metro" in (tags.get("network") or "").lower() or tags.get("subway") == "yes":
            continue
        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")
        if lat and lon:
            plats.append(
                {
                    "id": f"{el['type']}/{el['id']}",
                    "lat": lat,
                    "lon": lon,
                    "ref": tags.get("ref", ""),
                    "name": tags.get("name", ""),
                    "operator": tags.get("operator", ""),
                }
            )
    return plats


def search_enwiki_titles(station_names: list[str]) -> dict[str, str]:
    """Resolve each station name to its exact English Wikipedia railway station article title."""
    WIKI_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = WIKI_DIR / "enwiki_infobox_raw.json"
    if cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))

    # Build candidate titles like "<Name> railway station"
    candidates = {}
    for name in station_names:
        clean = re.sub(r"\s*\(.*?\)", "", name).strip()
        if clean == "Chhatrapati Shivaji Maharaj Terminus":
            candidates[name] = "Chhatrapati Shivaji Maharaj Terminus"
        elif clean == "CBD Belapur":
            candidates[name] = "CBD Belapur railway station"
        elif clean == "Guru Tegh Bahadur Nagar":
            candidates[name] = "GTB Nagar railway station"
        elif clean == "Seawoods-Darave":
            candidates[name] = "Seawoods–Darave railway station"
        elif clean.endswith("Junction"):
            candidates[name] = f"{clean} railway station"
        else:
            candidates[name] = f"{clean} railway station"

    titles_list = sorted(set(candidates.values()))
    pages_wikitext: dict[str, str] = {}

    for i in range(0, len(titles_list), 40):
        batch = titles_list[i : i + 40]
        params = {
            "action": "query",
            "format": "json",
            "redirects": "1",
            "prop": "revisions",
            "rvprop": "content",
            "rvslots": "main",
            "titles": "|".join(batch),
        }
        url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
        data = fetch_json(url)
        q = data.get("query", {})
        redirect_map = {r["from"]: r["to"] for r in q.get("redirects", [])}
        norm_map = {n["from"]: n["to"] for n in q.get("normalized", [])}
        page_by_title = {}
        for pid, p in q.get("pages", {}).items():
            if int(pid) > 0 and "revisions" in p:
                wt = p["revisions"][0]["slots"]["main"].get("*", "")
                page_by_title[p["title"]] = wt

        for orig_t in batch:
            t = norm_map.get(orig_t, orig_t)
            t = redirect_map.get(t, t)
            if t in page_by_title:
                pages_wikitext[orig_t] = page_by_title[t]

    result = {}
    for sname, cand_title in candidates.items():
        wt = pages_wikitext.get(cand_title, "")
        result[sname] = wt

    cache_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"[Wikipedia] Retrieved wikitext for {sum(1 for v in result.values() if v)} / {len(station_names)} stations")
    return result


def parse_infobox_field(wt: str, field: str) -> str | None:
    m = re.search(rf"^\s*\|\s*{field}\s*=\s*(.+?)$", wt, flags=re.MULTILINE | re.IGNORECASE)
    if not m:
        return None
    val = m.group(1).strip()
    val = re.sub(r"<ref[^>]*>.*?</ref>", "", val)
    val = re.sub(r"<ref[^/>]*/>", "", val)
    val = re.sub(r"<!--.*?-->", "", val)
    return val.strip()


def main() -> None:
    audit = json.loads((INTERIM_DIR / "raw_match_audit.json").read_text(encoding="utf-8"))
    # Patch Gavhan & Shematikhar (formerly Ranjanpada) coordinates before proximity check
    for row in audit:
        if row["sid"] == "CR_GAVAN":
            row["lat"] = 18.935252
            row["lon"] = 73.022235
        elif row["sid"] == "CR_SEMK":
            row["lat"] = 18.909200
            row["lon"] = 73.015800
            row["osm_ref"] = "RJPD"
            row["osm_name"] = "Ranjanpada / Shematikhar"

    osm_plats = fetch_osm_platforms()
    wikitexts = search_enwiki_titles([r["name"] for r in audit])

    enriched = []
    missing_wiki_plats = []
    for row in audit:
        wt = wikitexts.get(row["name"], "")
        wiki_plats_raw = parse_infobox_field(wt, "platforms") if wt else None
        wiki_code_raw = parse_infobox_field(wt, "code") if wt else None
        wiki_tracks_raw = parse_infobox_field(wt, "tracks") if wt else None

        # Count nearby OSM platform refs within 220m
        nearby = []
        if row["lat"] and row["lon"]:
            for p in osm_plats:
                d = haversine_m(row["lat"], row["lon"], p["lat"], p["lon"])
                if d <= 220:
                    nearby.append((round(d, 1), p["ref"], p["operator"]))
        ref_tokens = set()
        for _, r_str, _ in nearby:
            for tok in re.split(r"[;,/\s]+", r_str):
                tok = tok.strip()
                if tok and re.match(r"^\d+[A-Za-z]?$", tok):
                    ref_tokens.add(tok)

        row_out = {
            **row,
            "wiki_code_raw": wiki_code_raw,
            "wiki_platforms_raw": wiki_plats_raw,
            "wiki_tracks_raw": wiki_tracks_raw,
            "osm_platform_polygon_count": len(nearby),
            "osm_platform_refs": sorted(ref_tokens),
        }
        enriched.append(row_out)
        if not wiki_plats_raw and not row["plats_wd"] and not ref_tokens:
            missing_wiki_plats.append((row["sid"], row["name"]))

    (INTERIM_DIR / "enriched_audit.json").write_text(
        json.dumps(enriched, indent=2), encoding="utf-8"
    )
    print(f"Saved enriched_audit.json ({len(enriched)} stations).")
    print(f"Stations with Wiki platforms field: {sum(1 for r in enriched if r['wiki_platforms_raw'])} / {len(enriched)}")
    print(f"Stations with OSM platform ref numbers: {sum(1 for r in enriched if r['osm_platform_refs'])} / {len(enriched)}")
    print(f"Stations with zero automated platform signals ({len(missing_wiki_plats)}): {missing_wiki_plats}")


if __name__ == "__main__":
    main()
