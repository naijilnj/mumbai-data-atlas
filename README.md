# Mumbai Data Atlas

Open, validated geospatial and urban mobility datasets, reproducible pipelines, and maps for the **Mumbai Metropolitan Region (MMR)** — curated under the **Urbionic** open-data initiative.

Each dataset lives in its own self-contained folder with reproducible ingestion/validation scripts, processed machine-readable tables, a Kaggle publication bundle, and analytical visualizations.

---

## Datasets

| # | Folder | Dataset Title | Scope | Verified |
| :---: | :--- | :--- | :--- | :---: |
| **001** | [`mumbai_suburban/`](./mumbai_suburban/) | **Mumbai Suburban Railway Stations — Geospatial Dataset** | 133 stations · 6 corridors (10 branches) · 486 platforms (WR & CR) | `2026-11-29` |
| **002A** | [`mumbai_suburban_timetable_wr/`](./mumbai_suburban_timetable_wr/) | **Mumbai Western Railway Suburban Train Timetable — 2026** | 1,302 trains · 20,751 stops · 4 normalized CSVs + dictionary (`SWTT-78`) | `2026-11-30` |
| **002B** | [`mumbai_suburban_timetable_cr/`](./mumbai_suburban_timetable_cr/) | **Mumbai Central Railway Suburban Train Timetable — 2026** | 1,818 trains · 32,094 stops · Main, Harbour, Trans-Harbour & Port Lines | `2026-12-01` |

---

## Featured Visuals

### Dataset #001 — Mumbai Suburban Railway Network (`mumbai_suburban/`)
![Mumbai Suburban Railway Network — Station & Corridor Atlas](./mumbai_suburban/visuals/mumbai_suburban_railway_map.png)

### Dataset #002A — Western Railway Timetable & Frequency Atlas (`mumbai_suburban_timetable_wr/`)
![Western Railway Mumbai Suburban Timetable 2026 — Operations & Frequency Atlas](./mumbai_suburban_timetable_wr/visuals/mumbai_wr_timetable_2026_analysis.png)

### Dataset #002B — Central Railway Timetable & Frequency Atlas (`mumbai_suburban_timetable_cr/`)
![Central Railway Mumbai Suburban Timetable 2026 — Operations & Frequency Atlas](./mumbai_suburban_timetable_cr/visuals/mumbai_cr_timetable_2026_analysis.png)

---

## License & Attribution

- **Datasets & Cartography:** [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) (incorporating public Indian Railways disclosures, data © OpenStreetMap contributors under ODbL, and Wikidata CC0).
- **Pipeline Scripts:** MIT License.
