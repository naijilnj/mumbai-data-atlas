"""Fetch actual railway line geometries & coastline/water ways in MMR from OSM
for generating the publication-grade Urbionic Dataset #001 Network Map.
"""

from __future__ import annotations

import json
from pathlib import Path
import urllib.parse
import urllib.request

BASE_DIR = Path(__file__).resolve().parents[1]
OSM_DIR = BASE_DIR / "data" / "raw" / "osm"
HEADERS = {"User-Agent": "UrbionicDatasetBuilder/1.0 (open-data cartography)"}


def fetch_rail_geometries() -> None:
    OSM_DIR.mkdir(parents=True, exist_ok=True)
    # Fetch main passenger rail ways & coastline in MMR
    query = """
    [out:json][timeout:120];
    (
      way["railway"="rail"]["usage"~"^(main|branch)$"](18.78,72.72,20.02,73.56);
      way["railway"="rail"]["passenger_lines"](18.78,72.72,20.02,73.56);
      way["natural"="coastline"](18.78,72.72,20.02,73.56);
    );
    out geom;
    """
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    req = urllib.request.Request(
        "https://overpass-api.de/api/interpreter", data=data, headers=HEADERS
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        parsed = json.loads(resp.read())
    out_path = OSM_DIR / "mmr_rail_and_coastline_geom.json"
    out_path.write_text(json.dumps(parsed), encoding="utf-8")
    print(f"[OSM Geom] Saved {len(parsed.get('elements', []))} ways to {out_path.name}")


if __name__ == "__main__":
    fetch_rail_geometries()
