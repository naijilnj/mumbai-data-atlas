# mumbai-atlas

**Python library for the Mumbai Data Atlas** - open, validated geospatial and urban mobility datasets, reproducible pipelines, and a unified Python API for the Mumbai Metropolitan Region (MMR).

Mumbai Atlas is a project under **Urbionic**, created and maintained by **Naijil Aji** ([GitHub Repository](https://github.com/naijilnj/mumbai-data-atlas)).

---

## Installation

```bash
pip install mumbai-atlas
```

> **Note for `v0.1.0`:** This initial release ships the lightweight library and API foundation. It automatically discovers datasets from a local clone of [`mumbai-data-atlas`](https://github.com/naijilnj/mumbai-data-atlas) or via the `MUMBAI_ATLAS_DATA_DIR` environment variable (or `MumbaiAtlas(data_root=...)`). A standalone versioned data backend with local caching is planned for `v0.2.0`.

---

## Quick Start

```python
from mumbai_atlas import MumbaiAtlas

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
```

---

## Public API Overview

- **`MumbaiAtlas(data_root=None)`**
  - `.stations(line=None)` - Master geospatial station table (`Dataset #001`, 133 stations across 6 MMR corridors)
  - `.station_lines(line=None)` - Corridor/branch-level station sequence mapping (213 entries)
  - `.trains(railway=None, direction=None, corridor=None, service_type=None, origin=None, destination=None)` - Western (`"western"` / `"wr"`), Central (`"central"` / `"cr"`), or unified (`None`)
  - `.stop_times(railway, train_id=None, train_number=None, station=None)` - Stop-level schedules with full PDF page provenance
  - `.railway(name)` - Returns a scoped `Railway` interface (`"western"` or `"central"`)
  - `.datasets()` / `.railways()` - Lists registered datasets and railway operators

- **`Railway` (`atlas.railway("western")` / `atlas.railway("central")`)**
  - `.trains(...)`, `.stations(interchange_only=False)`, `.stop_times(...)`, `.service_notes(...)`
  - `.schedule(train_ref)` - Ordered stop-by-stop schedule by `train_id` or printed `train_number`
  - `.data_dictionary()`, `.metadata()`, `.validation_report()`

---

## Supported Datasets (`v0.1.0`)

- **Dataset `#001` (`mumbai_suburban/`):** Mumbai Suburban Railway Stations - 133 stations across 6 corridors (Western, Central, Harbour, Trans-Harbour, Nerul-Uran, Vasai-Diva-Panvel)
- **Dataset `#002A` (`mumbai_suburban_timetable_wr/`):** Western Railway Suburban Train Timetable 2026 (`SWTT-78`, `v1.0.1`) - 1,302 trains, 20,751 stops, 37 stations, 1,648 verbatim notes
- **Dataset `#002B` (`mumbai_suburban_timetable_cr/`):** Central Railway Suburban Train Timetable 2026 (`v1.0.0`) - 1,818 trains across Main, Harbour, Trans-Harbour & Port Lines, 32,094 stops, 97 stations, 596 verbatim notes

All timetable datasets follow strict archival non-imputation rules (zero fabricated arrival/halt times, zero inferred Fast/Slow or Daily labels, and 100% stop-level PDF document and page provenance).

---

## Author & License

- **Author:** Naijil Aji / Urbionic
- **Repository:** https://github.com/naijilnj/mumbai-data-atlas
- **Library License:** MIT License
- **Datasets License:** CC BY-SA 4.0
