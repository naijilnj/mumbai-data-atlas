"""Fetch Wikidata Mumbai Suburban Railway station records (codes, coords, platform counts)
and OSM railway route relations + platform elements for cross-validation.
"""

from __future__ import annotations

import json
from pathlib import Path
import urllib.parse
import urllib.request

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"
WIKIDATA_DIR = RAW_DIR / "wikidata"
OSM_DIR = RAW_DIR / "osm"

HEADERS = {
    "User-Agent": "UrbionicDatasetBuilder/1.0 (https://github.com/urbionic; open-data research)",
    "Accept": "application/sparql-results+json, application/json",
}


def fetch_wikidata_stations() -> None:
    WIKIDATA_DIR.mkdir(parents=True, exist_ok=True)
    sparql = """
    SELECT ?station ?stationLabel ?code ?coord ?platforms ?lineLabel ?zoneLabel ?opened WHERE {
      {
        ?station wdt:P361* wd:Q1364346 .
      } UNION {
        ?station wdt:P16 wd:Q1364346 .
      } UNION {
        ?station wdt:P81/wdt:P361* wd:Q1364346 .
      } UNION {
        ?station wdt:P31/wdt:P279* wd:Q55488 ;
                 wdt:P17 wd:Q668 ;
                 wdt:P625 ?coord .
        FILTER(geof:latitude(?coord) >= 18.75 && geof:latitude(?coord) <= 20.05 &&
               geof:longitude(?coord) >= 72.70 && geof:longitude(?coord) <= 73.58)
      }
      OPTIONAL { ?station wdt:P296 ?code . }
      OPTIONAL { ?station wdt:P625 ?coord . }
      OPTIONAL { ?station wdt:P1103 ?platforms . }
      OPTIONAL { ?station wdt:P81 ?line . }
      OPTIONAL { ?station wdt:P137 ?zone . }
      OPTIONAL { ?station wdt:P1619 ?opened . }
      SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
    }
    """
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode(
        {"query": sparql, "format": "json"}
    )
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read())
    bindings = data.get("results", {}).get("bindings", [])
    out_path = WIKIDATA_DIR / "mmr_wikidata_stations.json"
    out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"[Wikidata] Saved {len(bindings)} rows to {out_path.name}")


def fetch_osm_routes_and_rail() -> None:
    OSM_DIR.mkdir(parents=True, exist_ok=True)
    overpass_query = """
    [out:json][timeout:90];
    (
      relation["route"="train"]["network"~"Mumbai",i](18.75,72.70,20.05,73.58);
      relation["public_transport"="stop_area_group"](18.75,72.70,20.05,73.58);
    );
    out body;
    """
    data = urllib.parse.urlencode({"data": overpass_query}).encode("utf-8")
    req = urllib.request.Request(
        "https://overpass-api.de/api/interpreter",
        data=data,
        headers={"User-Agent": HEADERS["User-Agent"]},
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        parsed = json.loads(resp.read())
    out_path = OSM_DIR / "mmr_railway_routes_overpass.json"
    out_path.write_text(json.dumps(parsed, indent=2), encoding="utf-8")
    print(f"[OSM Routes] Saved {len(parsed.get('elements', []))} route relations.")


if __name__ == "__main__":
    fetch_wikidata_stations()
    fetch_osm_routes_and_rail()
