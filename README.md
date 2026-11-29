# Mumbai Data Atlas

Open, validated geospatial and urban mobility datasets, reproducible pipelines, and maps for the **Mumbai Metropolitan Region (MMR)** — curated under the **Urbionic** open-data initiative.

Each dataset lives in its own self-contained folder with reproducible ingestion/validation scripts, processed machine-readable tables, a Kaggle publication bundle, and cartographic outputs.

---

## Datasets

| # | Folder | Dataset Title | Scope | Verified |
| :---: | :--- | :--- | :--- | :---: |
| **001** | [`mumbai_suburban/`](./mumbai_suburban/) | **Mumbai Suburban Railway Stations — Geospatial Dataset** | 133 stations · 6 corridors (10 branches) · 486 platforms (WR & CR) | `2026-11-29` |

---

## Featured Preview — Dataset #001 (`mumbai_suburban/`)

![Mumbai Suburban Railway Network — Station & Corridor Atlas](./mumbai_suburban/visuals/mumbai_suburban_railway_map.png)

### Quick Links (`mumbai_suburban/`)
- **Primary Station Dataset (`133` rows):** [`mumbai_suburban/data/processed/mumbai_suburban_stations.csv`](./mumbai_suburban/data/processed/mumbai_suburban_stations.csv)
- **Corridor Sequence & Topology (`213` rows):** [`mumbai_suburban/data/processed/mumbai_suburban_station_lines.csv`](./mumbai_suburban/data/processed/mumbai_suburban_station_lines.csv)
- **Validation Report:** [`mumbai_suburban/data/processed/validation_report.json`](./mumbai_suburban/data/processed/validation_report.json)
- **Kaggle Publication Bundle & Data Dictionary:** [`mumbai_suburban/kaggle/`](./mumbai_suburban/kaggle/)
- **Interactive Leaflet Map:** [`mumbai_suburban/visuals/mumbai_suburban_railway_interactive.html`](./mumbai_suburban/visuals/mumbai_suburban_railway_interactive.html)
- **Reproducible Pipeline (`Python 3.10+`):** [`mumbai_suburban/scripts/`](./mumbai_suburban/scripts/)

---

## License & Attribution

- **Datasets & Cartography:** [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) (incorporating data © OpenStreetMap contributors under ODbL, Wikidata CC0, and public Indian Railways disclosures).
- **Pipeline Scripts:** MIT License.
