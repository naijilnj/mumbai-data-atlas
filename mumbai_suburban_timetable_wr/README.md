# Mumbai Western Railway Suburban Train Timetable — 2026 (`mumbai_suburban_timetable_wr`)

**Urbionic Dataset #002A** · Strict-provenance, research-grade relational timetable dataset (`trains.csv`, `stop_times.csv`, `stations.csv`, `service_notes.csv`, `data_dictionary.csv`) extracted from Western Railway's official **SWTT-78 (`w.e.f. 1 May 2026`)** PDFs and linked to [`mumbai_suburban` (`Dataset #001`)](../mumbai_suburban/).

![Western Railway Suburban Timetable 2026 Operations Atlas](./visuals/mumbai_wr_timetable_2026_analysis.png)

---

## Directory Structure

```text
mumbai_suburban_timetable_wr/
├── data/
│   ├── raw/wr_official_2026/   # 5 official WR SWTT-78 PDFs + SHA-256 source_manifest.json
│   ├── processed/              # trains.csv, stop_times.csv, stations.csv, service_notes.csv, data_dictionary.csv
│   └── validation/             # validation_report.json & validation_report.md
├── kaggle/                     # Ready-to-upload Kaggle bundle + dataset_metadata.json + README.md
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

# 3. Parse PDFs into strict 4-CSV model + data_dictionary.csv
python .\mumbai_suburban_timetable_wr\scripts\03_parse_timetable.py

# 4. Run standalone validator (writes validation_report.json & validation_report.md)
python .\mumbai_suburban_timetable_wr\scripts\04_validate_dataset.py

# 5. Run automated pytest unit & provenance test suite
pytest .\mumbai_suburban_timetable_wr\tests\test_timetable_pipeline.py

# 6. Render 300-DPI 4-panel Operations & Frequency Atlas
python .\mumbai_suburban_timetable_wr\scripts\05_generate_visualizations.py
```
