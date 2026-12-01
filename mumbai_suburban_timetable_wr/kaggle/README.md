# Mumbai Western Railway Suburban Train Timetable - 2026 (`SWTT-78`, `v1.0.1`)

**Urbionic Dataset #002A** · *Strict-provenance, normalized train-by-station schedules (`trains.csv`, `stop_times.csv`, `stations.csv`, `service_notes.csv`, `data_dictionary.csv`, and validation reports) extracted from Western Railway's official Mumbai Suburban Timetable effective `1 May 2026`.*

> **Important Operational Scope Notice:** This dataset represents **scheduled public timetable information (`SWTT-78`, w.e.f. `2026-05-01`)**, **not** real-time train running, live delays, or dynamic platform assignments.

---

## 1. Overview

Western Railway's Mumbai Suburban corridor (**Churchgate – Virar – Dahanu Road**) operates over 1,300 daily Electric Multiple Unit (EMU) services. Official schedules are published exclusively as multi-page `Station × Train` matrix PDFs where skipped stations, mid-column annotations, post-midnight wraparounds, and separate Dahanu Road extension tables prevent direct computational analysis.

This dataset converts all **5 official Western Railway `SWTT-78` PDF schedules** into a normalized 4-table relational model designed for Python/Pandas analysis, GIS joining (via **Urbionic Dataset `#001`**), headway/frequency modeling, visualization, and future GTFS conversion - while adhering to **strict archival non-imputation rules** (`0` fabricated arrival times, `0` inferred `Fast`/`Slow` labels, `0` renamed train numbers, and `100%` stop-level document + page provenance).

---

## 2. Coverage & Timetable Validity

- **Operator:** Western Railway (Indian Railways - Mumbai Central Division)
- **Corridor:** Western Line (`Churchgate [CCG]` ↔ `Dahanu Road [DRD]`, all `37` stations)
- **Timetable Edition:** Suburban Working / Public Time Table No. `78` (**`SWTT-78`**)
- **Dataset Version:** **`1.0.1`** (`timetable_effective_from`: `2026-05-01`, `data_extracted_on`: `2026-11-30`)
- **Validation Status:** **`PASS_WITH_DOCUMENTED_SOURCE_ANOMALIES`** (`unresolved_parser_errors = 0`)
- **Scale:** **`1,302` scheduled services** (`664` Down / Northbound · `638` Up / Southbound) · **`20,751` stop records** · **`37` stations** · **`1,648` service notes** · **`145` AC EMU services** (`73` Down · `72` Up) · **`42` Dahanu Road services** (`21` Down · `21` Up)

---

## 3. Authoritative Source & Stop-Level Provenance

All records originate from **Western Railway's official Mumbai Suburban Time Table portal** (`https://wr.indianrailways.gov.in/offerings/custom/Mumbai%20Suburban/preview/523`), verified with SHA-256 cryptographic hashes in `source_manifest.json`:

1. `wr_ptt78_dn_2026-05-01.pdf` (`45` pages - Down Main Line Suburban PTT)
2. `wr_ptt78_up_2026-05-01.pdf` (`50` pages - Up Main Line Suburban PTT)
3. `wr_ptt78_dn_ac_2026-05-01.pdf` (`6` pages - Down AC EMU PTT, 100% cross-validation match)
4. `wr_ptt78_up_ac_2026-05-01.pdf` (`6` pages - Up AC EMU PTT, 100% cross-validation match)
5. `wr_ptt78_dahanu_2026-05-01.pdf` (`2` pages - Dahanu Road EMU Services PTT-78)

Every row in `trains.csv`, `stop_times.csv`, and `service_notes.csv` carries complete four-field provenance: `source`, `source_document` (exact PDF filename), `source_page` (exact 1-based page number where that stop/annotation is printed), and `timetable_effective_from`. Station coordinates, CRIS codes, and `MSR001`–`MSR037` keys link directly to **Urbionic Dataset `#001` (`Mumbai Suburban Railway Stations - Geospatial Dataset`)**.

---

## 4. Dataset Files & Key Field Definitions

