# Mumbai Suburban Railway Stations — Geospatial Dataset (`mumbai_suburban`)

**Urbionic Dataset #001** · Standardized station coordinates, CRIS station codes, active platform counts, corridor sequences, and source provenance across the Mumbai Suburban Railway network.

![Mumbai Suburban Railway Network Map](./visuals/mumbai_suburban_railway_map.png)

---

## Directory Structure

```text
mumbai_suburban/
├── data/
│   ├── raw/          # Cached OpenStreetMap, Wikidata, Wikipedia & IR snapshots
│   ├── interim/      # Cross-matching & infobox/geometry audit artifacts
│   └── processed/    # Final validated CSVs + validation_report.json
├── kaggle/           # Ready-to-upload Kaggle dataset bundle & full data dictionary
├── scripts/          # End-to-end reproducible Python pipeline (01 → 06)
└── visuals/          # 300-DPI static poster map (PNG) + interactive Leaflet map (HTML)
```

---

## Key Outputs

- **Primary Station Table (`133` stations):** [`data/processed/mumbai_suburban_stations.csv`](./data/processed/mumbai_suburban_stations.csv)
- **Corridor Stop Sequence (`213` stops across 10 branches):** [`data/processed/mumbai_suburban_station_lines.csv`](./data/processed/mumbai_suburban_station_lines.csv)
- **Full Data Dictionary & Methodology:** [`kaggle/README.md`](./kaggle/README.md)
- **Automated QA Summary:** [`data/processed/validation_report.json`](./data/processed/validation_report.json)
- **Static Map (300 DPI):** [`visuals/mumbai_suburban_railway_map.png`](./visuals/mumbai_suburban_railway_map.png)
- **Interactive HTML Explorer:** [`visuals/mumbai_suburban_railway_interactive.html`](./visuals/mumbai_suburban_railway_interactive.html)

---

## Reproducing the Dataset

Requires Python `3.10+` and `matplotlib` (all ingestion, matching, and CSV validation scripts use the Python standard library):

```bash
# 1–3. Optional: re-fetch live upstream snapshots (cached in data/raw/)
python mumbai_suburban/scripts/01_fetch_sources.py
python mumbai_suburban/scripts/01b_fetch_wikidata_and_osm_platforms.py
python mumbai_suburban/scripts/01c_fetch_map_geometries.py

# 4. Cross-match entities & extract platform signals
python mumbai_suburban/scripts/02_inspect_raw_matches.py
python mumbai_suburban/scripts/03_extract_osm_and_wiki_platforms.py
python mumbai_suburban/scripts/03b_parse_cached_wiki_and_osm.py

# 5. Build CSVs & run strict geospatial/schema validation
python mumbai_suburban/scripts/04_build_and_validate_dataset.py

# 6. Render static 300-DPI map & interactive HTML explorer
python mumbai_suburban/scripts/05_generate_map.py
python mumbai_suburban/scripts/06_generate_interactive_map.py
```
