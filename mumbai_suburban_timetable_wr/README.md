# Mumbai Western Railway Suburban Train Timetable — 2026 (`mumbai_suburban_timetable_wr`, `v1.0.1`)

**Urbionic Dataset #002A** · Strict-provenance, research-grade relational timetable dataset (`trains.csv`, `stop_times.csv`, `stations.csv`, `service_notes.csv`, `data_dictionary.csv`) extracted from Western Railway's official **SWTT-78 (`w.e.f. 1 May 2026`)** PDFs and linked to [`mumbai_suburban` (`Dataset #001`)](../mumbai_suburban/).

- **Validation Status:** `PASS_WITH_DOCUMENTED_SOURCE_ANOMALIES` (`unresolved_parser_errors = 0`)
- **Scale:** `1,302` services (`664` Down · `638` Up) · `20,751` stop records (with 100% `source_document` + `source_page` provenance) · `37` stations (`MSR001`–`MSR037`) · `1,648` verbatim service notes

![Western Railway Suburban Timetable 2026 Operations Atlas](./visuals/mumbai_wr_timetable_2026_analysis.png)

---

## Key Schema & Provenance Policies (`v1.0.1`)

1. **Core Field Definitions (`trains.csv` & `stop_times.csv`):**
   - `train_id`: Unique dataset-level primary key (`WR_2026_DN_0001`..`WR_2026_DN_0664`, `WR_2026_UP_0001`..`WR_2026_UP_0638`). Always join tables on `train_id`.
   - `train_number`: Exact train number **as printed** in the official WR PDF header (never suffixed or renamed). Duplicate printed headers (`92218` on `UP` Pages 23 & 28) keep `train_number = "92218"` and are disambiguated by `train_id` (`WR_2026_UP_0290` and `WR_2026_UP_0352`).
   - `stops_count` & `stations_in_span_count`: Factual count of scheduled passenger stops vs. total physical Western Line stations between origin and destination inclusive (`stops_count == stations_in_span_count` identifies all-stop runs without inferring `"Fast"`/`"Slow"` strings in `service_type`).
   - `service_days`: Explicitly printed day restriction (`NOT ON SUN ONLY`, `NOT ON SUN & HOLIDAY`); left `NULL` when unannotated (never inferred as `"Daily"`).
   - `source_page` in `stop_times.csv`: Every stop record carries `source`, `source_document`, `source_page`, and `timetable_effective_from`.
2. **Origin-Time Policy (`1,302` Services Audited):**
   - Every origin stop (`stop_sequence == 1`) populates `departure_time` with the printed PDF time and leaves `arrival_time = NULL`, `halt_minutes = NULL` (including Train `93001` at `Virar [VR]`, verified at `04:50` in both `wr_ptt78_dn_2026-05-01.pdf` Page 1 and `wr_ptt78_dahanu_2026-05-01.pdf` Page 1).
3. **Documented Source Anomalies & Official Two-Document Dahanu Reconciliation:**
   - **Omitted Source Float (`source_parse_anomalies = 1`, `source_values_omitted = 1`):** `0.6715` on Train `90534` at `Prabhadevi` (`UP` Page 26) is omitted from `stop_times.csv` (never converted to `16:07` or `15:07`) and logged in `service_notes.csv`.
   - **Non-Monotonic Time (`source_time_anomalies = 1`):** `09:26` on Train `90280` at `Mira Road` (`UP` Page 13) is preserved verbatim and flagged in `stop_times.csv` & `service_notes.csv`.
   - **Duplicate Source Header (`duplicate_source_headers = 1`):** `92218` on `UP` Pages 23 & 28 preserved verbatim on both rows via unique `train_id`.
   - **Dahanu `15-CAR` Reconciliation (`source_service_renumbering = 6`):** Six 1-cell `12-CAR` Virar boundary placeholders (`93003`, `93027`, `93037`, `93024`, `93032`, `93042`) in Main `DN`/`UP` are reconciled against their upgraded `15-CAR` `Virar–Dahanu Road` schedules (`93201`, `93205`, `93207`, `93204`, `93206`, `93208`) in `wr_ptt78_dahanu_2026-05-01.pdf`, retaining the original relationship in `service_notes.csv` (`dahanu_15car_renumbering`).

---

## Directory Structure

```text
mumbai_suburban_timetable_wr/
├── data/
│   ├── raw/wr_official_2026/   # 5 official WR SWTT-78 PDFs + SHA-256 source_manifest.json
│   ├── processed/              # trains.csv, stop_times.csv, stations.csv, service_notes.csv, data_dictionary.csv
│   └── validation/             # validation_report.json, validation_report.md, origin_time_audit.json
├── kaggle/                     # Ready-to-upload Kaggle bundle (CSVs, metadata, validation reports & README.md)
├── scripts/                    # Modular acquisition, manifest, parser, validator & plotting scripts
├── tests/                      # Automated pytest unit, fixture & provenance test suite
├── visuals/                    # 300-DPI 4-panel Operations & Frequency Atlas (PNG)
├── requirements.txt
└── README.md
```

---

## Reproducing & Testing the Pipeline

```powershell
# 1. Download official WR SWTT-78 PDFs (w.e.f. 2026-05-01)
powershell -ExecutionPolicy Bypass -File .\mumbai_suburban_timetable_wr\scripts\01_download_wr_pdfs.ps1

# 2. Generate SHA-256 cryptographic manifest
python .\mumbai_suburban_timetable_wr\scripts\02_generate_source_manifest.py

# 3. Parse PDFs into strict 4-CSV model + data_dictionary.csv + origin_time_audit.json
python .\mumbai_suburban_timetable_wr\scripts\03_parse_timetable.py

# 4. Run standalone validator (writes validation_report.json & validation_report.md)
python .\mumbai_suburban_timetable_wr\scripts\04_validate_dataset.py

# 5. Run automated pytest unit & provenance test suite
python -m pytest .\mumbai_suburban_timetable_wr\tests\test_timetable_pipeline.py -v

# 6. Render 300-DPI 4-panel Operations & Frequency Atlas
python .\mumbai_suburban_timetable_wr\scripts\05_generate_visualizations.py
```
