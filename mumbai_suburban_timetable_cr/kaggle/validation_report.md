# Validation Report - Urbionic Dataset #002B (Central Railway Suburban Timetable, `v1.0.0`)

- **Operator:** Central Railway (Indian Railways - Mumbai Division)
- **Validated On:** `2026-12-01`
- **Validation Status:** **`PASS_WITH_DOCUMENTED_SOURCE_ANOMALIES`** (`unresolved_parser_errors = 0`)

---

## 1. Core Summary & Provenance Metrics

| Metric | Value | Notes |
| :--- | :---: | :--- |
| `validation_status` | **`PASS_WITH_DOCUMENTED_SOURCE_ANOMALIES`** | Zero unresolved parser/schema/provenance errors |
| `total_trains` | **1,818** | Across all 4 official CR suburban corridors |
| `total_stop_records` | **32,094** | 100% normalized with `source_document` + `source_page` |
| `total_stations` | **97** | 100% matched to Urbionic Dataset `#001` (`MSR011`–`MSR124`) |
| `total_service_notes` | **596** | Verbatim header, cross-reference & anomaly annotations |
| `source_anomalies_total` | **2** | `0` source time + `0` dup header + `1` PDF merged-border split + `1` table-layout override |
| `source_values_omitted` | **0** | Zero unparseable numeric cells omitted |
| `unresolved_parser_errors` | **0** | All 16 structural, referential, time, and provenance checks = `0` |

---

## 2. Corridor, Service-Type & Service-Day Breakdown

### Trains by Corridor
- **Central Main:** `892` (49.1%)
- **Harbour:** `614` (33.8%)
- **Trans-Harbour:** `262` (14.4%)
- **Port Line:** `50` (2.8%)

### Trains by Explicit `service_type`
- **Suburban EMU:** `1,710` (94.1%)
- **AC EMU:** `108` (5.9%)

### Trains by Explicit `service_days`
- **NULL (unannotated):** `1,479` (81.4%)
- **NOT ON SUN & HOLIDAY:** `338` (18.6%)
- **NOT ON SAT, SUN & HOLIDAY:** `1` (0.1%)

---

## 3. Source Reconciliation & Cross-Validation
- **Harbour / Trans-Harbour Deduplication:** Removed `74` Trans-Harbour `TPL` (`990xx`) cross-reference columns from Harbour PDFs (retained in full in `Trans-Harbour` from `cr_ptt_trans_harbour_2024-01-13.pdf`).
- **Panvel↔Goregaon Through-Service Stitching:** Merged `18` official `PLGN`/`GNPL` (`98901`–`98918`) through-services across Up and Down Harbour PDFs at `Vadala Road [VDLR]` with explicit arrival/departure/halt minutes.
- **Standalone AC Cross-Validation:** Main Line AC (`w.e.f. 2025-04-16`) matched **`80/80`** (`100%`); Harbour Line AC (`w.e.f. 2026-05-01`) matched **`28/28`** (`100%`).
- **15-Car Main Line Supplement (`w.e.f. 2026-08-15`):** Cross-referenced **`51/54`** existing Main Line slots (3 newly numbered 15-car runs `95017`, `95335`, `95337` noted in manifest).

---

## 4. Documented Source-PDF Anomalies (`source_anomalies_total = 2`)

### A. PDF Missing Vertical Border Split (`pdf_merged_column_splits = 1`)
- `cr_ptt_up_main_2024-10-05.pdf`, Page `2`, Column `11`: Trains `95802` (`DL 4`) and `97202` (`DL 2`) lacked an inner vertical rule and were cleanly split by exact PDF word x-coordinates with zero lost stops.

### B. PDF Inline Station-Override Layout (`source_table_layout_overrides = 1`)
- `cr_ptt_dn_harbour_2026-05-01.pdf`, Page `16`, Train `91491` (`WBO 1` - Borivali Local): Because the Harbour table ends the Western branch at Goregaon, the official PDF prints `"BVI"` in the blank `Kurla` row and `"21:50"` in the `Tilaknagar` row. Mapped faithfully to `Borivali [BVI, MSR022]` without fabricating intermediate stops (`Malad`/`Kandivli`), and logged in `service_notes.csv`.

### C. Non-Monotonic Printed Timestamps Preserved Verbatim (`source_time_anomalies = 0`)
- None

### D. Duplicate Printed Train Headers (`duplicate_source_headers = 0`)
- `None (0 duplicate train_number headers across all 1,818 services)`