| File | Grain | Description |
| :--- | :--- | :--- |
| **`trains.csv`** | `1` row / service (`1,302` rows) | Service-level metadata, stop/span counts, explicit rolling stock & day restrictions, and PDF provenance. |
| **`stop_times.csv`** | `1` row / `train_id × station_code` (`20,751` rows) | Normalized stop schedule with `arrival_time`, `departure_time`, `halt_minutes`, and stop-level `source_document` + `source_page`. |
| **`stations.csv`** | `1` row / station (`37` rows) | Western Line station master mapped from Urbionic Dataset `#001` (`MSR001`–`MSR037`) with coordinates, `pdf_station_labels`, `sequence_down` (`1..37`), and `sequence_up` (`1..37`). |
| **`service_notes.csv`** | `1` row / annotation (`1,648` rows) | Verbatim source annotations (`12 CAR`, `15 CAR`, `Air Condition`, `ON SAT & SUN NON AC`, `NOT ON SUN ONLY`, `NOT ON SUN & HOLIDAY`, `Ladies Special`, `Passing`, `ETY TO`, and audited source anomalies). |
| **`data_dictionary.csv`** | `1` row / schema field (`60` fields) | Complete machine-readable column dictionary (`column_name`, `dataset_file`, `data_type`, `description`, `example`, `nullable`, `source`). |
| **`dataset_metadata.json`** | Dataset-level JSON | Structured dataset provenance, edition metadata, and known limitations. |
| **`validation_report.json` / `.md`** | QA audit report | Automated validation counts, origin-time audit verification, and anomaly classification. |

### Key Field Definitions (`trains.csv`)
- **`train_id`:** Unique dataset-level primary key for each scheduled service column (`WR_2026_DN_0001`..`WR_2026_DN_0664`, `WR_2026_UP_0001`..`WR_2026_UP_0638`). Always join `trains.csv`, `stop_times.csv`, and `service_notes.csv` on `train_id`.
- **`train_number`:** Exact 5-digit (+ optional printed suffix such as `90007A`) train number **verbatim as printed** in the official WR PDF header. Never altered or renamed - when WR prints the same number on two distinct columns (`92218` on Up Pages 23 and 28), both rows retain `train_number = 92218` and are disambiguated by `train_id`.
- **`stops_count`:** Factual count of scheduled passenger station stops emitted for that `train_id` in `stop_times.csv`.
- **`stations_in_span_count`:** Total physical Western Line stations between `origin_station_code` and `destination_station_code` inclusive (`abs(seq_dest - seq_orig) + 1`). Because WR does not print `"Fast"` or `"Slow"` labels in the PDF text, comparing `stops_count == stations_in_span_count` (all-stop) vs. `stops_count < stations_in_span_count` (skip-stop) lets analysts classify stopping patterns transparently without editorial inference.
- **`service_days`:** Explicitly printed day-of-week operating restriction from the PDF (`NOT ON SUN ONLY` or `NOT ON SUN & HOLIDAY`). Left `NULL` (empty) when no day restriction is printed on the column - never inferred as `"Daily"`.

---

## 5. Methodology, Origin-Time Policy & Two-Document Dahanu Reconciliation

1. **Page-Calibrated Coordinate Banding (`pdfplumber`):** Calibrates the 29 exact station `y_center` coordinates from Column 0 on every page and maps each timestamp strictly within `±7 pt` inside cropped column bounds, eliminating fast-train row drift and cross-column bleed.
2. **Origin, En-Route & Terminal Timestamp Policy (`1,302` Origins Audited):**
   - **Origin station (`stop_sequence == 1`):** Populates `departure_time` with the printed timestamp and leaves `arrival_time = NULL`, `halt_minutes = NULL` across all `1,302` services (including Train `93001` at `Virar [VR]`, verified at `departure_time = 04:50`).
   - **En-route stops:** Single printed timestamps populate `departure_time` only (`arrival_time = NULL`, `halt_minutes = NULL`); dual arrival/departure cells populate both plus `halt_minutes`.
   - **Terminal station (`stop_sequence == stops_count`):** Populates `arrival_time` only (`departure_time = NULL`, `halt_minutes = NULL`).
