# Mumbai Western Railway Suburban Train Timetable — 2026 (`SWTT-78`)

**Urbionic Dataset #002A** · *Strict-provenance, normalized train-by-station schedules (`trains.csv`, `stop_times.csv`, `stations.csv`, `service_notes.csv`, and `data_dictionary.csv`) extracted from Western Railway's official Mumbai Suburban Timetable effective `1 May 2026`.*

> **Important Operational Scope Notice:** This dataset represents **scheduled public timetable information (`SWTT-78`, w.e.f. `2026-05-01`)**, **not** real-time train running, live delays, or dynamic platform assignments.

---

## 1. Overview

Western Railway's Mumbai Suburban corridor (**Churchgate – Virar – Dahanu Road**) operates over 1,300 daily Electric Multiple Unit (EMU) services. Official schedules are published exclusively as multi-page `Station × Train` matrix PDFs where skipped stations, mid-column red-text annotations, post-midnight wraparounds, and separate Dahanu Road extension tables prevent direct computational analysis.

This dataset converts all **5 official Western Railway `SWTT-78` PDF schedules** into a normalized 4-table relational model designed for Python/Pandas analysis, GIS joining (via **Urbionic Dataset `#001`**), headway/frequency modeling, visualization, and future GTFS conversion — while adhering to **strict archival non-imputation rules** (zero fabricated arrival times, zero inferred `Fast`/`Slow` labels, and verbatim preservation of all source annotations).

---

## 2. Coverage & Timetable Validity

- **Operator:** Western Railway (Indian Railways — Mumbai Central Division)
- **Corridor:** Western Line (`Churchgate [CCG]` ↔ `Dahanu Road [DRD]`, all `37` stations)
- **Timetable Edition:** Suburban Working / Public Time Table No. `78` (**`SWTT-78`**)
- **Effective From:** **`2026-05-01`** (`data_extracted_on`: `2026-11-30`)
- **Scale:** **`1,302` scheduled services** (`664` Down / Northbound · `638` Up / Southbound) · **`20,751` stop records** · **`37` stations** · **`145` AC EMU services** (`73` Down · `72` Up) · **`42` Dahanu Road services** (`21` Down · `21` Up)

---

## 3. Authoritative Source & Provenance

All records originate from **Western Railway's official Mumbai Suburban Time Table portal** (`https://wr.indianrailways.gov.in/offerings/custom/Mumbai%20Suburban/preview/523`), verified with SHA-256 cryptographic hashes in `source_manifest.json`:

1. `wr_ptt78_dn_2026-05-01.pdf` (`45` pages — Down Main Line Suburban PTT)
2. `wr_ptt78_up_2026-05-01.pdf` (`50` pages — Up Main Line Suburban PTT)
3. `wr_ptt78_dn_ac_2026-05-01.pdf` (`6` pages — Down AC EMU PTT, 100% cross-validation match)
4. `wr_ptt78_up_ac_2026-05-01.pdf` (`6` pages — Up AC EMU PTT, 100% cross-validation match)
5. `wr_ptt78_dahanu_2026-05-01.pdf` (`2` pages — Dahanu Road EMU Services PTT-78)

Every row in `trains.csv`, `stop_times.csv`, and `service_notes.csv` carries `source`, `source_document` (exact PDF filename), and `timetable_effective_from`. Station coordinates, CRIS codes, and `MSR001`–`MSR037` keys link directly to **Urbionic Dataset `#001` (`Mumbai Suburban Railway Stations — Geospatial Dataset`)**.

---

## 4. Dataset Files (`5` CSVs + Metadata)

| File | Grain | Description |
| :--- | :--- | :--- |
| **`trains.csv`** | `1` row / train (`1,302` rows) | Service-level metadata: `train_id`, `train_number`, origin/destination, `direction`, explicit `service_type`, `coach_type`, `coach_count` (`12`/`15`), explicit `service_days`, `stops_count`, `stations_in_span_count`, `notes`, and PDF page provenance. |
| **`stop_times.csv`** | `1` row / `train × station` (`20,751` rows) | Normalized stop schedule: `train_id`, `train_number`, `stop_sequence`, `station_sequence`, `station_id`, `station_name`, `station_code`, `arrival_time`, `departure_time`, `halt_minutes`, and provenance. |
| **`stations.csv`** | `1` row / station (`37` rows) | Western Line station master mapped from Urbionic Dataset `#001` (`MSR001`–`MSR037`) with `latitude`, `longitude`, `platform_count`, `pdf_station_labels`, `sequence_down` (`1..37`), and `sequence_up` (`1..37`). |
| **`service_notes.csv`** | `1` row / annotation | Verbatim source annotations (`12 CAR`, `15 CAR`, `Air Condition`, `ON SAT & SUN NON AC`, `NOT ON SUN ONLY`, `NOT ON SUN & HOLIDAY`, `Ladies Special`, `Passing`, `ETY TO`, and audited source anomalies). |
| **`data_dictionary.csv`** | `1` row / schema field (`57` fields) | Complete machine-readable column dictionary (`column_name`, `dataset_file`, `data_type`, `description`, `example`, `nullable`, `source`). |

