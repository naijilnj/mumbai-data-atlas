# Mumbai Transit Interchange Network Dataset (Dataset #003, v1.0.0)

Part of the **Urbionic Mumbai Data Atlas** (`mumbai-atlas`).

This dataset models Mumbai's public transit interchange infrastructure as a normalized relational network capturing both **mode interchanges** (e.g., suburban rail <-> metro, rail <-> monorail) and **network interchanges** (e.g., Western Railway <-> Central Railway at Dadar, CR Main <-> Harbour <-> Trans-Harbour <-> Port Line hubs, and Metro <-> Metro line intersections).

- **As-of Baseline:** December 2, 2026 (`2026-12-02`)
- **Validation Status:** `PASS` (`0` errors, `72/72` suburban rail foreign keys verified against Dataset `#001`)

## Dataset Summary (`v1.0.0`)

| Table | Rows | Description |
| :--- | ---: | :--- |
| `data/processed/networks.csv` | 18 | Reference registry of MMR urban/suburban transit networks (6 suburban rail, 10 Mumbai Metro, 1 Navi Mumbai Metro, 1 Monorail). |
| `data/processed/interchanges.csv` | 48 | Physical interchange hubs (`MTI001`-`MTI048`) with computed class (`mode`: 10, `network`: 30, `both`: 8) and status (`operational`: 34, `partial_operational`: 7, `under_construction`: 7). |
| `data/processed/interchange_connections.csv` | 113 | Hub-to-network participation records (`MTC0001`-`MTC0113`) with row-level provenance, status (`operational`: 97, `temporarily_suspended`: 3, `under_construction`: 13), and Dataset `#001` `external_station_id` foreign keys. |
| `data/processed/excluded_proximity_candidates.csv` | 9 | Audit table documenting borderline proximity pairs, intra-network branch junctions, and out-of-scope intercity HSR deferred from `v1.0.0`. |
| `data/processed/data_dictionary.csv` | 50 | Field-level schema documentation across all 4 CSV tables. |
| `data/processed/source_manifest.json` | - | Authoritative source registry and SHA-256 checksums for all inputs and outputs. |
| `data/processed/validation_report.json` | - | Automated audit results covering PK/FK integrity, enum domains, rollups, and MMR coordinate bounds. |

## Key Modeling Rules

1. **Relational Network, Not Fixed Columns:** Interchanges are modeled as 1-to-N hub-to-network connections (`interchanges.csv` -> `interchange_connections.csv` -> `networks.csv`) instead of fixed boolean flags (`has_metro`, `has_bus`).
2. **Anti-Proximity Rule:** A hub is included only when at least 2 distinct `network_id`s meet there AND an authoritative source documents a shared complex, dedicated foot overbridge (FOB), skywalk, underground subway, or official Multimodal Integration (MMI) designation.
3. **Strict Temporal & Status Semantics (Dec 2026):**
   - `operational`: Open to revenue passenger transfer (e.g., Metro Lines 1, 2A, 2B Phase 1 incl. Chembur, full Line 3 Aqua Line, Line 7, Line 9 Phase 1, Navi Mumbai Metro Line 1, and all 6 suburban rail corridors).
   - `temporarily_suspended`: Mumbai Monorail Line 1 is explicitly tagged `temporarily_suspended` (`effective_to = 2025-09-20`) while undergoing CBTC and guideway safety overhaul.
   - `under_construction`: Metro Lines 4/4A, 5, 6, 7A, and remaining 2B legs are tracked separately so they are never mixed into current operational routing.
4. **Deferred to `v1.1+`:** BEST / municipal bus terminals (pending authoritative official interchange registry), water transport jetties, intercity High Speed Rail (BKC HSR), and pairwise walk-time matrices (`interchange_transfers.csv`).

## Reproducibility & Verification

```powershell
python mumbai_transit_interchanges/scripts/01_build_interchange_dataset.py
python mumbai_transit_interchanges/scripts/02_validate_interchanges.py
pytest mumbai_transit_interchanges/tests/test_interchange_pipeline.py -v
```

## License

MIT License (code and documentation); dataset compiled from public Indian Railways (WR/CR), MRVC, MMRDA, MMMOCL, MMRCL, and CIDCO documentation with full row-level attribution.
