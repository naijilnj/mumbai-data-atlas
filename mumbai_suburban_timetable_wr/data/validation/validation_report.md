# Validation Report — Urbionic Dataset #002A (Western Railway Timetable 2026)

- **Timetable Edition:** Official Western Railway `SWTT-78` (`w.e.f. 2026-05-01`)
- **Validated On:** `2026-11-30`
- **Overall Schema & Referential Integrity Status:** `PASSED`

---

## 1. Core Summary Metrics

| Metric | Value | Notes |
| :--- | :---: | :--- |
| `total_trains` | **1,302** | `664` Down · `638` Up |
| `total_stop_records` | **20,751** | Normalized `train_id × station_code` stops |
| `total_stations` | **37** | 100% matched to Urbionic Dataset `#001` (`MSR001`–`MSR037`) |
| `duplicate_records` | **0** | `0` duplicate `train_id` or `(train_id, station_code)` keys |
| `missing_train_numbers` | **0** | `0.00%` |
| `missing_station_names` | **0** | `0.00%` |
| `missing_times` | **0** | Every stop row has a valid `HH:MM` departure or arrival |
| `unknown_stations` | **0** | `0` unmapped station labels |
| `non_monotonic_sequences` | **0** | `0` out-of-order station sequences |
| `non_monotonic_times` | **1** | `1` verbatim WR source PDF misprint (`Train 90280` at Mira Road) |
| `parse_errors` *(Source PDF Float)* | **1** | `1` unformatted Excel serial (`0.6715` on `Train 90534` at Prabhadevi) |
| `annotation_count` | **1,648** | Stored verbatim in `service_notes.csv` |

---

## 2. Explicit Service Type & Annotation Breakdown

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

---

## 3. Source-PDF Clerical Anomalies Audited (Strict Non-Imputation Policy)

Rather than silently overwriting clerical typos printed in Western Railway's official PDFs, all three source anomalies discovered across the 109 PDF pages are transparently documented:

1. **Unformatted Excel Serial Cell (`wr_ptt78_up_2026-05-01.pdf`, Page 26, Train `90534` at `Prabhadevi [PBHD]`):**
   - Official PDF prints raw decimal `0.6715` (`= 967/1440 = 16:07`, a 1-hour entry typo between `Dadar 15:04` and `Lower Parel 15:09`).
   - **Action:** Omitted from `stop_times.csv` (not fabricated) and logged in `service_notes.csv` under `source_parse_anomaly`.
2. **Non-Monotonic Printed Timestamp (`wr_ptt78_up_2026-05-01.pdf`, Page 13, Train `90280` at `Mira Road [MIRA]`):**
   - Official PDF prints `09:26` between `Bhayandar 09:13`, `Dahisar 09:23`, and `Borivali 09:28`.
   - **Action:** Preserved verbatim (`09:26`) in `stop_times.csv` with an explicit warning in `notes` and `service_notes.csv` (`source_time_anomaly`).
3. **Duplicate Printed Train Header (`wr_ptt78_up_2026-05-01.pdf`, Pages 23 & 28, Train `92218`):**
   - Two distinct afternoon 15-car Up services (`12:13` ex-Virar on Page 23 vs. `14:47` ex-Borivali `NOT ON SUN & HOLIDAY` on Page 28) share the printed header `92218`.
   - **Action:** Both services keep `train_number = 92218` faithfully while being uniquely keyed via `train_id` and flagged under `duplicate_train_header` in `service_notes.csv`.
