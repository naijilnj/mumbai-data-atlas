# Mumbai Transit Interchange Network Dataset (2026)

Part of the **Urbionic Mumbai Data Atlas** by Naijil Aji.

A clean, provenance-backed relational dataset modeling **48 physical transit interchange hubs** and **113 hub-to-network connections** across **18 transit networks** in the Mumbai Metropolitan Region (MMR) as of **December 2026**.

## What Is Included
- `networks.csv` (18 rows): Official registry of suburban rail corridors, Mumbai Metro lines, Navi Mumbai Metro Line 1, and Mumbai Monorail.
- `interchanges.csv` (48 rows): Physical hubs classified by `interchange_class` (`mode`, `network`, `both` across all tracked legs) and `hub_status` (`operational`, `partial_operational`, `under_construction` rolled up from station-level connection statuses).
- `interchange_connections.csv` (113 rows): Row-level hub-to-network participation with Dataset `#001` `external_station_id` (`MSR001`-`MSR133`) foreign keys, transfer infrastructure types, temporal dates, and official source URLs.
- `excluded_proximity_candidates.csv` (9 rows): Explicit audit log of near-miss proximity pairs, intra-network branch junctions, and deferred intercity HSR excluded under the anti-proximity and urban-scope rules.
- `data_dictionary.csv`, `source_manifest.json`, and `validation_report.json`.

## Status Accuracy (December 2026)
- **Operational:** All 6 Mumbai Suburban Railway corridors, Mumbai Metro Lines 1, 2A, 2B Phase 1 (incl. Chembur), full Line 3 (Aqua Line), Line 7, Line 9 Phase 1, and Navi Mumbai Metro Line 1.
- **Temporarily Suspended:** Mumbai Monorail Line 1 (`effective_to = 2025-09-20`).
- **Under Construction:** Metro Lines 4/4A, 5, 6, 7A, and remaining Line 2B sections.
