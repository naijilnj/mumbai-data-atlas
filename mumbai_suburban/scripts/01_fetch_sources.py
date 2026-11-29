"""Fetch raw geospatial & railway station datasets for Urbionic Dataset #001.

Sources queried:
1. OpenCity.in CKAN API (Mumbai Suburban Network / BMC KML & transit files)
2. OpenStreetMap Overpass API (all railway stations, halts, refs, platforms in MMR)
3. DataMeet Indian Railways stations GeoJSON (cross-check for IR station codes & coords)
"""

from __future__ import annotations

import json
from pathlib import Path
import urllib.parse
import urllib.request

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"
OPENCITY_DIR = RAW_DIR / "opencity"
OSM_DIR = RAW_DIR / "osm"
IR_DIR = RAW_DIR / "indian_railways"

HEADERS = {
    "User-Agent": "UrbionicDatasetBuilder/1.0 (Mumbai Suburban Railway Dataset #001)"
}


def fetch_url(url: str, timeout: int = 45, data: bytes | None = None) -> bytes:
    req = urllib.request.Request(url, data=data, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def search_and_download_opencity() -> None:
    OPENCITY_DIR.mkdir(parents=True, exist_ok=True)
    queries = [
        "mumbai suburban",
        "mumbai railway",
        "suburban network",
        "mumbai stations",
    ]
    seen_pkgs: dict[str, dict] = {}
    for q in queries:
        encoded = urllib.parse.quote(q)
        url = f"https://data.opencity.in/api/3/action/package_search?q={encoded}&rows=20"
        try:
            raw = fetch_url(url, timeout=25)
            payload = json.loads(raw)
            for pkg in payload.get("result", {}).get("results", []):
                seen_pkgs[pkg["name"]] = pkg
        except Exception as exc:
            print(f"[OpenCity] Query '{q}' failed: {exc}")

    catalog_summary = []
    for name, pkg in seen_pkgs.items():
        resources = [
            {
                "name": r.get("name"),
                "format": r.get("format"),
                "url": r.get("url"),
            }
            for r in pkg.get("resources", [])
        ]
        catalog_summary.append(
            {
                "name": name,
                "title": pkg.get("title"),
                "license_title": pkg.get("license_title"),
                "organization": (pkg.get("organization") or {}).get("title"),
                "resources": resources,
            }
        )
        title_lower = (pkg.get("title") or "").lower()
        if any(k in title_lower or k in name.lower() for k in ("suburban", "rail", "train", "station", "transport", "transit")):
            print(f"[OpenCity Match] {name} :: {pkg.get('title')}")
            for r in resources:
                fmt = (r.get("format") or "").upper()
                r_url = r.get("url") or ""
                print(f"   -> {fmt}: {r.get('name')} | {r_url}")
                if fmt in {"KML", "KMZ", "GEOJSON", "JSON", "CSV", "SHP", "GPKG"} or any(
                    r_url.lower().endswith(ext) for ext in (".kml", ".kmz", ".geojson", ".csv")
                ):
                    fname = Path(urllib.parse.urlparse(r_url).path).name or f"{name}.{fmt.lower()}"
                    dest = OPENCITY_DIR / f"{name}__{fname}"
                    if not dest.exists():
                        try:
                            blob = fetch_url(r_url, timeout=45)
                            dest.write_bytes(blob)
                            print(f"      Downloaded -> {dest.name} ({len(blob):,} bytes)")
                        except Exception as exc:
                            print(f"      Download failed for {r_url}: {exc}")

    (OPENCITY_DIR / "catalog_search_results.json").write_text(
        json.dumps(catalog_summary, indent=2), encoding="utf-8"
    )
    print(f"[OpenCity] Saved {len(catalog_summary)} unique package summaries.")


def fetch_osm_overpass() -> None:
    OSM_DIR.mkdir(parents=True, exist_ok=True)
    # Bounding box covering Churchgate/Uran (18.80N) to Dahanu Rd (20.02N) and वेस्ट कोस्ट (72.70E) to Kasara/Khopoli (73.55E)
    overpass_query = """
    [out:json][timeout:90];
    (
      node["railway"~"^(station|halt)$"](18.75,72.70,20.05,73.58);
      way["railway"~"^(station|halt)$"](18.75,72.70,20.05,73.58);
      relation["public_transport"="stop_area"](18.75,72.70,20.05,73.58);
    );
    out center tags;
    """
    endpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://lz4.overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
    ]
    data = urllib.parse.urlencode({"data": overpass_query}).encode("utf-8")
    for ep in endpoints:
        try:
            print(f"[OSM] Querying {ep} ...")
            raw = fetch_url(ep, timeout=90, data=data)
            parsed = json.loads(raw)
            elems = parsed.get("elements", [])
            out_path = OSM_DIR / "mmr_railway_stations_overpass.json"
            out_path.write_text(json.dumps(parsed, indent=2), encoding="utf-8")
            print(f"[OSM] Saved {len(elems)} elements to {out_path.name}")
            break
        except Exception as exc:
            print(f"[OSM] Endpoint {ep} failed: {exc}")


def fetch_datameet_stations() -> None:
    IR_DIR.mkdir(parents=True, exist_ok=True)
    url = "https://raw.githubusercontent.com/datameet/railways/master/stations.json"
    out_path = IR_DIR / "datameet_ir_stations.json"
    if not out_path.exists():
        try:
            raw = fetch_url(url, timeout=45)
            out_path.write_bytes(raw)
            parsed = json.loads(raw)
            print(f"[IR/DataMeet] Downloaded {len(parsed.get('features', []))} IR stations.")
        except Exception as exc:
            print(f"[IR/DataMeet] Failed: {exc}")


if __name__ == "__main__":
    search_and_download_opencity()
    fetch_osm_overpass()
    fetch_datameet_stations()
