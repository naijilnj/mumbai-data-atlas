# Validation Report — Urbionic Dataset #002A (Western Railway Timetable 2026, `v1.0.1`)

- **Timetable Edition:** Official Western Railway `SWTT-78` (`w.e.f. 2026-05-01`)
- **Dataset Version:** `1.0.1`
- **Validated On:** `2026-11-30`
- **Validation Status:** **`PASS_WITH_DOCUMENTED_SOURCE_ANOMALIES`** (`unresolved_parser_errors = 0`)

---

## 1. Core Summary & Provenance Metrics

| Metric | Value | Notes |
| :--- | :---: | :--- |
| `validation_status` | **`PASS_WITH_DOCUMENTED_SOURCE_ANOMALIES`** | Zero unresolved parser errors; all source PDF anomalies preserved/documented |
| `total_trains` | **1,302** | `664` Down · `638` Up |
| `total_stop_records` | **20,751** | Normalized `train_id × station_code` stops with 100% `source_page` provenance |
| `total_stations` | **37** | 100% matched to Urbionic Dataset `#001` (`MSR001`–`MSR037`) |
| `total_service_notes` | **1,648** | Verbatim header, inline & anomaly annotations |
| `origin_records_audited` | **1,302** | All 1,302 origin stops verified against raw PDFs (`origin_records_corrected = 0`) |
| `source_anomalies_total` | **9** | `1` parse + `1` time + `1` duplicate header + `6` two-document Dahanu reconciliations |
| `source_parse_anomalies` | **1** | Raw Excel float `0.6715` on Train `90534` at `Prabhadevi` (`UP` Page 26) |
| `source_time_anomalies` | **1** | Verbatim `09:26` on Train `90280` at `Mira Road` (`UP` Page 13) |
| `duplicate_source_headers` | **1** | Printed header `92218` on two `UP` columns (Pages 23 & 28; kept exact as `92218`) |
| `source_service_renumbering` | **6** | Six `12-CAR` Virar placeholders reconciled to `15-CAR` `932xx` Dahanu runs |
| `source_values_omitted` | **1** | Unparseable `0.6715` cell omitted rather than imputed as `16:07` |
| `unresolved_parser_errors` | **0** | `0` duplicate keys, `0` unknown stations, `0` missing provenance, `0` sequence errors |

---

## 2. Origin-Time Audit (`1,302` Services) & Train `93001` Resolution

- **Origin Records Audited:** `1,302` (`664` Down + `638` Up)
- **Origin Records Corrected in `v1.0.1`:** `0` (`corrected_train_ids = []`)
- **Upstream Unparsed Numeric Tokens:** `0`
- **Train `93001` (`WR_2026_DN_0001`) at `Virar [VR]`:**
  - Verified directly against `wr_ptt78_dn_2026-05-01.pdf` (Page 1, Column 1: `DRD 93001 12 CAR`, `VIRAR = 04:50`) and cross-checked against `wr_ptt78_dahanu_2026-05-01.pdf` (Page 1, Column 1: `93001 VR-DRD 12 CAR`, `VIRAR = 04:50`).
  - Confirmed populated as `departure_time = "04:50"`, `arrival_time = NULL`, `halt_minutes = NULL` (in raw CSV `VR,,04:50,,Down`, adjacent empty fields for `arrival_time` and `halt_minutes` surround `04:50`).

---

## 3. Classification of Anomalies, Omitted Values & Parser Errors

### A. Documented Source Anomalies (`source_anomalies_total = 9`)
1. **Unformatted Excel Serial Cell (`source_parse_anomalies = 1`):**
   - `wr_ptt78_up_2026-05-01.pdf`, Page `26`, Train `90534` (`WR_2026_UP_0337`) at `Prabhadevi [PBHD]` prints raw decimal `0.6715` between `Dadar 15:04` and `Lower Parel 15:09`. Logged in `service_notes.csv` (`source_parse_anomaly`).
2. **Non-Monotonic Printed Timestamp (`source_time_anomalies = 1`):**
   - `wr_ptt78_up_2026-05-01.pdf`, Page `13`, Train `90280` (`WR_2026_UP_0169`) at `Mira Road [MIRA]` prints `09:26` between `Bhayandar 09:13`, `Dahisar 09:23`, and `Borivali 09:28`. Preserved verbatim (`09:26`) in `stop_times.csv` and flagged in `service_notes.csv` (`source_time_anomaly`).
3. **Duplicate Printed Train Header (`duplicate_source_headers = 1` across `2` columns):**
   - `wr_ptt78_up_2026-05-01.pdf`, Pages `23` & `28` print `92218` on two separate afternoon 15-car Up services (`WR_2026_UP_0290` ex-Virar `12:13` and `WR_2026_UP_0352` ex-Borivali `14:47`). Both retain exact `train_number = "92218"` (never renamed `92218A`/`92218B`) and are uniquely identified by `train_id`.
4. **Two-Document Official Dahanu `15-CAR` Reconciliation (`source_service_renumbering = 6`):**
   - Six 1-cell `12 CAR` Virar boundary placeholders in Main `DN`/`UP` (`93003`, `93027`, `93037`, `93024`, `93032`, `93042`) correspond at the exact Virar boundary minute to upgraded `15 CAR` `Virar–Dahanu Road` services (`93201`, `93205`, `93207`, `93204`, `93206`, `93208`) in `wr_ptt78_dahanu_2026-05-01.pdf`. Reconciled to full `VR–DRD` schedules with original placeholder mapping preserved in `service_notes.csv` (`dahanu_15car_renumbering`).

### B. Intentionally Omitted Source Values (`source_values_omitted = 1`)
- **Train `90534` at `Prabhadevi [PBHD]` (`0.6715`):** Intentionally omitted from `stop_times.csv` and **not** converted to `16:07` (the literal Excel fraction `967/1440`, which conflicts with adjacent `15:04`/`15:09` stops) or `15:07` (unverified editorial conjecture), preserving strict archival non-imputation.

### C. Unresolved Parser Errors (`unresolved_parser_errors = 0`)
- **`0` unresolved parser errors** across all 109 official PDF pages (`0` duplicate primary keys, `0` unmapped stations, `0` invalid `HH:MM` formats, `0` missing stop-level provenance fields, `0` origin-time policy violations).

---

## 4. Explicit Service Type & Annotation Breakdown

### Trains by Explicit `service_type`
- **Dahanu Road EMU:** `42` (3.2%)
- **Suburban EMU:** `1107` (85.0%)
- **AC EMU:** `145` (11.1%)
- **Ladies Special EMU:** `8` (0.6%)

### Extracted Annotations in `service_notes.csv`
- `ac_designation`: `145`
- `coach_count`: `1,302`
- `dahanu_15car_renumbering`: `6`
- `duplicate_train_header`: `2`
- `empty_rake_movement`: `1`
- `operational_note`: `2`
- `passenger_category`: `8`
- `passing_non_stop`: `16`
- `service_days_restriction`: `138`
- `source_parse_anomaly`: `1`
- `source_time_anomaly`: `1`
- `weekend_coach_substitution`: `26`
