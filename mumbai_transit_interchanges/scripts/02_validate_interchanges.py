"""Validate Mumbai Atlas Dataset #003: Mumbai Transit Interchange Network (v1.0.0)."""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]
DATASET_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = DATASET_DIR / "data" / "processed"
STATIONS_CSV = ROOT_DIR / "mumbai_suburban" / "data" / "processed" / "mumbai_suburban_stations.csv"

VALID_MODES = {"suburban_rail", "metro", "monorail", "bus", "ferry"}
VALID_NETWORK_STATUSES = {
    "operational",
    "partial_operational",
    "temporarily_suspended",
    "under_construction",
    "planned",
}
VALID_CONNECTION_STATUSES = {
    "operational",
    "temporarily_suspended",
    "under_construction",
    "planned",
}
VALID_INTERCHANGE_CLASSES = {"mode", "network", "both"}
VALID_LOCATION_TYPES = {
    "shared_station_complex",
    "fob_connected_pair",
    "underground_surface_hub",
    "multimodal_precinct",
}
VALID_ROLES = {"rail_station", "metro_station", "monorail_station", "bus_terminal", "ferry_jetty"}
VALID_INFRA = {
    "same_concourse",
    "shared_platform_complex",
    "dedicated_fob",
    "pedestrian_skywalk",
    "underground_subway",
    "street_level_mmi",
}
VALID_PAID = {"true", "false", "unknown"}
VALID_GRADES = {"A_official_operational", "B_official_dpr_or_tender", "C_schedule_derived"}


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def validate() -> dict[str, Any]:
    errors: list[str] = []

    networks = load_csv(PROCESSED_DIR / "networks.csv")
    interchanges = load_csv(PROCESSED_DIR / "interchanges.csv")
    connections = load_csv(PROCESSED_DIR / "interchange_connections.csv")
    excluded = load_csv(PROCESSED_DIR / "excluded_proximity_candidates.csv")
    stations = load_csv(STATIONS_CSV)

    station_map = {row["station_id"]: row for row in stations}

    # 1. Primary key uniqueness
    net_ids = [r["network_id"] for r in networks]
    if len(net_ids) != len(set(net_ids)):
        errors.append("Duplicate network_id in networks.csv")
    net_map = {r["network_id"]: r for r in networks}

    hub_ids = [r["interchange_id"] for r in interchanges]
    if len(hub_ids) != len(set(hub_ids)):
        errors.append("Duplicate interchange_id in interchanges.csv")
    hub_map = {r["interchange_id"]: r for r in interchanges}

    conn_ids = [r["connection_id"] for r in connections]
    if len(conn_ids) != len(set(conn_ids)):
        errors.append("Duplicate connection_id in interchange_connections.csv")

    # 2. Validate networks.csv enums
    for r in networks:
        if r["mode"] not in VALID_MODES:
            errors.append(f"Invalid network mode: {r['network_id']} -> {r['mode']}")
        if r["network_status"] not in VALID_NETWORK_STATUSES:
            errors.append(f"Invalid network_status: {r['network_id']} -> {r['network_status']}")
        if not r["official_url"].startswith("https://"):
            errors.append(f"Missing/invalid official_url on {r['network_id']}")

    # 3. Validate connections FK, enums, Dataset #001 alignment, provenance, Monorail rule
    conns_by_hub: dict[str, list[dict[str, str]]] = defaultdict(list)
    suburban_fk_checked = 0
    for c in connections:
        cid = c["connection_id"]
        hid = c["interchange_id"]
        nid = c["network_id"]
        conns_by_hub[hid].append(c)

        if hid not in hub_map:
            errors.append(f"{cid}: unknown interchange_id {hid}")
        if nid not in net_map:
            errors.append(f"{cid}: unknown network_id {nid}")
        else:
            if c["mode"] != net_map[nid]["mode"]:
                errors.append(f"{cid}: mode mismatch ({c['mode']} vs {net_map[nid]['mode']})")

        if c["connection_role"] not in VALID_ROLES:
            errors.append(f"{cid}: invalid connection_role {c['connection_role']}")
        if c["transfer_infrastructure"] not in VALID_INFRA:
            errors.append(f"{cid}: invalid transfer_infrastructure {c['transfer_infrastructure']}")
        if c["paid_area_transfer"] not in VALID_PAID:
            errors.append(f"{cid}: invalid paid_area_transfer {c['paid_area_transfer']}")
        if c["status"] not in VALID_CONNECTION_STATUSES:
            errors.append(f"{cid}: invalid status {c['status']}")
        if c["evidence_grade"] not in VALID_GRADES:
            errors.append(f"{cid}: invalid evidence_grade {c['evidence_grade']}")

        if not c["source_authority"].strip() or not c["source_url"].startswith("https://"):
            errors.append(f"{cid}: missing provenance source_authority or source_url")

        if c["mode"] == "suburban_rail":
            suburban_fk_checked += 1
            sid = c["external_station_id"]
            if sid not in station_map:
                errors.append(f"{cid}: suburban_rail missing valid Dataset #001 external_station_id ({sid})")
            elif c["external_station_code"] != station_map[sid]["station_code"]:
                errors.append(
                    f"{cid}: station_code mismatch ({c['external_station_code']} vs {station_map[sid]['station_code']})"
                )

        if nid == "NET_MONO_L1":
            if c["status"] != "temporarily_suspended" or c["effective_to"] != "2025-09-20":
                errors.append(f"{cid}: Monorail must be temporarily_suspended with effective_to=2025-09-20")

    # 4. Validate interchanges rollups, >=2 distinct networks rule, geographic bounds
    for h in interchanges:
        hid = h["interchange_id"]
        h_conns = conns_by_hub.get(hid, [])
        distinct_nets = {c["network_id"] for c in h_conns}
        if len(distinct_nets) < 2:
            errors.append(f"{hid}: fewer than 2 distinct networks ({len(distinct_nets)})")

        if h["interchange_class"] not in VALID_INTERCHANGE_CLASSES:
            errors.append(f"{hid}: invalid interchange_class {h['interchange_class']}")
        if h["location_type"] not in VALID_LOCATION_TYPES:
            errors.append(f"{hid}: invalid location_type {h['location_type']}")
        if h["hub_status"] not in VALID_NETWORK_STATUSES:
            errors.append(f"{hid}: invalid hub_status {h['hub_status']}")

        lat = float(h["latitude"])
        lon = float(h["longitude"])
        if not (18.70 <= lat <= 20.10 and 72.70 <= lon <= 73.60):
            errors.append(f"{hid}: coordinates out of MMR bounds ({lat}, {lon})")

        # Recompute rollups independently
        op_conns = [c for c in h_conns if c["status"] == "operational"]
        op_modes = {c["mode"] for c in op_conns}
        op_nets = {c["network_id"] for c in op_conns}
        if int(h["operational_modes_count"]) != len(op_modes):
            errors.append(f"{hid}: operational_modes_count mismatch")
        if int(h["operational_networks_count"]) != len(op_nets):
            errors.append(f"{hid}: operational_networks_count mismatch")
        if int(h["total_connections_count"]) != len(h_conns):
            errors.append(f"{hid}: total_connections_count mismatch")

        if h["hub_status"] == "operational" and len(op_conns) != len(h_conns):
            errors.append(f"{hid}: hub_status=operational but has non-operational connections")

    # 5. Editorial check: no em dashes in any generated CSV/JSON
    for p in PROCESSED_DIR.glob("*.csv"):
        if "\u2014" in p.read_text(encoding="utf-8"):
            errors.append(f"Em dash found in {p.name}")

    report = {
        "dataset_id": "mumbai_transit_interchanges",
        "dataset_number": "#003",
        "version": "1.0.0",
        "validation_status": "PASS" if not errors else "FAIL",
        "error_count": len(errors),
        "errors": errors,
        "summary": {
            "networks_total": len(networks),
            "interchanges_total": len(interchanges),
            "connections_total": len(connections),
            "excluded_proximity_candidates_total": len(excluded),
            "suburban_rail_fk_verified": suburban_fk_checked,
            "interchanges_by_class": dict(Counter(h["interchange_class"] for h in interchanges)),
            "interchanges_by_status": dict(Counter(h["hub_status"] for h in interchanges)),
            "connections_by_mode": dict(Counter(c["mode"] for c in connections)),
            "connections_by_status": dict(Counter(c["status"] for c in connections)),
        },
    }

    report_path = PROCESSED_DIR / "validation_report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    report = validate()
    print(json.dumps(report, indent=2))
    if report["validation_status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
