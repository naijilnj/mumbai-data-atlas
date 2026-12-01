# Mumbai Central Railway Suburban Train Timetable — 2026 (`v1.0.0`)

**Urbionic Dataset #002B** · *Strict-provenance, normalized train-by-station schedules (`trains.csv`, `stop_times.csv`, `stations.csv`, `service_notes.csv`, `data_dictionary.csv`, and validation reports) covering all four Central Railway Mumbai Suburban corridors: **Central Main Line**, **Harbour Line**, **Trans-Harbour Line**, and **Port Line (Nerul/Belapur–Uran)**.*

> **Important Operational Scope Notice:** This dataset represents **scheduled public timetable information** compiled directly from official Central Railway Public Time Table (PTT) PDFs, **not** real-time train running, live delays, or dynamic platform assignments.

---

## 1. Overview & Coverage

Central Railway's Mumbai Suburban network is one of the busiest urban rail systems in the world, operating **1,818 daily scheduled EMU services** across four interconnected corridors and **97 physical stations** (including shared Western/Harbour interchanges and the newly opened `Targhar` station on the Port Line).

- **Operator:** Central Railway (Indian Railways — Mumbai Division)
- **Validation Status:** **`PASS_WITH_DOCUMENTED_SOURCE_ANOMALIES`** (`unresolved_parser_errors = 0`, `source_values_omitted = 0`)
- **Scale:** **`1,818` scheduled services** · **`32,094` stop records** · **`97` stations** · **`596` service notes** · **`64` documented schema fields**

### Breakdown by Corridor & Official Effective Date
| Corridor | Services | Share | Official Effective Date | Primary Official Source PDF(s) |
| :--- | :---: | :---: | :---: | :--- |
| **Central Main Line** *(CSMT–Kalyan–Kasara/Karjat/Khopoli)* | **892** | 49.1% | `2024-10-05` *(AC `2025-04-16`; 15-Car `2026-08-15`)* | `cr_ptt_dn_main_2024-10-05.pdf`, `cr_ptt_up_main_2024-10-05.pdf` |
| **Harbour Line** *(CSMT/Vadala–Panvel/Goregaon/Borivali)* | **614** | 33.8% | `2026-05-01` | `cr_ptt_dn_harbour_2026-05-01.pdf`, `cr_ptt_up_harbour_2026-05-01.pdf` |
| **Trans-Harbour Line** *(Thane–Vashi/Nerul/Panvel)* | **262** | 14.4% | `2024-01-13` | `cr_ptt_trans_harbour_2024-01-13.pdf` |
| **Port Line** *(Nerul/Belapur–Targhar–Uran)* | **50** | 2.8% | `2025-12-15` | `cr_ptt_port_line_2025-12-15.pdf` |
| **Total** | **1,818** | **100%** | Per-row in `timetable_effective_from` | 12 official CR documents verified in `source_manifest.json` |

- **By Explicit `service_type`:** `Suburban EMU`: `1,710` (`94.1%`) · `AC EMU`: `108` (`5.9%` — `80` Central Main + `28` Harbour, `100%` cross-validated against standalone AC PDFs)
- **By Explicit `service_days`:** `NULL` (unannotated): `1,479` · `NOT ON SUN & HOLIDAY` (`X`): `338` · `NOT ON SAT, SUN & HOLIDAY` (`XX`): `1`

---

## 2. Authoritative Sources & Station-ID Strategy

All raw timetable PDFs originate directly from **Central Railway's official Mumbai Suburban portal** (`https://cr.indianrailways.gov.in/offerings/schemes-and-services/preview/1122` and official archive host `https://oldcr.indianrailways.gov.in/view_section.jsp?lang=0&id=0,5,2360`, last reviewed `2026-08-14`, retrieved `2026-12-01`), verified via SHA-256 hashes in `source_manifest.json`.

### Atlas Station-ID Compatibility (`stations.csv`)
Rather than forcing Central Railway stations into Western Railway IDs or duplicating shared physical stations, Dataset `#002B` preserves **Urbionic Dataset `#001`'s canonical non-overlapping Mumbai Atlas station IDs**:
- **`MSR038`–`MSR124`:** Central Main (`51`), Harbour CR-exclusive (`22`), Trans-Harbour exclusive (`6`), and Port Line exclusive (`8`, including `Targhar [MSR117]`).
- **`MSR011`–`MSR019` & `MSR022`:** The `10` shared physical stations on the Western/Harbour corridor (`Mahim Jn`–`Goregaon` + `Borivali` for `WBO 1`), explicitly flagged with `is_interchange = True` and `interchange_note` in `stations.csv`.
- This guarantees **100% lossless joins** across Urbionic Datasets `#001`, `#002A` (Western Railway), and `#002B` (Central Railway).

