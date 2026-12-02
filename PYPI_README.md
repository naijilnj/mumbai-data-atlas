# mumbai-atlas

**Python library for the Mumbai Data Atlas** - open, validated geospatial and urban mobility datasets, reproducible pipelines, and a unified Python API for the Mumbai Metropolitan Region (MMR).

Mumbai Atlas is a project under **Urbionic**, created and maintained by **Naijil Aji** ([GitHub Repository](https://github.com/naijilnj/mumbai-data-atlas)).

---

## Installation

```bash
pip install mumbai-atlas
```

Starting in **`v0.2.0`** (and updated in **`v0.3.0`** with Dataset `#003`), `mumbai-atlas` ships with an explicitly versioned, SHA-256-verified dataset bundle covering Datasets `#001`, `#002A`, `#002B`, and `#003`. It works **out of the box and completely offline** after `pip install mumbai-atlas` without cloning the repository or setting environment variables. On first use, the bundle is verified and extracted once into your local user cache (`MUMBAI_ATLAS_CACHE_DIR` or OS cache directory).

Local repository checkouts and `MUMBAI_ATLAS_DATA_DIR` overrides remain fully supported (`MumbaiAtlas(data_root=...)` or `MumbaiAtlas(source="local" | "bundle" | "auto")`).

---

## Quick Start

```python
from mumbai_atlas import MumbaiAtlas

# Works out of the box after `pip install mumbai-atlas`
atlas = MumbaiAtlas()

# Master Mumbai Suburban Railway Stations (Dataset #001 - 133 stations across 6 corridors)
stations = atlas.stations()

# Suburban Train Timetables by Railway (Datasets #002A & #002B)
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

# Headways, Direct Trains, Multimodal Routing & GTFS Export
atlas.headways("Bandra", start_time="08:00", end_time="10:00")
atlas.direct_trains("CCG", "BVI", after="08:00")
atlas.route("CCG", "CSMT", departure_time="09:00")  # Cross-railway via Dadar WR <-> CR bridge
atlas.export_gtfs("./mumbai_gtfs.zip", as_zip=True)

# Mumbai Transit Interchange Network (Dataset #003, v0.3.0)
atlas.networks()                                    # 18 MMR transit networks (Rail, Metro, Monorail)
atlas.interchanges(operational_only=True)           # 41 active interchange hubs (48 total tracked)
atlas.interchange_connections(interchange="Dadar")  # WR + CR Main + Metro Line 3 connections
```

---

## Data Resolution & Reproducibility

When `MumbaiAtlas(source="auto")` initializes, it resolves datasets in this deterministic order:

1. Explicit `data_root=...` argument (`atlas.data_source == "explicit_path"`)
2. `MUMBAI_ATLAS_DATA_DIR` environment variable (`"env_data_dir"`)
3. Local `mumbai-data-atlas` repository checkout (`"local_repo"`)
4. Packaged versioned bundle verified via SHA-256 and cached locally (`"packaged_bundle"`)

You can also force the packaged bundle explicitly:

```python
atlas = MumbaiAtlas(source="bundle")
print(atlas.data_source)      # 'packaged_bundle'
print(atlas.bundle_info()["bundle_version"])  # '0.3.0'
```

---

## Public API Overview

- **`MumbaiAtlas(data_root=None, *, cache_dir=None, source="auto")`**
  - `.stations(line=None)` - Master geospatial station table (`Dataset #001`, 133 stations across 6 MMR corridors)
  - `.station_lines(line=None)` - Corridor/branch-level station sequence mapping (213 entries)
  - `.trains(railway=None, direction=None, corridor=None, service_type=None, origin=None, destination=None)` - Western (`"western"` / `"wr"`), Central (`"central"` / `"cr"`), or unified (`None`)
  - `.stop_times(railway, train_id=None, train_number=None, station=None)` - Stop-level schedules with full PDF page provenance
  - `.railway(name)` - Returns a scoped `Railway` interface (`"western"` or `"central"`)
  - `.departures(station, ...)` / `.headways(station, ...)` / `.hourly_frequency(station, ...)` - Unified WR/CR departure and headway analytics
  - `.direct_trains(origin, destination, ...)` - Direct 0-transfer trains across WR and/or CR
  - `.route(origin, destination, departure_time="08:00", max_transfers=1)` - Earliest-arrival 0/1-transfer routing across WR and CR (including shared hubs and Dadar `DDR <-> DR` bridge)
  - `.export_gtfs(output_path, railways=None, as_zip=False)` - Standards-compliant GTFS Static export (`agency.txt`, `stops.txt`, `routes.txt`, `calendar.txt`, `trips.txt`, `stop_times.txt`, `feed_info.txt`)
  - `.networks(mode=None, status=None)` / `.interchanges(...)` / `.interchange_connections(...)` / `.excluded_interchange_candidates()` - Mumbai Transit Interchange Network (`Dataset #003`, 18 networks, 48 hubs, 113 connections)
  - `.datasets()` / `.railways()` / `.bundle_info()` / `.data_source`

- **`Railway` (`atlas.railway("western")` / `atlas.railway("central")`)**
  - `.trains(...)`, `.stations(interchange_only=False)`, `.stop_times(...)`, `.service_notes(...)`
  - `.schedule(train_ref)` - Ordered stop-by-stop schedule by `train_id` or printed `train_number`
  - `.data_dictionary()`, `.metadata()`, `.validation_report()`

---

## Supported Datasets (`v0.3.0` Bundle)

- **Dataset `#001` (`v1.0.0`):** Mumbai Suburban Railway Stations - 133 stations across 6 corridors (Western, Central, Harbour, Trans-Harbour, Nerul-Uran, Vasai-Diva-Panvel)
- **Dataset `#002A` (`v1.0.1`):** Western Railway Suburban Train Timetable 2026 (`SWTT-78`) - 1,302 trains, 20,751 stops, 37 stations, 1,648 verbatim notes
- **Dataset `#002B` (`v1.0.0`):** Central Railway Suburban Train Timetable 2026 - 1,818 trains across Main, Harbour, Trans-Harbour & Port Lines, 32,094 stops, 97 stations, 596 verbatim notes
- **Dataset `#003` (`v1.0.0`):** Mumbai Transit Interchange Network (2026) - 18 transit networks, 48 physical interchange hubs, 113 connections (72/72 suburban rail FKs matched to Dataset `#001`), and 9 documented excluded proximity candidates

All timetable datasets follow strict archival non-imputation rules (zero fabricated arrival/halt times, zero inferred Fast/Slow or Daily labels, and 100% stop-level PDF document and page provenance).

---

## Author & License

- **Author:** Naijil Aji / Urbionic
- **Repository:** https://github.com/naijilnj/mumbai-data-atlas
- **Library License:** MIT License
- **Datasets License:** CC BY-SA 4.0