---

## 5. Methodology & Strict Non-Imputation Rules

1. **Page-Calibrated Coordinate Banding (`pdfplumber`):** Because fast services leave blank vertical gaps without horizontal row gridlines, splitting cells by newline misaligns stops. Our parser calibrates the 29 exact station `y_center` coordinates from Column 0 on every page and maps each timestamp strictly within `±7 pt` of its station row.
2. **Zero Fabricated Arrival / Halt Times:** Western Railway's public timetables print a single timestamp per station. Rather than copying departure times into `arrival_time`, `arrival_time` is populated only at the terminating station (`departure_time` at origin and en-route stops), and `halt_minutes` is left `NULL` unless separate arrival/departure timestamps are explicitly printed.
3. **Zero Inferred `Fast` / `Slow` or `Daily` Values:** Inspection of PDF vector text/fonts confirms WR does not print `"Fast"` or `"Slow"` labels. Accordingly, `service_type` records only explicit designations (`Suburban EMU`, `AC EMU`, `Ladies Special EMU`, `Dahanu Road EMU`), while `trains.csv` provides factual `stops_count` and `stations_in_span_count` so analysts can filter all-stop vs. skip-stop runs transparently. Similarly, unannotated `service_days` columns remain `NULL`.

---

## 6. Validation & Audited Source-PDF Anomalies

Automated validation checks (`0` duplicate primary keys, `0` unknown stations, `0` out-of-order sequences, `100%` AC standalone PDF match) caught **three clerical anomalies inside Western Railway's official PDFs**, handled transparently without silent overwriting:

1. **Unformatted Excel Float (`wr_ptt78_up_2026-05-01.pdf`, Page 26, Train `90534` at `Prabhadevi`):** Official PDF prints `0.6715` (`= 967/1440 = 16:07`, a 1-hour entry typo between `Dadar 15:04` and `Lower Parel 15:09`). Omitted from `stop_times.csv` (never fabricated) and logged in `service_notes.csv` (`source_parse_anomaly`).
2. **Non-Monotonic Printed Time (`wr_ptt78_up_2026-05-01.pdf`, Page 13, Train `90280` at `Mira Road`):** Official PDF prints `09:26` between `Bhayandar 09:13`, `Dahisar 09:23`, and `Borivali 09:28`. Preserved verbatim (`09:26`) in `stop_times.csv` and flagged in `notes` and `service_notes.csv` (`source_time_anomaly`).
3. **Duplicate Printed Train Header (`wr_ptt78_up_2026-05-01.pdf`, Pages 23 & 28, Train `92218`):** Two distinct afternoon 15-car Up services (`12:13` ex-Virar vs. `14:47` ex-Borivali) share the printed header `92218`. Both preserve `train_number = 92218` and are uniquely keyed via `train_id` (`duplicate_train_header`).

---

## 7. Limitations & Future Work

- **Scope (`#002A`):** Covers Western Railway Main Line suburban & AC EMU services (`Churchgate – Dahanu Road`). Central Railway (`Central Main`, `Harbour`, `Trans-Harbour`, `Nerul–Uran`, `Vasai–Diva–Panvel`) and WR Harbour services are scoped for **Dataset `#002B`**.
- **En-Route Early Departure Rule:** Per Western Railway's official notice, suburban trains may depart en-route stations up to 3 minutes ahead of the printed time, whereas originating departures strictly follow the printed timestamp.
- **Future Work:** GTFS feed export (`agency.txt`, `routes.txt`, `trips.txt`, `stop_times.txt`, `calendar.txt`), Central/Harbour timetable integration (`#002B`), and temporal accessibility / graph travel-time modeling across Mumbai.

---

## 8. License & Citation

Published under **CC BY-SA 4.0**. Compiled from publicly published Western Railway (Indian Railways) suburban timetable documents (`SWTT-78`) and linked to Urbionic Dataset `#001`.

```text
Naijil Aji / Urbionic (2026). Mumbai Western Railway Suburban Train Timetable — 2026 (Urbionic Dataset #002A, v1.0.0). Mumbai Data Atlas.
```