---

## 3. Dataset Files (`5` CSVs + Metadata & Validation Reports)

| File | Grain | Description |
| :--- | :--- | :--- |
| **`trains.csv`** | `1` row / service (`1,818` rows) | Service metadata (`train_id`, `train_number`, `train_code`, `corridor`, `direction`, `origin/destination_station_id`, explicit `service_type`, `coach_type`, `coach_count`, `service_days`, `stops_count`, `stations_in_span_count`, `notes`, provenance). |
| **`stop_times.csv`** | `1` row / `train_id × station_code` (`32,094` rows) | Normalized stop schedule with `arrival_time`, `departure_time`, `halt_minutes`, and complete 4-field stop provenance (`source`, `source_document`, `source_page`, `timetable_effective_from`). |
| **`stations.csv`** | `1` row / station (`97` rows) | Canonical station master linked 100% to Dataset `#001` with coordinates, `pdf_station_labels`, `corridors_served`, `is_interchange`, and `interchange_note`. |
| **`service_notes.csv`** | `1` row / annotation (`596` rows) | Verbatim operational annotations (`X`, `XX`, `$`, `AC#`, `15 CAR`), cross-reference upgrades, through-service stitches, and PDF layout anomalies. |
| **`data_dictionary.csv`** | `1` row / schema field (`64` fields) | Complete machine-readable column dictionary matching all CSV headers 1-to-1. |
| **`dataset_metadata.json`** | Dataset-level JSON | Structured edition metadata, effective dates, reconciliation counts, and limitations. |
| **`validation_report.json` / `.md`** | QA audit report | Automated validation counts (`unresolved_parser_errors = 0`) and anomaly inventory. |

---

## 4. Strict Non-Imputation Policy & Reconciliation Summary

1. **Zero Fabricated Timestamps:** Origin (`1,818/1,818`) and single-timestamp en-route stops populate `departure_time` only (`arrival_time = NULL`, `halt_minutes = NULL`). Terminal stops populate `arrival_time` only. Explicit `arrival_time`, `departure_time`, and `halt_minutes` are populated at `Vadala Road [VDLR]` on the `18` `Panvel↔Goregaon` (`98901`–`98918`) through-services where arrival and departure are printed across Up and Down Harbour PDFs.
2. **Zero Inferred `Fast`/`Slow` or `Daily` Labels:** `service_type` records only explicit `Suburban EMU` / `AC EMU` (compare `stops_count` vs. `stations_in_span_count` to analyze stopping patterns). Unannotated `service_days` remain `NULL`.
3. **Inter-Document Reconciliation & Documented Anomalies (`source_anomalies_total = 2`):**
   - **Harbour / Trans-Harbour Deduplication (`74` columns):** Removed `74` Trans-Harbour `TPL` (`990xx`) cross-reference columns printed in Harbour PDFs (retained in full in `Trans-Harbour`).
   - **Vadala Road Through-Service Stitching (`18` services):** Merged `98901`–`98918` (`PLGN`/`GNPL`) across Up and Down Harbour PDFs into single through journeys.
   - **PDF Missing Vertical Border (`1` anomaly):** `cr_ptt_up_main_2024-10-05.pdf` Page 2 Col 11 (`95802` / `97202`) split cleanly by PDF word x-coordinates.
   - **PDF Inline Station Override (`1` anomaly):** `cr_ptt_dn_harbour_2026-05-01.pdf` Page 16, Train `91491` (`WBO 1` — Borivali Local) prints `"BVI"` in the blank Kurla row and `"21:50"` in Tilaknagar; mapped faithfully to `Borivali [BVI, MSR022]` without fabricating intermediate stops (`Malad`/`Kandivli`).

---

## 5. License & Citation

Published under **CC BY-SA 4.0**. Compiled from official Central Railway (Indian Railways) Mumbai Suburban Public Time Tables and linked to Urbionic Dataset `#001`.

```text
Naijil Aji / Urbionic (2026). Mumbai Central Railway Suburban Train Timetable — 2026 (Urbionic Dataset #002B, v1.0.0). Mumbai Data Atlas.
```
