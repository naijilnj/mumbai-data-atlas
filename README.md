# Mumbai Data Atlas (`mumbai-atlas`)

Open, validated geospatial and urban mobility datasets, reproducible pipelines, maps, and a unified Python library for the **Mumbai Metropolitan Region (MMR)**.

**Mumbai Atlas is a project under [Urbionic](https://github.com/naijilnj/mumbai-data-atlas), created and maintained by Naijil Aji.**

---

## Python Library (`mumbai_atlas` `v0.3.0`)

Install from PyPI (works out of the box and offline with a versioned, SHA-256-verified dataset bundle cached locally):

```bash
pip install mumbai-atlas
```

Or install locally in editable mode from this repository:

```bash
pip install -e .
```

### Quick Start

```python
from mumbai_atlas import MumbaiAtlas

atlas = MumbaiAtlas()

# Master Mumbai Suburban Railway Stations (Dataset #001 - 133 stations across 6 corridors)
stations = atlas.stations()

# Suburban Train Timetables by Railway (Dataset #002A & #002B)
wr_trains = atlas.trains(railway="western")   # 1,302 Western Railway trains
cr_trains = atlas.trains(railway="central")   # 1,818 Central Railway trains
all_trains = atlas.trains()                   # 3,120 combined suburban trains

# Scoped Railway Interface
western = atlas.railway("western")
western.trains(service_type="AC EMU")
western.stations()
western.schedule("93001")                     # Stop-by-stop Virar -> Dahanu Road schedule

central = atlas.railway("central")
central.trains(corridor="Harbour")
central.stations(interchange_only=True)
central.schedule("98901")                     # Panvel <-> Goregaon through-service via Vadala Road

# Headways, Direct Trains, Cross-Railway Routing & GTFS Export
atlas.headways("Bandra", start_time="08:00", end_time="10:00")
atlas.direct_trains("CCG", "BVI", after="08:00")
atlas.route("CCG", "CSMT", departure_time="09:00")  # Cross-railway via Dadar WR <-> CR bridge
atlas.export_gtfs("./mumbai_gtfs.zip", as_zip=True)

# Mumbai Transit Interchange Network (Dataset #003, v0.3.0)
atlas.networks()                                    # 18 MMR transit networks
atlas.interchanges(operational_only=True)           # 41 active interchange hubs (48 total)
atlas.interchange_connections(interchange="Dadar")  # WR + CR Main + Metro Line 3
```

Run the included example script:

```bash
python examples/quickstart.py
```

### Library Architecture

`mumbai_atlas` separates declarative dataset registration (`registry.py`) and strict-dtype cached loading (`loaders.py`) from the public query API (`MumbaiAtlas` and `Railway`), allowing future datasets (Metro, BEST buses, BMC wards, roads, multimodal interchanges) to plug in without breaking existing user code.

---

## Supported Datasets

| # | Folder | Dataset Title | Scope | Verified |
| :---: | :--- | :--- | :--- | :---: |
| **001** | [`mumbai_suburban/`](./mumbai_suburban/) | **Mumbai Suburban Railway Stations - Geospatial Dataset** | 133 stations · 6 corridors (10 branches) · 486 platforms (WR & CR) | `2026-11-29` |
| **002A** | [`mumbai_suburban_timetable_wr/`](./mumbai_suburban_timetable_wr/) | **Mumbai Western Railway Suburban Train Timetable - 2026** | 1,302 trains · 20,751 stops · 4 normalized CSVs + dictionary (`SWTT-78`, `v1.0.1`) | `2026-11-30` |
| **002B** | [`mumbai_suburban_timetable_cr/`](./mumbai_suburban_timetable_cr/) | **Mumbai Central Railway Suburban Train Timetable - 2026** | 1,818 trains · 32,094 stops · Main, Harbour, Trans-Harbour & Port Lines (`v1.0.0`) | `2026-12-01` |

---

## Featured Visuals

### Dataset #001 - Mumbai Suburban Railway Network (`mumbai_suburban/`)
![Mumbai Suburban Railway Network - Station & Corridor Atlas](./mumbai_suburban/visuals/mumbai_suburban_railway_map.png)

### Dataset #002A - Western Railway Timetable & Frequency Atlas (`mumbai_suburban_timetable_wr/`)
![Western Railway Mumbai Suburban Timetable 2026 - Operations & Frequency Atlas](./mumbai_suburban_timetable_wr/visuals/mumbai_wr_timetable_2026_analysis.png)

### Dataset #002B - Central Railway Timetable & Frequency Atlas (`mumbai_suburban_timetable_cr/`)
![Central Railway Mumbai Suburban Timetable 2026 - Operations & Frequency Atlas](./mumbai_suburban_timetable_cr/visuals/mumbai_cr_timetable_2026_analysis.png)

---

## Running Tests

```bash
# Run library tests + dataset pipeline tests
python -m pytest -v tests/ mumbai_suburban_timetable_wr/tests/ mumbai_suburban_timetable_cr/tests/
```

---

## License & Attribution

- **Datasets & Cartography:** [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) (incorporating public Indian Railways disclosures, data © OpenStreetMap contributors under ODbL, and Wikidata CC0).
- **Python Library (`mumbai_atlas`) & Pipeline Scripts:** MIT License.