3. **Official Two-Document Dahanu `15-CAR` Reconciliation (`6` Services):**
   - Main `DN`/`UP` PDFs (`Churchgate–Virar`) print six 1-cell `12 CAR` Virar boundary placeholders (`93003`, `93027`, `93037` Down; `93024`, `93032`, `93042` Up) that have no `930xx` counterpart in `wr_ptt78_dahanu_2026-05-01.pdf` because Western Railway upgraded and renumbered those exact Virar boundary slots into `15 CAR` `Virar–Dahanu Road` services (`93201`, `93205`, `93207` Down; `93204`, `93206`, `93208` Up) in the official Dahanu PTT-78 document.
   - Reconciling these two official WR `SWTT-78` documents replaces the 1-cell boundary stubs with their full `9`-stop `VR–DRD` schedules while preserving the exact `930xx → 932xx` provenance in `service_notes.csv` (`dahanu_15car_renumbering`).

---

## 6. Validation (`PASS_WITH_DOCUMENTED_SOURCE_ANOMALIES`)

Automated validation distinguishes **documented source anomalies (`9`)**, **intentionally omitted source values (`1`)**, and **unresolved parser errors (`0`)**:

1. **Unformatted Excel Float (`source_parse_anomalies = 1`, `source_values_omitted = 1`):** `wr_ptt78_up_2026-05-01.pdf` Page 26, Train `90534` (`WR_2026_UP_0337`) at `Prabhadevi [PBHD]` prints raw decimal `0.6715` between `Dadar 15:04` and `Lower Parel 15:09`. Intentionally omitted from `stop_times.csv` (explicitly **not** converted to `16:07` or `15:07`) and logged in `service_notes.csv` (`source_parse_anomaly`).
2. **Non-Monotonic Printed Time (`source_time_anomalies = 1`):** `wr_ptt78_up_2026-05-01.pdf` Page 13, Train `90280` (`WR_2026_UP_0169`) at `Mira Road [MIRA]` prints `09:26` between `Bhayandar 09:13`, `Dahisar 09:23`, and `Borivali 09:28`. Preserved verbatim (`09:26`) in `stop_times.csv` and flagged in `service_notes.csv` (`source_time_anomaly`).
3. **Duplicate Printed Train Header (`duplicate_source_headers = 1`):** `wr_ptt78_up_2026-05-01.pdf` Pages 23 & 28 print `92218` on two separate afternoon 15-car Up services (`WR_2026_UP_0290` ex-Virar `12:13` and `WR_2026_UP_0352` ex-Borivali `14:47`). Both keep `train_number = 92218` verbatim and are uniquely keyed via `train_id` (`duplicate_train_header`).
4. **Two-Document Dahanu `15-CAR` Renumbering (`source_service_renumbering = 6`):** Documented in Section 5 and logged in `service_notes.csv` (`dahanu_15car_renumbering`).

---

## 7. Limitations & Future Work

- **Scope (`#002A`):** Covers Western Railway Main Line suburban & AC EMU services (`Churchgate – Dahanu Road`). Central Railway (`Central Main`, `Harbour`, `Trans-Harbour`, `Nerul–Uran`, `Vasai–Diva–Panvel`) and WR Harbour services are scoped for **Dataset `#002B`**.
- **En-Route Early Departure Rule:** Per Western Railway's official notice, suburban trains may depart en-route stations up to 3 minutes ahead of the printed time, whereas originating departures strictly follow the printed timestamp.

---

## 8. License & Citation

Published under **CC BY-SA 4.0**. Compiled from publicly published Western Railway (Indian Railways) suburban timetable documents (`SWTT-78`) and linked to Urbionic Dataset `#001`.

```text
Naijil Aji / Urbionic (2026). Mumbai Western Railway Suburban Train Timetable - 2026 (Urbionic Dataset #002A, v1.0.1). Mumbai Data Atlas.
```
