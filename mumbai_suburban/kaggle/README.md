# Mumbai Suburban Railway Stations — Geospatial Dataset

**Urbionic Dataset #001** · *Standardized station locations, CRIS station codes, platform counts, corridor sequences, and provenance for the Mumbai Suburban Railway network.*

---

## 1. Overview

The **Mumbai Suburban Railway** is one of the busiest commuter rail systems in the world, spanning over 450+ route kilometres across the Mumbai Metropolitan Region (MMR) and operated jointly by Indian Railways' **Western Railway (WR)** and **Central Railway (CR)** zones.

Despite its scale, open machine-readable datasets of Mumbai's suburban rail network often suffer from missing outer-corridor stations, outdated station codes, conflated dual-zone hubs (such as Dadar Western vs. Dadar Central), unverified platform counts, or broken sequential ordering across branched lines.

This dataset provides a clean, validated, graph-ready geospatial reference of **all 133 operational stations** across **6 suburban corridors (10 operational branches)**, complete with per-record data provenance and confidence ratings.

---

## 2. Geographic & Operational Coverage

| Corridor (`line`) | Operational Branches (`corridor_branch`) | Operating Zone | Primary Stations | Notes |
| :--- | :--- | :--- | :---: | :--- |
| **Western** | `Churchgate - Dahanu Road` | Western (`Mumbai WR`) | 37 | Full suburban extent up to Dahanu Road (`DRD`) |
| **Central** | `CSMT - Kasara`, `CSMT - Khopoli` | Central (`Mumbai CR`) | 51 | Trunk (`CSMT–Kalyan`, 26) + NE (`Kasara`, 11) + SE (`Khopoli`, 14) |
| **Harbour** | `CSMT - Panvel`, `CSMT - Goregaon` | Central & Western | 22 *(unique)* | 25 stops on Panvel branch; 18 stops on Goregaon branch |
| **Trans-Harbour** | `Thane - Vashi`, `Thane - Panvel` | Central (`Mumbai CR`) | 6 *(unique)* | Includes `Digha Gaon (DIGH)` commissioned Jan 2024 |
| **Nerul-Uran** *(Port Line)* | `Nerul - Uran`, `CBD Belapur - Uran` | Central (`Mumbai CR`) | 8 *(unique)* | Full Uran corridor including `Targhar (TRGR)` & `Gavhan (GAVN)` |
| **Vasai-Diva-Panvel** | `Vasai Road - Panvel` | Western & Central | 9 *(unique)* | Orbital suburban/MEMU link connecting WR, CR Main, and Harbour |

- **Total Unique Railway Stations:** `133` (`37` Western Railway · `96` Central Railway)
- **Total Sequential Corridor Stop Records:** `213` across `10` branches
- **Total Active Passenger Platforms:** `486`
- **Bounding Box (WGS84):** `18.7885°N – 19.9915°N`, `72.7434°E – 73.4736°E`

---

## 3. Files in This Dataset

### `mumbai_suburban_stations.csv` *(133 rows — Primary Station Table)*
One row per distinct Indian Railways station complex.

| Column | Type | Description | Example |
| :--- | :--- | :--- | :--- |
| `station_id` | `string` | Stable Urbionic primary key (`MSR001`–`MSR133`) | `MSR009` |
| `station_name` | `string` | Official / standard English station name | `Dadar (Western)` |
| `station_code` | `string` | Official Indian Railways (CRIS) station code | `DDR` |
| `railway_zone` | `string` | Operating Indian Railways zone (`Western` or `Central`) | `Western` |
| `division` | `string` | Operating railway division (`Mumbai WR` or `Mumbai CR`) | `Mumbai WR` |
| `line` | `string` | Primary suburban corridor assignment | `Western` |
| `lines_served` | `string` | Semicolon-delimited list of all corridors serving the station | `Central; Harbour` |
| `station_sequence` | `integer` | Sequential position (`1..N`) along the station's primary `line` | `9` |
| `latitude` | `float` | Station centroid latitude in decimal degrees (`EPSG:4326` / WGS84) | `19.019227` |
| `longitude` | `float` | Station centroid longitude in decimal degrees (`EPSG:4326` / WGS84) | `72.842848` |
| `platform_count` | `integer` | Verified count of active passenger platforms at the station | `7` |
| `is_interchange` | `boolean` | `True` if multiple suburban corridors/branches or WR↔CR complexes connect | `True` |
| `is_terminus` | `boolean` | `True` if the station is an origin/outer terminal of a corridor branch | `False` |
| `platform_count_source` | `string` | Specific provenance for `platform_count` | `OSM Platform Geometry + WR/CR 2024 Renumbering Release (Platforms 1-7)` |
| `source` | `string` | Upstream authoritative/open sources corroborated for the record | `Indian Railways (WR/CR); OpenStreetMap; Wikidata` |
| `source_url` | `string` | Direct reference URL (OpenStreetMap element or Wikidata entity) | `https://www.openstreetmap.org/node/...` |
| `confidence` | `string` | Verification confidence tier (`High` or `Medium`) | `High` |
| `last_verified` | `date` | ISO-8601 date of most recent verification | `2026-11-29` |

---

### `mumbai_suburban_station_lines.csv` *(213 rows — Corridor Sequence & Graph Table)*
Normalized stop-by-stop ordering along all 10 operational branches. Because interchange stations (such as `Kurla`, `Vadala Road`, `Thane`, `Vashi`, `Nerul`, `Diva Junction`, and `Panvel`) sit at different sequential positions on different lines, this companion table preserves exact network topology for routing and graph analysis.

