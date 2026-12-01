# Mumbai Central Railway Suburban Train Timetable - 2026 (`mumbai_suburban_timetable_cr`, `v1.0.0`)

**Urbionic Dataset #002B** · Strict-provenance, research-grade relational timetable dataset (`trains.csv`, `stop_times.csv`, `stations.csv`, `service_notes.csv`, `data_dictionary.csv`) covering all four **Central Railway Mumbai Suburban corridors** (**Central Main**, **Harbour**, **Trans-Harbour**, **Port Line**) and linked 100% to [`mumbai_suburban` (`Dataset #001`)](../mumbai_suburban/).

- **Validation Status:** `PASS_WITH_DOCUMENTED_SOURCE_ANOMALIES` (`unresolved_parser_errors = 0`, `source_values_omitted = 0`)
- **Scale:** `1,818` scheduled services (`892` Main · `614` Harbour · `262` Trans-Harbour · `50` Port Line) · `32,094` stop records · `97` stations (`MSR011`–`MSR124`) · `596` service notes

![Central Railway Suburban Timetable 2026 Operations Atlas](./visuals/mumbai_cr_timetable_2026_analysis.png)

---

## Directory Structure

```text
mumbai_suburban_timetable_cr/
├── data/
│   ├── raw/cr_official_2026/   # 12 official CR PDFs/assets + SHA-256 source_manifest.json
│   ├── processed/              # trains.csv, stop_times.csv, stations.csv, service_notes.csv, data_dictionary.csv
│   └── validation/             # validation_report.json, validation_report.md, source_reconciliation.json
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
# 1. Download all 12 official Central Railway Mumbai Suburban documents
powershell -ExecutionPolicy Bypass -File .\mumbai_suburban_timetable_cr\scripts\01_download_cr_pdfs.ps1

# 2. Generate SHA-256 cryptographic manifest
python .\mumbai_suburban_timetable_cr\scripts\02_generate_source_manifest.py

# 3. Parse all 4 corridors + AC/15-Car cross-validation into strict 4-CSV model
python .\mumbai_suburban_timetable_cr\scripts\03_parse_timetable.py

# 4. Run standalone validator (writes validation_report.json & validation_report.md)
python .\mumbai_suburban_timetable_cr\scripts\04_validate_dataset.py

# 5. Run automated pytest unit & provenance test suite
python -m pytest .\mumbai_suburban_timetable_cr\tests\test_timetable_pipeline.py -v

# 6. Render 300-DPI 4-panel Operations & Frequency Atlas
python .\mumbai_suburban_timetable_cr\scripts\05_generate_visualizations.py
```