| Column | Type | Description |
| :--- | :--- | :--- |
| `line` | `string` | Corridor name (`Western`, `Central`, `Harbour`, `Trans-Harbour`, `Nerul-Uran`, `Vasai-Diva-Panvel`) |
| `corridor_branch` | `string` | Specific origin–destination branch (e.g., `CSMT - Kasara`, `CSMT - Khopoli`, `Thane - Vashi`) |
| `station_sequence` | `integer` | Exact `1..N` stop sequence along `corridor_branch` |
| `station_id` | `string` | Foreign key to `mumbai_suburban_stations.csv` |
| `station_code` | `string` | Official CRIS station code |
| `station_name` | `string` | Official station name |
| `railway_zone` | `string` | `Western` or `Central` |
| `latitude` | `float` | WGS84 decimal latitude |
| `longitude` | `float` | WGS84 decimal longitude |
| `distance_from_prev_km` | `float` | Great-circle (Haversine) distance in km from the preceding stop on the branch (`0.000` at origin) |
| `is_interchange` | `boolean` | Interchange flag |
| `is_terminus` | `boolean` | Branch origin/terminus flag |

---

## 4. Sources & Provenance

1. **Indian Railways — Western Railway (WR) & Central Railway (CR):** Official suburban network rosters, CRIS station codes, divisional boundaries (`Mumbai WR` vs. `Mumbai CR`), Dadar platform renumbering notices, and commissioning releases for MUTP corridors (`Digha Gaon`, `Targhar`, `Gavhan`, `Uran`).
2. **OpenStreetMap (`railway=station`, `railway=halt`, `railway=platform`):** Primary coordinate reference (`EPSG:4326`) and physical platform polygon/edge `ref` geometry verification via Overpass API (© OpenStreetMap contributors, ODbL).
3. **Wikidata & English Wikipedia Station Infoboxes:** Cross-validation layer for `P296` station codes, `P625` coordinates, `P1103` / infobox platform counts, and historical renamings (`Prabhadevi`, `Ram Mandir`, `Seawoods-Darave-Karave`, `Shematikhar`).
4. **DataMeet Indian Railways Repository:** Cross-check against open Indian Railways station master coordinates and codes.

---

## 5. Methodology & Engineering Decisions

1. **Dual-Zone Complexes (`Dadar` & `Prabhadevi–Parel`):**
   - **Dadar Western (`DDR`, 7 platforms)** and **Dadar Central (`DR`, 7 platforms)** are legally distinct stations under separate Indian Railways zones. Combining them into a single row corrupts `station_code`, `railway_zone`, and `station_sequence`. Both are retained as distinct rows with `is_interchange = True` (totaling 14 platforms across the unified 1–14 numbering scheme).
   - Similarly, **Prabhadevi (`PBHD`)** on WR and **Parel (`PR`)** on CR are connected via an integrated foot-overbridge interchange and are both flagged with `is_interchange = True`.
2. **Platform Count Accounting (`platform_count`):**
   - Counts reflect **active passenger platforms** within the station complex.
   - At dual suburban/mainline terminals (**CSMT**: `18` [7 suburban + 11 mainline]; **Mumbai Central `MMCT`**: `9` [4 suburban + 5 mainline]; **Panvel `PNVL`**: `7`), total passenger platforms in the complex are reported, while physically separate outstation termini with distinct station codes (**Bandra Terminus `BDTS`** and **Lokmanya Tilak Terminus `LTT`**) are excluded from the suburban dataset.
   - Disused or uncommissioned platforms (**Mankhurd `MNKD`**: 2 active, 2 retired; **Digha Gaon `DIGH`**: 2 active, 2 built for future corridors) record only active platforms (`2`) and document the distinction in `platform_count_source`.
3. **Station Naming Policy:**
   - Station names follow **currently gazetted Indian Railways operational names** as of `2026-11-29` (e.g., `Prabhadevi`, `Chhatrapati Shivaji Maharaj Terminus`, `Shematikhar`, `Seawoods-Darave-Karave`). State-proposed renamings awaiting final Union Ministry / Indian Railways gazette notification (such as *Currey Road → Lalbaug* or *Marine Lines → Mumbadevi*) are not prematurely applied.
4. **Geospatial Quality Assurance:**
   - Every station coordinate was validated against MMR bounding constraints and sequential Haversine inter-station spacing along all 10 branches (`0.35 km – 12.5 km` threshold), confirming zero coordinate transpositions or substring-matching errors.

---

## 6. Limitations & Scope (v1)

- **Excluded from v1 by design:** Ridership/footfall, train timetables/headways, fare zones, Mumbai Metro / Monorail / BEST bus layers, and under-construction corridors not yet in commercial passenger service (such as the upcoming *Panvel–Karjat* suburban chord, *Chikhloli*, and the *Goregaon–Borivali* Harbour extension).
- **Inter-station distances** in `mumbai_suburban_station_lines.csv` are great-circle (Haversine) distances between station centroids rather than exact track-chainage kilometres.

---

## 7. License & Attribution

Published under **CC BY-SA 4.0** (compatible with OpenStreetMap ODbL attribution requirements). Geographic coordinates and platform geometry checks incorporate data **© OpenStreetMap contributors** available under the Open Database License (ODbL).

- **Curated by:** Urbionic — Open Urban Mobility Data Initiative
- **Dataset ID:** Urbionic Dataset `#001`
- **Last Verified:** `2026-11-29`
