"""Build Mumbai Atlas Dataset #003: Mumbai Transit Interchange Network (v1.0.0).

Deterministic, provenance-first builder that reads validated Dataset #001
(Mumbai Suburban Railway Stations) in read-only mode and emits the normalized
3-table interchange dataset plus an explicit excluded-proximity audit table,
data dictionary, and source manifest.
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

AS_OF_DATE = "2026-12-02"
DATASET_VERSION = "1.0.0"

ROOT_DIR = Path(__file__).resolve().parents[2]
DATASET_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = DATASET_DIR / "data" / "processed"
STATIONS_CSV = ROOT_DIR / "mumbai_suburban" / "data" / "processed" / "mumbai_suburban_stations.csv"
STATION_LINES_CSV = (
    ROOT_DIR / "mumbai_suburban" / "data" / "processed" / "mumbai_suburban_station_lines.csv"
)

# Authoritative URLs
URL_WR_TIMETABLE = "https://wr.indianrailways.gov.in/"
URL_CR_TIMETABLE = "https://oldcr.indianrailways.gov.in/view_section.jsp?lang=0&id=0,5,2360"
URL_MRVC = "https://mrvc.indianrailways.gov.in/"
URL_MMRDA_L1 = "https://mmrda.maharashtra.gov.in/en/projects/transport/metro-line-1/overview"
URL_MMRDA_L2A = "https://mmrda.maharashtra.gov.in/en/projects/transport/metro-line-2A/overview"
URL_MMRDA_L2B = "https://mmrda.maharashtra.gov.in/en/projects/transport/metro-line-2b/overview"
URL_MMRDA_L4 = "https://mmrda.maharashtra.gov.in/en/projects/transport/metro-line-4/overview"
URL_MMRDA_L5 = "https://mmrda.maharashtra.gov.in/en/projects/transport/metro-line-5/overview"
URL_MMRDA_L6 = "https://mmrda.maharashtra.gov.in/en/projects/transport/metro-line-6/overview"
URL_MMRDA_L7 = "https://mmrda.maharashtra.gov.in/en/projects/transport/metro-line-7/overview"
URL_MMRDA_L7A = "https://mmrda.maharashtra.gov.in/en/projects/transport/metro-line-7A/overview"
URL_MMRDA_L9 = "https://mmrda.maharashtra.gov.in/en/projects/transport/metro-line-9/overview"
URL_MMRDA_MONO = "https://mmrda.maharashtra.gov.in/en/projects/transport/monorail/overview"
URL_MMMOCL = "https://www.mmmocl.co.in/"
URL_MMRCL_L3 = "https://www.mmrcl.com/"
URL_CIDCO_NMM = "https://cidco.maharashtra.gov.in/"

NETWORKS: list[dict[str, str]] = [
    {
        "network_id": "NET_WR_SUB",
        "network_name": "Western Railway Suburban",
        "mode": "suburban_rail",
        "operator": "Western Railway",
        "authority": "Indian Railways (Western Railway)",
        "line_or_corridor": "Western Line (Churchgate - Dahanu Road)",
        "network_status": "operational",
        "effective_from": "1867-04-12",
        "effective_to": "",
        "official_url": URL_WR_TIMETABLE,
        "notes": "Validated in Mumbai Atlas Datasets #001 and #002A.",
    },
    {
        "network_id": "NET_CR_MAIN",
        "network_name": "Central Railway Main Suburban",
        "mode": "suburban_rail",
        "operator": "Central Railway",
        "authority": "Indian Railways (Central Railway)",
        "line_or_corridor": "Central Main Line (CSMT - Kasara / Khopoli)",
        "network_status": "operational",
        "effective_from": "1853-04-16",
        "effective_to": "",
        "official_url": URL_CR_TIMETABLE,
        "notes": "Validated in Mumbai Atlas Datasets #001 and #002B.",
    },
    {
        "network_id": "NET_CR_HBR",
        "network_name": "Central Railway Harbour Line",
        "mode": "suburban_rail",
        "operator": "Central Railway",
        "authority": "Indian Railways (Central Railway)",
        "line_or_corridor": "Harbour Line (CSMT - Panvel / Goregaon)",
        "network_status": "operational",
        "effective_from": "1910-12-12",
        "effective_to": "",
        "official_url": URL_CR_TIMETABLE,
        "notes": "Operates shared WR/Harbour corridor between Mahim Junction and Goregaon.",
    },
    {
        "network_id": "NET_CR_THB",
        "network_name": "Central Railway Trans-Harbour Line",
        "mode": "suburban_rail",
        "operator": "Central Railway",
        "authority": "Indian Railways (Central Railway)",
        "line_or_corridor": "Trans-Harbour Line (Thane - Vashi / Panvel)",
        "network_status": "operational",
        "effective_from": "2004-11-09",
        "effective_to": "",
        "official_url": URL_CR_TIMETABLE,
        "notes": "Validated in Mumbai Atlas Datasets #001 and #002B.",
    },
    {
        "network_id": "NET_CR_PORT",
        "network_name": "Central Railway Port Line (Nerul - Uran)",
        "mode": "suburban_rail",
        "operator": "Central Railway",
        "authority": "Indian Railways (Central Railway) / CIDCO",
        "line_or_corridor": "Port Line (Nerul / CBD Belapur - Uran)",
        "network_status": "operational",
        "effective_from": "2018-11-11",
        "effective_to": "",
        "official_url": URL_CR_TIMETABLE,
        "notes": "Full corridor to Uran operational; Targhar commissioned in 2026.",
    },
    {
        "network_id": "NET_CR_VDP",
        "network_name": "Central Railway Vasai - Diva - Panvel MEMU",
        "mode": "suburban_rail",
        "operator": "Central Railway",
        "authority": "Indian Railways (Central Railway)",
        "line_or_corridor": "Vasai Road - Diva - Panvel Corridor",
        "network_status": "operational",
        "effective_from": "",
        "effective_to": "",
        "official_url": URL_CR_TIMETABLE,
        "notes": "MEMU/DEMU regional passenger corridor linking WR at Vasai Road with CR at Diva/Kopar/Panvel.",
    },
    {
        "network_id": "NET_MM_L1",
        "network_name": "Mumbai Metro Line 1 (Blue Line)",
        "mode": "metro",
        "operator": "MMOPL (Mumbai Metro One Pvt Ltd)",
        "authority": "MMRDA",
        "line_or_corridor": "Versova - Andheri - Ghatkopar",
        "network_status": "operational",
        "effective_from": "2014-06-08",
        "effective_to": "",
        "official_url": URL_MMRDA_L1,
        "notes": "Fully operational east-west elevated metro corridor.",
    },
    {
        "network_id": "NET_MM_L2A",
        "network_name": "Mumbai Metro Line 2A (Yellow Line)",
        "mode": "metro",
        "operator": "MMMOCL",
        "authority": "MMRDA",
        "line_or_corridor": "Dahisar East - D.N. Nagar (Andheri West)",
        "network_status": "operational",
        "effective_from": "2022-04-02",
        "effective_to": "",
        "official_url": URL_MMRDA_L2A,
        "notes": "Fully operational since Jan 2023.",
    },
    {
        "network_id": "NET_MM_L2B",
        "network_name": "Mumbai Metro Line 2B (Yellow Line Extension)",
        "mode": "metro",
        "operator": "MMMOCL",
        "authority": "MMRDA",
        "line_or_corridor": "D.N. Nagar - BKC - Chembur - Mandale",
        "network_status": "partial_operational",
        "effective_from": "2026-04-08",
        "effective_to": "",
        "official_url": URL_MMRDA_L2B,
        "notes": "Phase 1 (Mandale - Diamond Garden) opened 2026-04-08; Chembur interchange opened 2026-08-13; western section under construction.",
    },
    {
        "network_id": "NET_MM_L3",
        "network_name": "Mumbai Metro Line 3 (Aqua Line)",
        "mode": "metro",
        "operator": "MMRCL",
        "authority": "MMRCL (Mumbai Metro Rail Corporation Ltd)",
        "line_or_corridor": "Aarey JVLR - BKC - Worli - Cuffe Parade",
        "network_status": "operational",
        "effective_from": "2024-10-07",
        "effective_to": "",
        "official_url": URL_MMRCL_L3,
        "notes": "Full 33.5 km corridor operational since 2025-10-08.",
    },
    {
        "network_id": "NET_MM_L4",
        "network_name": "Mumbai Metro Line 4 / 4A (Green Line)",
        "mode": "metro",
        "operator": "MMMOCL",
        "authority": "MMRDA",
        "line_or_corridor": "Wadala - Kasarvadavali - Gaimukh",
        "network_status": "under_construction",
        "effective_from": "",
        "effective_to": "",
        "official_url": URL_MMRDA_L4,
        "notes": "Northern Thane stretch in trial runs as of Dec 2026; awaiting final CMRS commercial launch.",
    },
    {
        "network_id": "NET_MM_L5",
        "network_name": "Mumbai Metro Line 5 (Orange Line)",
        "mode": "metro",
        "operator": "MMMOCL",
        "authority": "MMRDA",
        "line_or_corridor": "Thane (Kapurbawdi) - Bhiwandi - Kalyan",
        "network_status": "under_construction",
        "effective_from": "",
        "effective_to": "",
        "official_url": URL_MMRDA_L5,
        "notes": "Phase 1 (Kapurbawdi - Dhamankar Naka) in trial runs as of Dec 2026.",
    },
    {
        "network_id": "NET_MM_L6",
        "network_name": "Mumbai Metro Line 6 (Pink Line)",
        "mode": "metro",
        "operator": "MMMOCL",
        "authority": "MMRDA",
        "line_or_corridor": "Swami Samarth Nagar - Jogeshwari - Kanjurmarg - Vikhroli",
        "network_status": "under_construction",
        "effective_from": "",
        "effective_to": "",
        "official_url": URL_MMRDA_L6,
        "notes": "Elevated east-west connector under construction as of Dec 2026.",
    },
    {
        "network_id": "NET_MM_L7",
        "network_name": "Mumbai Metro Line 7 (Red Line)",
        "mode": "metro",
        "operator": "MMMOCL",
        "authority": "MMRDA",
        "line_or_corridor": "Dahisar East - Gundavali (Andheri East)",
        "network_status": "operational",
        "effective_from": "2022-04-02",
        "effective_to": "",
        "official_url": URL_MMRDA_L7,
        "notes": "Fully operational; through-runs with Line 9 Phase 1 since 2026-04-08.",
    },
    {
        "network_id": "NET_MM_L7A",
        "network_name": "Mumbai Metro Line 7A (Red Line Airport Extension)",
        "mode": "metro",
        "operator": "MMMOCL",
        "authority": "MMRDA",
        "line_or_corridor": "Gundavali - CSMIA Terminal 2",
        "network_status": "under_construction",
        "effective_from": "",
        "effective_to": "",
        "official_url": URL_MMRDA_L7A,
        "notes": "Underground airport extension under construction as of Dec 2026.",
    },
    {
        "network_id": "NET_MM_L9",
        "network_name": "Mumbai Metro Line 9 (Red Line North Extension)",
        "mode": "metro",
        "operator": "MMMOCL",
        "authority": "MMRDA",
        "line_or_corridor": "Dahisar East - Mira-Bhayandar (Subhash Chandra Bose Ground)",
        "network_status": "partial_operational",
        "effective_from": "2026-04-08",
        "effective_to": "",
        "official_url": URL_MMRDA_L9,
        "notes": "Phase 1 (Dahisar East - Kashigaon) opened 2026-04-08; Phase 2 under construction.",
    },
    {
        "network_id": "NET_NMM_L1",
        "network_name": "Navi Mumbai Metro Line 1",
        "mode": "metro",
        "operator": "Maha Metro",
        "authority": "CIDCO",
        "line_or_corridor": "Belapur Terminal - Pendhar",
        "network_status": "operational",
        "effective_from": "2023-11-17",
        "effective_to": "",
        "official_url": URL_CIDCO_NMM,
        "notes": "Fully operational 11.1 km elevated corridor in Navi Mumbai.",
    },
    {
        "network_id": "NET_MONO_L1",
        "network_name": "Mumbai Monorail Line 1",
        "mode": "monorail",
        "operator": "MMMOCL",
        "authority": "MMRDA",
        "line_or_corridor": "Sant Gadge Maharaj Chowk (Jacob Circle) - Wadala - Chembur",
        "network_status": "temporarily_suspended",
        "effective_from": "2014-02-02",
        "effective_to": "2025-09-20",
        "official_url": URL_MMRDA_MONO,
        "notes": "Temporarily suspended since 2025-09-20 for CBTC and rolling stock overhaul; CMRS cleared Jun 2026 but reopening pending IIT Bombay guideway safety review.",
    },
]


def load_suburban_stations() -> dict[str, dict[str, str]]:
    """Load validated Dataset #001 stations indexed by station_id."""
    stations: dict[str, dict[str, str]] = {}
    with STATIONS_CSV.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            stations[row["station_id"]] = row
    return stations


def get_municipality_district(station_id: str | None, fallback_muni: str, fallback_dist: str) -> tuple[str, str]:
    """Return consistent municipality and district for MMR hubs."""
    mapping: dict[str, tuple[str, str]] = {
        "MSR011": ("Mumbai", "Mumbai City"),
        "MSR024": ("Mira-Bhayandar", "Thane"),
        "MSR025": ("Mira-Bhayandar", "Thane"),
        "MSR027": ("Vasai-Virar", "Palghar"),
        "MSR056": ("Thane", "Thane"),
        "MSR059": ("Thane", "Thane"),
        "MSR060": ("Kalyan-Dombivli", "Thane"),
        "MSR063": ("Kalyan-Dombivli", "Thane"),
        "MSR101": ("Navi Mumbai", "Thane"),
        "MSR102": ("Navi Mumbai", "Thane"),
        "MSR103": ("Navi Mumbai", "Thane"),
        "MSR104": ("Navi Mumbai", "Thane"),
        "MSR105": ("Navi Mumbai", "Thane"),
        "MSR106": ("Navi Mumbai", "Thane"),
        "MSR107": ("Panvel", "Raigad"),
        "MSR108": ("Panvel", "Raigad"),
        "MSR109": ("Panvel", "Raigad"),
        "MSR110": ("Panvel", "Raigad"),
    }
    if station_id and station_id in mapping:
        return mapping[station_id]
    return fallback_muni, fallback_dist


def make_conn(
    network_id: str,
    mode: str,
    station_or_node_name: str,
    external_station_id: str = "",
    external_station_code: str = "",
    connection_role: str = "rail_station",
    transfer_infrastructure: str = "shared_platform_complex",
    paid_area_transfer: str = "unknown",
    status: str = "operational",
    effective_from: str = "",
    effective_to: str = "",
    source_authority: str = "",
    source_document: str = "",
    source_url: str = "",
    source_page_or_section: str = "",
    evidence_grade: str = "A_official_operational",
    notes: str = "",
) -> dict[str, str]:
    return {
        "network_id": network_id,
        "mode": mode,
        "station_or_node_name": station_or_node_name,
        "external_station_id": external_station_id,
        "external_station_code": external_station_code,
        "connection_role": connection_role,
        "transfer_infrastructure": transfer_infrastructure,
        "paid_area_transfer": paid_area_transfer,
        "status": status,
        "effective_from": effective_from,
        "effective_to": effective_to,
        "source_authority": source_authority,
        "source_document": source_document,
        "source_url": source_url,
        "source_page_or_section": source_page_or_section,
        "evidence_grade": evidence_grade,
        "last_verified_date": AS_OF_DATE,
        "notes": notes,
    }


def build_hub_specs(stations: dict[str, dict[str, str]]) -> list[dict[str, Any]]:
    """Build ordered list of all candidate hubs with their verified connections."""

    def rail_conn(
        sid: str,
        network_id: str,
        infra: str = "shared_platform_complex",
        paid: str = "true",
        notes: str = "",
    ) -> dict[str, str]:
        st = stations[sid]
        is_wr = network_id == "NET_WR_SUB"
        return make_conn(
            network_id=network_id,
            mode="suburban_rail",
            station_or_node_name=st["station_name"],
            external_station_id=sid,
            external_station_code=st["station_code"],
            connection_role="rail_station",
            transfer_infrastructure=infra,
            paid_area_transfer=paid,
            status="operational",
            source_authority="Indian Railways (Western Railway)" if is_wr else "Indian Railways (Central Railway)",
            source_document="Mumbai Atlas Dataset #001 & Official WR/CR Suburban Timetable 2026",
            source_url=URL_WR_TIMETABLE if is_wr else URL_CR_TIMETABLE,
            source_page_or_section=f"station_id={sid} ({st['station_code']})",
            evidence_grade="A_official_operational",
            notes=notes,
        )

    def metro_conn(
        network_id: str,
        node_name: str,
        infra: str,
        status: str,
        effective_from: str,
        authority: str,
        doc: str,
        url: str,
        section: str,
        paid: str = "false",
        grade: str = "A_official_operational",
        notes: str = "",
    ) -> dict[str, str]:
        return make_conn(
            network_id=network_id,
            mode="metro",
            station_or_node_name=node_name,
            connection_role="metro_station",
            transfer_infrastructure=infra,
            paid_area_transfer=paid,
            status=status,
            effective_from=effective_from,
            source_authority=authority,
            source_document=doc,
            source_url=url,
            source_page_or_section=section,
            evidence_grade=grade,
            notes=notes,
        )

    def mono_conn(node_name: str, infra: str, notes: str) -> dict[str, str]:
        return make_conn(
            network_id="NET_MONO_L1",
            mode="monorail",
            station_or_node_name=node_name,
            connection_role="monorail_station",
            transfer_infrastructure=infra,
            paid_area_transfer="false",
            status="temporarily_suspended",
            effective_from="2014-02-02",
            effective_to="2025-09-20",
            source_authority="MMRDA / MMMOCL",
            source_document="MMRDA Mumbai Monorail Overview & 2025-2026 Overhaul Status",
            source_url=URL_MMRDA_MONO,
            source_page_or_section="Corridor Overview & Station Integration",
            evidence_grade="A_official_operational",
            notes=notes,
        )

    def hub_from_station(
        canonical_name: str,
        display_name: str,
        anchor_sid: str,
        location_type: str,
        connections: list[dict[str, str]],
        notes: str = "",
        muni_fallback: str = "Mumbai",
        dist_fallback: str = "Mumbai Suburban",
    ) -> dict[str, Any]:
        st = stations[anchor_sid]
        muni, dist = get_municipality_district(anchor_sid, muni_fallback, dist_fallback)
        return {
            "canonical_name": canonical_name,
            "display_name": display_name,
            "location_type": location_type,
            "latitude": st["latitude"],
            "longitude": st["longitude"],
            "municipality": muni,
            "district": dist,
            "connections": connections,
            "notes": notes,
        }

    hubs: list[dict[str, Any]] = []

    # 1. Major Multi-Mode & Cross-Zone Island City / Core Rail-Metro Hubs
    hubs.append(
        hub_from_station(
            "Churchgate",
            "Churchgate (WR / Metro Line 3)",
            "MSR001",
            "underground_surface_hub",
            [
                rail_conn("MSR001", "NET_WR_SUB", infra="underground_subway", paid="false"),
                metro_conn(
                    "NET_MM_L3",
                    "Churchgate (Metro Line 3)",
                    "underground_subway",
                    "operational",
                    "2025-10-08",
                    "MMRCL",
                    "Mumbai Metro Line 3 Station Integration & Phase 2B Commissioning",
                    URL_MMRCL_L3,
                    "Line 3 Station List & MMI Overview",
                    notes="Underground Aqua Line interchange serving Western Railway Churchgate terminus.",
                ),
            ],
            dist_fallback="Mumbai City",
        )
    )

    hubs.append(
        hub_from_station(
            "CSMT",
            "Chhatrapati Shivaji Maharaj Terminus (CR Main / Harbour / Metro Line 3)",
            "MSR038",
            "underground_surface_hub",
            [
                rail_conn("MSR038", "NET_CR_MAIN", infra="shared_platform_complex", paid="true"),
                rail_conn("MSR038", "NET_CR_HBR", infra="shared_platform_complex", paid="true"),
                metro_conn(
                    "NET_MM_L3",
                    "CSMT (Metro Line 3)",
                    "underground_subway",
                    "operational",
                    "2025-10-08",
                    "MMRCL",
                    "Mumbai Metro Line 3 Multimodal Integration Overview",
                    URL_MMRCL_L3,
                    "CSMT Underground Interchange",
                    notes="Direct underground interchange with Central and Harbour suburban terminus.",
                ),
            ],
            dist_fallback="Mumbai City",
        )
    )

    hubs.append(
        hub_from_station(
            "Grant Road",
            "Grant Road (WR / Metro Line 3)",
            "MSR004",
            "underground_surface_hub",
            [
                rail_conn("MSR004", "NET_WR_SUB", infra="street_level_mmi", paid="false"),
                metro_conn(
                    "NET_MM_L3",
                    "Grant Road (Metro Line 3)",
                    "street_level_mmi",
                    "operational",
                    "2025-10-08",
                    "MMRCL",
                    "Mumbai Metro Line 3 Phase 2B Station Integration",
                    URL_MMRCL_L3,
                    "Grant Road Station Overview",
                ),
            ],
            dist_fallback="Mumbai City",
        )
    )

    hubs.append(
        hub_from_station(
            "Mumbai Central",
            "Mumbai Central (WR / Metro Line 3)",
            "MSR005",
            "underground_surface_hub",
            [
                rail_conn("MSR005", "NET_WR_SUB", infra="underground_subway", paid="false"),
                metro_conn(
                    "NET_MM_L3",
                    "Mumbai Central (Metro Line 3)",
                    "underground_subway",
                    "operational",
                    "2025-10-08",
                    "MMRCL",
                    "Mumbai Metro Line 3 Multimodal Integration Overview",
                    URL_MMRCL_L3,
                    "Mumbai Central Interchange",
                ),
            ],
            dist_fallback="Mumbai City",
        )
    )

    hubs.append(
        hub_from_station(
            "Mahalaxmi - Jacob Circle",
            "Mahalaxmi / Sant Gadge Maharaj Chowk (WR / Metro Line 3 / Monorail)",
            "MSR006",
            "multimodal_precinct",
            [
                rail_conn("MSR006", "NET_WR_SUB", infra="street_level_mmi", paid="false"),
                metro_conn(
                    "NET_MM_L3",
                    "Mahalaxmi (Science Museum, Metro Line 3)",
                    "street_level_mmi",
                    "operational",
                    "2025-10-08",
                    "MMRCL",
                    "Mumbai Metro Line 3 Phase 2B Integration",
                    URL_MMRCL_L3,
                    "Mahalaxmi / Science Museum Station",
                ),
                mono_conn(
                    "Sant Gadge Maharaj Chowk (Jacob Circle)",
                    "pedestrian_skywalk",
                    "Southern Monorail terminus linked to Mahalaxmi rail/metro precinct; suspended since 2025-09-20.",
                ),
            ],
            dist_fallback="Mumbai City",
        )
    )

    hubs.append(
        hub_from_station(
            "Prabhadevi - Parel",
            "Prabhadevi - Parel (WR / CR Main)",
            "MSR008",
            "fob_connected_pair",
            [
                rail_conn(
                    "MSR008",
                    "NET_WR_SUB",
                    infra="dedicated_fob",
                    paid="true",
                    notes="Linked to Parel (CR) via railway foot overbridges.",
                ),
                rail_conn(
                    "MSR044",
                    "NET_CR_MAIN",
                    infra="dedicated_fob",
                    paid="true",
                    notes="Linked to Prabhadevi (WR) via railway foot overbridges.",
                ),
            ],
            notes="Cross-zone WR/CR FOB interchange pair.",
            dist_fallback="Mumbai City",
        )
    )

    hubs.append(
        hub_from_station(
            "Dadar",
            "Dadar (WR / CR Main / Metro Line 3)",
            "MSR009",
            "multimodal_precinct",
            [
                rail_conn(
                    "MSR009",
                    "NET_WR_SUB",
                    infra="dedicated_fob",
                    paid="true",
                    notes="Connected to Dadar Central (DR) by dedicated railway FOB network.",
                ),
                rail_conn(
                    "MSR045",
                    "NET_CR_MAIN",
                    infra="dedicated_fob",
                    paid="true",
                    notes="Connected to Dadar Western (DDR) by dedicated railway FOB network.",
                ),
                metro_conn(
                    "NET_MM_L3",
                    "Dadar (Metro Line 3)",
                    "street_level_mmi",
                    "operational",
                    "2025-05-10",
                    "MMRCL",
                    "Mumbai Metro Line 3 Phase 2A Multimodal Integration",
                    URL_MMRCL_L3,
                    "Dadar Underground Station",
                ),
            ],
            notes="Primary Mumbai rail-to-rail and rail-to-metro hub.",
            dist_fallback="Mumbai City",
        )
    )

    # 2. Central Main <-> Harbour Island/Inner Hubs
    for sid, cname in [("MSR039", "Masjid"), ("MSR040", "Sandhurst Road")]:
        hubs.append(
            hub_from_station(
                cname,
                f"{cname} (CR Main / Harbour)",
                sid,
                "shared_station_complex",
                [
                    rail_conn(sid, "NET_CR_MAIN"),
                    rail_conn(sid, "NET_CR_HBR"),
                ],
                dist_fallback="Mumbai City",
            )
        )

    hubs.append(
        hub_from_station(
            "Vadala Road",
            "Vadala Road / Wadala (CR Harbour / Monorail / Metro Line 4)",
            "MSR093",
            "multimodal_precinct",
            [
                rail_conn(
                    "MSR093",
                    "NET_CR_HBR",
                    infra="street_level_mmi",
                    paid="false",
                    notes="Also serves as internal Harbour branch junction (Panvel vs Goregaon).",
                ),
                mono_conn(
                    "Wadala Bridge / Bhakti Park Precinct",
                    "street_level_mmi",
                    "Monorail depot and corridor hub serving Wadala; suspended since 2025-09-20.",
                ),
                metro_conn(
                    "NET_MM_L4",
                    "Bhakti Park / Wadala (Metro Line 4)",
                    "street_level_mmi",
                    "under_construction",
                    "",
                    "MMRDA",
                    "MMRDA Metro Line 4 Overview & DPR Traffic Integration",
                    URL_MMRDA_L4,
                    "Southern Terminus / Wadala Interchange",
                    grade="B_official_dpr_or_tender",
                ),
            ],
            dist_fallback="Mumbai City",
        )
    )

    hubs.append(
        hub_from_station(
            "Kurla",
            "Kurla (CR Main / Harbour / Metro Line 2B)",
            "MSR048",
            "multimodal_precinct",
            [
                rail_conn("MSR048", "NET_CR_MAIN"),
                rail_conn("MSR048", "NET_CR_HBR"),
                metro_conn(
                    "NET_MM_L2B",
                    "Kurla East (Metro Line 2B)",
                    "street_level_mmi",
                    "under_construction",
                    "",
                    "MMRDA",
                    "MMRDA Metro Line 2B Overview",
                    URL_MMRDA_L2B,
                    "Interchange with Central & Harbour Suburban Railway at Kurla",
                    grade="B_official_dpr_or_tender",
                ),
            ],
        )
    )

    # 3. WR <-> Harbour Shared Corridor Hubs (Mahim to Goregaon) + Metro Links
    wr_harbour_hubs = [
        ("MSR011", "Mahim Junction", []),
        (
            "MSR012",
            "Bandra",
            [
                metro_conn(
                    "NET_MM_L2B",
                    "Bandra (Metro Line 2B)",
                    "street_level_mmi",
                    "under_construction",
                    "",
                    "MMRDA",
                    "MMRDA Metro Line 2B Overview",
                    URL_MMRDA_L2B,
                    "Bandra Suburban Railway Interchange",
                    grade="B_official_dpr_or_tender",
                )
            ],
        ),
        ("MSR013", "Khar Road", []),
        (
            "MSR014",
            "Santacruz",
            [
                metro_conn(
                    "NET_MM_L3",
                    "Santacruz (Metro Line 3)",
                    "pedestrian_skywalk",
                    "operational",
                    "2024-10-07",
                    "MMRCL",
                    "Mumbai Metro Line 3 Phase 1 Station Integration",
                    URL_MMRCL_L3,
                    "Santacruz Pedestrian Skywalk Interchange",
                )
            ],
        ),
        ("MSR015", "Vile Parle", []),
        (
            "MSR016",
            "Andheri",
            [
                metro_conn(
                    "NET_MM_L1",
                    "Andheri (Metro Line 1)",
                    "dedicated_fob",
                    "operational",
                    "2014-06-08",
                    "MMRDA",
                    "MMRDA Metro Line 1 Overview",
                    URL_MMRDA_L1,
                    "Interchange with Western Suburban Railway at Andheri",
                )
            ],
        ),
        (
            "MSR017",
            "Jogeshwari",
            [
                metro_conn(
                    "NET_MM_L6",
                    "Jogeshwari (Metro Line 6)",
                    "dedicated_fob",
                    "under_construction",
                    "",
                    "MMRDA",
                    "MMRDA Metro Line 6 Overview",
                    URL_MMRDA_L6,
                    "Interchange with Western Suburban Railway at Jogeshwari",
                    grade="B_official_dpr_or_tender",
                )
            ],
        ),
        ("MSR018", "Ram Mandir", []),
        ("MSR019", "Goregaon", []),
    ]
    for sid, cname, extra_conns in wr_harbour_hubs:
        loc_type = "multimodal_precinct" if extra_conns else "shared_station_complex"
        suffix = " (WR / Harbour / Metro)" if extra_conns else " (WR / Harbour)"
        hubs.append(
            hub_from_station(
                cname,
                f"{cname}{suffix}",
                sid,
                loc_type,
                [
                    rail_conn(sid, "NET_WR_SUB"),
                    rail_conn(sid, "NET_CR_HBR"),
                    *extra_conns,
                ],
            )
        )

    # 4. Eastern Suburbs & Harbour Rail-Metro-Monorail Hubs
    hubs.append(
        hub_from_station(
            "Ghatkopar",
            "Ghatkopar (CR Main / Metro Line 1)",
            "MSR050",
            "fob_connected_pair",
            [
                rail_conn("MSR050", "NET_CR_MAIN", infra="dedicated_fob", paid="false"),
                metro_conn(
                    "NET_MM_L1",
                    "Ghatkopar (Metro Line 1)",
                    "dedicated_fob",
                    "operational",
                    "2014-06-08",
                    "MMRDA",
                    "MMRDA Metro Line 1 Overview",
                    URL_MMRDA_L1,
                    "Interchange with Central Suburban Railway at Ghatkopar",
                ),
            ],
        )
    )

    hubs.append(
        hub_from_station(
            "Kanjurmarg",
            "Kanjurmarg (CR Main / Metro Line 6)",
            "MSR052",
            "multimodal_precinct",
            [
                rail_conn("MSR052", "NET_CR_MAIN", infra="dedicated_fob", paid="false"),
                metro_conn(
                    "NET_MM_L6",
                    "Kanjurmarg (Metro Line 6)",
                    "dedicated_fob",
                    "under_construction",
                    "",
                    "MMRDA",
                    "MMRDA Metro Line 6 Overview",
                    URL_MMRDA_L6,
                    "Interchange with Central Railway at Kanjurmarg",
                    grade="B_official_dpr_or_tender",
                ),
            ],
        )
    )

    hubs.append(
        hub_from_station(
            "Chembur",
            "Chembur (CR Harbour / Metro Line 2B / Monorail)",
            "MSR098",
            "multimodal_precinct",
            [
                rail_conn("MSR098", "NET_CR_HBR", infra="dedicated_fob", paid="false"),
                metro_conn(
                    "NET_MM_L2B",
                    "Chembur (Metro Line 2B)",
                    "dedicated_fob",
                    "operational",
                    "2026-08-13",
                    "MMRDA / MMMOCL",
                    "MMRDA Metro Line 2B Overview & Aug 2026 Chembur Extension",
                    URL_MMRDA_L2B,
                    "Chembur Railway & Monorail Interchange",
                    notes="Added to operational Line 2B Phase 1 stretch on 2026-08-13.",
                ),
                mono_conn(
                    "Chembur (Monorail)",
                    "street_level_mmi",
                    "Eastern Monorail terminus at Chembur (short street-level walk to Harbour Line); suspended since 2025-09-20.",
                ),
            ],
        )
    )

    hubs.append(
        hub_from_station(
            "Mankhurd",
            "Mankhurd (CR Harbour / Metro Line 2B)",
            "MSR100",
            "multimodal_precinct",
            [
                rail_conn("MSR100", "NET_CR_HBR", infra="street_level_mmi", paid="false"),
                metro_conn(
                    "NET_MM_L2B",
                    "Mankhurd (Metro Line 2B)",
                    "street_level_mmi",
                    "operational",
                    "2026-04-08",
                    "MMRDA / MMMOCL",
                    "MMRDA Metro Line 2B Overview & Phase 1 Commissioning",
                    URL_MMRDA_L2B,
                    "Mankhurd Suburban Railway Interchange",
                ),
            ],
        )
    )

    # 5. Northern MMR Suburban Network Interchanges (Thane, Diva, Kopar, Vasai Road, Kalyan)
    hubs.append(
        hub_from_station(
            "Thane",
            "Thane (CR Main / Trans-Harbour)",
            "MSR056",
            "shared_station_complex",
            [
                rail_conn("MSR056", "NET_CR_MAIN"),
                rail_conn("MSR056", "NET_CR_THB"),
            ],
        )
    )

    hubs.append(
        hub_from_station(
            "Diva Junction",
            "Diva Junction (CR Main / Vasai - Diva - Panvel)",
            "MSR059",
            "shared_station_complex",
            [
                rail_conn("MSR059", "NET_CR_MAIN"),
                rail_conn("MSR059", "NET_CR_VDP"),
            ],
        )
    )

    hubs.append(
        hub_from_station(
            "Kopar",
            "Kopar (CR Main / Vasai - Diva - Panvel)",
            "MSR060",
            "shared_station_complex",
            [
                rail_conn("MSR060", "NET_CR_MAIN", notes="Lower-level Central Main Line platforms."),
                rail_conn("MSR060", "NET_CR_VDP", notes="Upper-level Vasai - Diva - Panvel platforms."),
            ],
        )
    )

    hubs.append(
        hub_from_station(
            "Vasai Road",
            "Vasai Road (WR / Vasai - Diva - Panvel)",
            "MSR027",
            "shared_station_complex",
            [
                rail_conn("MSR027", "NET_WR_SUB"),
                rail_conn("MSR027", "NET_CR_VDP"),
            ],
        )
    )

    hubs.append(
        hub_from_station(
            "Kalyan Junction",
            "Kalyan Junction (CR Main / Metro Line 5)",
            "MSR063",
            "multimodal_precinct",
            [
                rail_conn(
                    "MSR063",
                    "NET_CR_MAIN",
                    infra="street_level_mmi",
                    paid="false",
                    notes="Also serves as internal Central Main branch junction (Kasara vs Khopoli).",
                ),
                metro_conn(
                    "NET_MM_L5",
                    "Kalyan APMC / Kalyan (Metro Line 5)",
                    "street_level_mmi",
                    "under_construction",
                    "",
                    "MMRDA",
                    "MMRDA Metro Line 5 Overview",
                    URL_MMRDA_L5,
                    "Kalyan Terminus Integration",
                    grade="B_official_dpr_or_tender",
                ),
            ],
        )
    )

    # 6. Navi Mumbai & Panvel Multi-Corridor Rail + Navi Mumbai Metro Hubs
    for sid, cname in [
        ("MSR101", "Vashi"),
        ("MSR102", "Sanpada"),
        ("MSR103", "Juinagar"),
        ("MSR107", "Kharghar"),
        ("MSR108", "Mansarovar"),
        ("MSR109", "Khandeshwar"),
    ]:
        hubs.append(
            hub_from_station(
                cname,
                f"{cname} (CR Harbour / Trans-Harbour)",
                sid,
                "shared_station_complex",
                [
                    rail_conn(sid, "NET_CR_HBR"),
                    rail_conn(sid, "NET_CR_THB"),
                ],
            )
        )

    for sid, cname in [("MSR104", "Nerul"), ("MSR105", "Seawoods-Darave-Karave")]:
        hubs.append(
            hub_from_station(
                cname,
                f"{cname} (CR Harbour / Trans-Harbour / Port Line)",
                sid,
                "shared_station_complex",
                [
                    rail_conn(sid, "NET_CR_HBR"),
                    rail_conn(sid, "NET_CR_THB"),
                    rail_conn(sid, "NET_CR_PORT"),
                ],
            )
        )

    hubs.append(
        hub_from_station(
            "CBD Belapur",
            "CBD Belapur (CR Harbour / Trans-Harbour / Port Line / Navi Mumbai Metro Line 1)",
            "MSR106",
            "multimodal_precinct",
            [
                rail_conn("MSR106", "NET_CR_HBR"),
                rail_conn("MSR106", "NET_CR_THB"),
                rail_conn("MSR106", "NET_CR_PORT"),
                metro_conn(
                    "NET_NMM_L1",
                    "Belapur Terminal (Navi Mumbai Metro Line 1)",
                    "street_level_mmi",
                    "operational",
                    "2023-11-17",
                    "CIDCO / Maha Metro",
                    "Navi Mumbai Metro Line 1 Official Corridor Integration",
                    URL_CIDCO_NMM,
                    "Belapur Terminal Multimodal Hub",
                ),
            ],
        )
    )

    hubs.append(
        hub_from_station(
            "Panvel",
            "Panvel (CR Harbour / Trans-Harbour / Vasai - Diva - Panvel)",
            "MSR110",
            "shared_station_complex",
            [
                rail_conn("MSR110", "NET_CR_HBR"),
                rail_conn("MSR110", "NET_CR_THB"),
                rail_conn("MSR110", "NET_CR_VDP"),
            ],
        )
    )

    # 7. Dedicated Metro-to-Metro & Metro-to-HSR Hubs (Non-Suburban Anchored)
    hubs.extend(
        [
            {
                "canonical_name": "D.N. Nagar - Andheri West",
                "display_name": "D.N. Nagar / Andheri West (Metro Line 1 / Line 2A / Line 2B)",
                "location_type": "fob_connected_pair",
                "latitude": "19.128060",
                "longitude": "72.830280",
                "municipality": "Mumbai",
                "district": "Mumbai Suburban",
                "connections": [
                    metro_conn(
                        "NET_MM_L1",
                        "D.N. Nagar (Metro Line 1)",
                        "dedicated_fob",
                        "operational",
                        "2014-06-08",
                        "MMRDA",
                        "MMRDA Metro Line 1 & Line 2A Overviews",
                        URL_MMRDA_L2A,
                        "Interchange between Metro Line 1 and Line 2A",
                    ),
                    metro_conn(
                        "NET_MM_L2A",
                        "Andheri West (Metro Line 2A)",
                        "dedicated_fob",
                        "operational",
                        "2023-01-20",
                        "MMRDA / MMMOCL",
                        "MMRDA Metro Line 2A Overview",
                        URL_MMRDA_L2A,
                        "Andheri West / D.N. Nagar Interchange",
                    ),
                    metro_conn(
                        "NET_MM_L2B",
                        "D.N. Nagar (Metro Line 2B)",
                        "same_concourse",
                        "under_construction",
                        "",
                        "MMRDA",
                        "MMRDA Metro Line 2B Overview",
                        URL_MMRDA_L2B,
                        "Western Terminus Continuation of Yellow Line",
                        grade="B_official_dpr_or_tender",
                    ),
                ],
                "notes": "Operational FOB interchange between Blue Line (L1) and Yellow Line (L2A).",
            },
            {
                "canonical_name": "WEH - Gundavali",
                "display_name": "Western Express Highway / Gundavali (Metro Line 1 / Line 7)",
                "location_type": "fob_connected_pair",
                "latitude": "19.115020",
                "longitude": "72.855170",
                "municipality": "Mumbai",
                "district": "Mumbai Suburban",
                "connections": [
                    metro_conn(
                        "NET_MM_L1",
                        "Western Express Highway (Metro Line 1)",
                        "dedicated_fob",
                        "operational",
                        "2014-06-08",
                        "MMRDA",
                        "MMRDA Metro Line 1 & Line 7 Overviews",
                        URL_MMRDA_L7,
                        "Interchange between Metro Line 1 and Line 7",
                    ),
                    metro_conn(
                        "NET_MM_L7",
                        "Gundavali (Metro Line 7)",
                        "dedicated_fob",
                        "operational",
                        "2023-01-20",
                        "MMRDA / MMMOCL",
                        "MMRDA Metro Line 7 Overview",
                        URL_MMRDA_L7,
                        "Gundavali - WEH Pedestrian FOB",
                    ),
                ],
                "notes": "Operational FOB interchange linking Blue Line (L1) and Red Line (L7).",
            },
            {
                "canonical_name": "Marol Naka",
                "display_name": "Marol Naka (Metro Line 1 / Metro Line 3)",
                "location_type": "underground_surface_hub",
                "latitude": "19.108190",
                "longitude": "72.879540",
                "municipality": "Mumbai",
                "district": "Mumbai Suburban",
                "connections": [
                    metro_conn(
                        "NET_MM_L1",
                        "Marol Naka (Metro Line 1)",
                        "underground_subway",
                        "operational",
                        "2014-06-08",
                        "MMRDA",
                        "MMRDA Metro Line 1 Overview",
                        URL_MMRDA_L1,
                        "Interchange with Metro Line 3 at Marol Naka",
                    ),
                    metro_conn(
                        "NET_MM_L3",
                        "Marol Naka (Metro Line 3)",
                        "underground_subway",
                        "operational",
                        "2024-10-07",
                        "MMRCL",
                        "Mumbai Metro Line 3 Phase 1 Station Integration",
                        URL_MMRCL_L3,
                        "Marol Naka Interchange",
                    ),
                ],
                "notes": "Operational elevated-to-underground interchange between Line 1 and Line 3.",
            },
            {
                "canonical_name": "Dahisar East",
                "display_name": "Dahisar East (Metro Line 2A / Line 7 / Line 9)",
                "location_type": "shared_station_complex",
                "latitude": "19.251100",
                "longitude": "72.867000",
                "municipality": "Mumbai",
                "district": "Mumbai Suburban",
                "connections": [
                    metro_conn(
                        "NET_MM_L2A",
                        "Dahisar East (Metro Line 2A)",
                        "same_concourse",
                        "operational",
                        "2022-04-02",
                        "MMRDA / MMMOCL",
                        "MMRDA Metro Line 2A Overview",
                        URL_MMRDA_L2A,
                        "Dahisar East Interchange Hub",
                        paid="true",
                    ),
                    metro_conn(
                        "NET_MM_L7",
                        "Dahisar East (Metro Line 7)",
                        "same_concourse",
                        "operational",
                        "2022-04-02",
                        "MMRDA / MMMOCL",
                        "MMRDA Metro Line 7 Overview",
                        URL_MMRDA_L7,
                        "Dahisar East Interchange Hub",
                        paid="true",
                    ),
                    metro_conn(
                        "NET_MM_L9",
                        "Dahisar East (Metro Line 9)",
                        "same_concourse",
                        "operational",
                        "2026-04-08",
                        "MMRDA / MMMOCL",
                        "MMRDA Metro Line 9 Phase 1 Commissioning",
                        URL_MMRDA_L9,
                        "Integrated through-running with Line 7 to Kashigaon",
                        paid="true",
                    ),
                ],
                "notes": "Major northern Mumbai metro hub linking Yellow Line (2A) and Red Line (7/9).",
            },
            {
                "canonical_name": "BKC",
                "display_name": "Bandra Kurla Complex (Metro Line 3 / Line 2B)",
                "location_type": "multimodal_precinct",
                "latitude": "19.060600",
                "longitude": "72.854700",
                "municipality": "Mumbai",
                "district": "Mumbai Suburban",
                "connections": [
                    metro_conn(
                        "NET_MM_L3",
                        "BKC (Metro Line 3)",
                        "underground_subway",
                        "operational",
                        "2024-10-07",
                        "MMRCL",
                        "Mumbai Metro Line 3 Phase 1 Station Integration",
                        URL_MMRCL_L3,
                        "BKC Multimodal Hub",
                    ),
                    metro_conn(
                        "NET_MM_L2B",
                        "BKC (Metro Line 2B)",
                        "street_level_mmi",
                        "under_construction",
                        "",
                        "MMRDA",
                        "MMRDA Metro Line 2B Overview",
                        URL_MMRDA_L2B,
                        "BKC Interchange",
                        grade="B_official_dpr_or_tender",
                    ),
                ],
                "notes": "Line 3 leg operational; Line 2B interchange under construction (intercity HSR deferred from urban transit v1.0.0).",
            },
            {
                "canonical_name": "Aarey JVLR",
                "display_name": "Aarey JVLR (Metro Line 3 / Metro Line 6)",
                "location_type": "multimodal_precinct",
                "latitude": "19.130400",
                "longitude": "72.884300",
                "municipality": "Mumbai",
                "district": "Mumbai Suburban",
                "connections": [
                    metro_conn(
                        "NET_MM_L3",
                        "Aarey JVLR (Metro Line 3)",
                        "street_level_mmi",
                        "operational",
                        "2024-10-07",
                        "MMRCL",
                        "Mumbai Metro Line 3 Phase 1 Station Integration",
                        URL_MMRCL_L3,
                        "Aarey JVLR Northern Terminus",
                    ),
                    metro_conn(
                        "NET_MM_L6",
                        "SEEPZ Village / Aarey JVLR (Metro Line 6)",
                        "pedestrian_skywalk",
                        "under_construction",
                        "",
                        "MMRDA",
                        "MMRDA Metro Line 6 Overview",
                        URL_MMRDA_L6,
                        "Aarey JVLR / SEEPZ Metro Line 3 Interchange",
                        grade="B_official_dpr_or_tender",
                    ),
                ],
                "notes": "Line 3 northern terminus operational; Line 6 east-west interchange under construction.",
            },
            {
                "canonical_name": "JVLR Junction - Jogeshwari East",
                "display_name": "JVLR Junction / Jogeshwari East (Metro Line 7 / Metro Line 6)",
                "location_type": "multimodal_precinct",
                "latitude": "19.140000",
                "longitude": "72.855000",
                "municipality": "Mumbai",
                "district": "Mumbai Suburban",
                "connections": [
                    metro_conn(
                        "NET_MM_L7",
                        "Jogeshwari East / JVLR Junction (Metro Line 7)",
                        "pedestrian_skywalk",
                        "operational",
                        "2023-01-20",
                        "MMRDA / MMMOCL",
                        "MMRDA Metro Line 7 Overview",
                        URL_MMRDA_L7,
                        "JVLR Junction Interchange on Western Express Highway",
                    ),
                    metro_conn(
                        "NET_MM_L6",
                        "Shyam Nagar / JVLR (Metro Line 6)",
                        "pedestrian_skywalk",
                        "under_construction",
                        "",
                        "MMRDA",
                        "MMRDA Metro Line 6 Overview",
                        URL_MMRDA_L6,
                        "JVLR Interchange with Metro Line 7",
                        grade="B_official_dpr_or_tender",
                    ),
                ],
                "notes": "Line 7 operational on WEH; Line 6 east-west interchange under construction (~3 km west of Aarey JVLR Line 3).",
            },
            {
                "canonical_name": "CSMIA Terminal 2",
                "display_name": "CSMIA Terminal 2 (Metro Line 3 / Metro Line 7A)",
                "location_type": "underground_surface_hub",
                "latitude": "19.097400",
                "longitude": "72.871900",
                "municipality": "Mumbai",
                "district": "Mumbai Suburban",
                "connections": [
                    metro_conn(
                        "NET_MM_L3",
                        "CSMIA Terminal 2 (Metro Line 3)",
                        "underground_subway",
                        "operational",
                        "2024-10-07",
                        "MMRCL",
                        "Mumbai Metro Line 3 Phase 1 Station Integration",
                        URL_MMRCL_L3,
                        "CSMIA T2 Underground Station",
                    ),
                    metro_conn(
                        "NET_MM_L7A",
                        "CSMIA Terminal 2 (Metro Line 7A)",
                        "underground_subway",
                        "under_construction",
                        "",
                        "MMRDA",
                        "MMRDA Metro Line 7A Overview",
                        URL_MMRDA_L7A,
                        "Airport T2 Underground Interchange",
                        grade="B_official_dpr_or_tender",
                    ),
                ],
                "notes": "Line 3 operational; Line 7A airport link under construction.",
            },
            {
                "canonical_name": "Kapurbawdi",
                "display_name": "Kapurbawdi (Metro Line 4 / Metro Line 5)",
                "location_type": "shared_station_complex",
                "latitude": "19.220000",
                "longitude": "72.975000",
                "municipality": "Thane",
                "district": "Thane",
                "connections": [
                    metro_conn(
                        "NET_MM_L4",
                        "Kapurbawdi (Metro Line 4)",
                        "same_concourse",
                        "under_construction",
                        "",
                        "MMRDA",
                        "MMRDA Metro Line 4 Overview",
                        URL_MMRDA_L4,
                        "Kapurbawdi Interchange with Line 5",
                        grade="B_official_dpr_or_tender",
                    ),
                    metro_conn(
                        "NET_MM_L5",
                        "Kapurbawdi (Metro Line 5)",
                        "same_concourse",
                        "under_construction",
                        "",
                        "MMRDA",
                        "MMRDA Metro Line 5 Overview",
                        URL_MMRDA_L5,
                        "Kapurbawdi Western Terminus & Line 4 Interchange",
                        grade="B_official_dpr_or_tender",
                    ),
                ],
                "notes": "Thane metro-to-metro interchange hub under construction / trial runs.",
            },
        ]
    )

    return hubs


EXCLUDED_PROXIMITY_CANDIDATES: list[dict[str, str]] = [
    {
        "candidate_pair": "Matunga Road (WR, MSR010) vs Matunga (CR, MSR046)",
        "exclusion_reason": "street_proximity_only",
        "details": "Approximately 450 m apart on city streets with no dedicated railway foot overbridge or official interchange designation.",
        "last_verified_date": AS_OF_DATE,
    },
    {
        "candidate_pair": "Lower Parel (WR, MSR007) vs Currey Road (CR, MSR043)",
        "exclusion_reason": "street_proximity_only",
        "details": "Nearby stations on parallel corridors without a direct integrated railway transfer bridge.",
        "last_verified_date": AS_OF_DATE,
    },
    {
        "candidate_pair": "Bandra Colony (Metro Line 3) vs Bandra (WR/Harbour, MSR012)",
        "exclusion_reason": "street_proximity_only",
        "details": "Located on the Western Express Highway corridor rather than directly integrated into Bandra railway station.",
        "last_verified_date": AS_OF_DATE,
    },
    {
        "candidate_pair": "Belpada (Navi Mumbai Metro L1) vs Kharghar (CR Harbour, MSR107)",
        "exclusion_reason": "unverified_official_interchange",
        "details": "Close proximity along Sion-Panvel Highway, but Belapur Terminal is the primary documented rail-metro interchange.",
        "last_verified_date": AS_OF_DATE,
    },
    {
        "candidate_pair": "Pethali-Taloja (Navi Mumbai Metro L1) vs Taloja Panchnand (CR VDP, MSR131)",
        "exclusion_reason": "unverified_official_interchange",
        "details": "Proximity noted in secondary coverage without formal shared-concourse or FOB interchange documentation.",
        "last_verified_date": AS_OF_DATE,
    },
    {
        "candidate_pair": "Turbhe (MSR116) / Targhar (MSR117) intra-corridor splits",
        "exclusion_reason": "intra_network_branch_junction",
        "details": "Branch junctions within a single network_id (Trans-Harbour and Port Line respectively), not cross-network or cross-mode interchanges.",
        "last_verified_date": AS_OF_DATE,
    },
    {
        "candidate_pair": "Borivali (WR, MSR022) rare Harbour train 91491",
        "exclusion_reason": "non_regular_corridor_service",
        "details": "Only 1 exceptional daily Harbour run (91491) terminates at Borivali in Dataset #002B; regular Harbour corridor terminates at Goregaon.",
        "last_verified_date": AS_OF_DATE,
    },
    {
        "candidate_pair": "Teen Hath Naka (Metro Line 4) vs Thane (CR Main/Trans-Harbour, MSR056)",
        "exclusion_reason": "street_proximity_only",
        "details": "Approximately 2.5 km apart along LBS Marg / Eastern Express Highway without direct pedestrian interchange infrastructure.",
        "last_verified_date": AS_OF_DATE,
    },
    {
        "candidate_pair": "Mumbai BKC High Speed Rail Terminus (MAHSR) at BKC",
        "exclusion_reason": "out_of_scope_intercity_mode",
        "details": "National intercity high-speed rail project deferred from v1.0.0 urban/suburban MMR transit interchange scope.",
        "last_verified_date": AS_OF_DATE,
    },
]


def compute_hub_rollups(connections: list[dict[str, str]]) -> dict[str, Any]:
    """Deterministically compute hub-level class, status, and counts from connections."""
    all_modes = {c["mode"] for c in connections}
    all_networks = {c["network_id"] for c in connections}
    mode_to_networks: dict[str, set[str]] = defaultdict(set)
    for c in connections:
        mode_to_networks[c["mode"]].add(c["network_id"])

    has_mode_interchange = len(all_modes) >= 2
    has_network_interchange = any(len(nets) >= 2 for nets in mode_to_networks.values())

    if has_mode_interchange and has_network_interchange:
        interchange_class = "both"
    elif has_mode_interchange:
        interchange_class = "mode"
    else:
        interchange_class = "network"

    statuses = {c["status"] for c in connections}
    op_conns = [c for c in connections if c["status"] == "operational"]
    op_modes = {c["mode"] for c in op_conns}
    op_networks = {c["network_id"] for c in op_conns}

    if len(op_conns) == len(connections):
        hub_status = "operational"
    elif len(op_networks) >= 2 or (len(op_networks) >= 1 and "temporarily_suspended" in statuses):
        hub_status = "partial_operational"
    elif "temporarily_suspended" in statuses:
        hub_status = "temporarily_suspended"
    elif "under_construction" in statuses:
        hub_status = "under_construction"
    else:
        hub_status = "planned"

    return {
        "interchange_class": interchange_class,
        "hub_status": hub_status,
        "operational_modes_count": len(op_modes),
        "operational_networks_count": len(op_networks),
        "total_connections_count": len(connections),
        "distinct_networks_count": len(all_networks),
    }


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_data_dictionary() -> list[dict[str, str]]:
    entries = [
        ("networks.csv", "network_id", "string", "Primary key identifying a distinct transit network or metro line (e.g. NET_WR_SUB, NET_MM_L3)."),
        ("networks.csv", "network_name", "string", "Human-readable name of the transit network or corridor."),
        ("networks.csv", "mode", "enum", "Transport mode: suburban_rail, metro, monorail, bus, ferry."),
        ("networks.csv", "operator", "string", "Operating agency (e.g. Western Railway, Central Railway, MMMOCL, MMRCL, Maha Metro)."),
        ("networks.csv", "authority", "string", "Owning or statutory planning authority (e.g. Indian Railways, MMRDA, MMRCL, CIDCO, NHSRCL)."),
        ("networks.csv", "line_or_corridor", "string", "Official route or corridor span."),
        ("networks.csv", "network_status", "enum", "Operational state as of release date: operational, partial_operational, temporarily_suspended, under_construction, planned."),
        ("networks.csv", "effective_from", "date_or_empty", "ISO opening date (YYYY-MM-DD or YYYY-MM) when officially documented; empty otherwise."),
        ("networks.csv", "effective_to", "date_or_empty", "ISO suspension or decommission date when applicable; empty while active."),
        ("networks.csv", "official_url", "url", "Primary authoritative reference URL for the network."),
        ("networks.csv", "notes", "string", "Concise provenance or operational context."),
        ("interchanges.csv", "interchange_id", "string", "Primary key for a physical interchange hub (MTI001, MTI002, ...)."),
        ("interchanges.csv", "canonical_name", "string", "Canonical short hub name."),
        ("interchanges.csv", "display_name", "string", "Descriptive hub name listing key connected systems."),
        ("interchanges.csv", "interchange_class", "enum", "Computed hub classification across all tracked legs (operational, suspended, and under construction): mode (cross-mode only), network (cross-network within 1 mode), or both."),
        ("interchanges.csv", "location_type", "enum", "Physical layout: shared_station_complex, fob_connected_pair, underground_surface_hub, multimodal_precinct."),
        ("interchanges.csv", "latitude", "float", "WGS84 latitude of the physical hub anchor."),
        ("interchanges.csv", "longitude", "float", "WGS84 longitude of the physical hub anchor."),
        ("interchanges.csv", "municipality", "string", "Municipal corporation or city within MMR."),
        ("interchanges.csv", "district", "string", "Maharashtra administrative district."),
        ("interchanges.csv", "hub_status", "enum", "Aggregate interchange-transfer capability rolled up from station-level interchange_connections.status (which may differ from line-level networks.network_status for partial_operational lines such as Metro L2B/L9): operational = all tracked legs operational; partial_operational = >=2 operational networks OR >=1 operational leg alongside a temporarily_suspended leg; temporarily_suspended = 0 operational legs with a suspended leg; under_construction = <2 operational networks with no suspended leg and >=1 under_construction leg; planned = all planned."),
        ("interchanges.csv", "operational_modes_count", "integer", "Count of distinct modes with status=operational at this hub (currently operational legs only)."),
        ("interchanges.csv", "operational_networks_count", "integer", "Count of distinct network_ids with status=operational at this hub (currently operational legs only)."),
        ("interchanges.csv", "total_connections_count", "integer", "Total tracked connection rows at this hub across all statuses (operational, temporarily_suspended, under_construction, planned)."),
        ("interchanges.csv", "last_verified_date", "date", "ISO verification date (YYYY-MM-DD)."),
        ("interchanges.csv", "notes", "string", "Hub-level notes."),
        ("interchange_connections.csv", "connection_id", "string", "Primary key for a hub-to-network participation row (MTC0001, ...)."),
        ("interchange_connections.csv", "interchange_id", "string", "Foreign key to interchanges.interchange_id."),
        ("interchange_connections.csv", "network_id", "string", "Foreign key to networks.network_id."),
        ("interchange_connections.csv", "mode", "enum", "Transport mode matching networks.mode."),
        ("interchange_connections.csv", "station_or_node_name", "string", "Station or node name on that specific network."),
        ("interchange_connections.csv", "external_station_id", "string_or_empty", "Foreign key to Mumbai Atlas Dataset #001 station_id (MSR001-MSR133) for suburban_rail rows; empty otherwise."),
        ("interchange_connections.csv", "external_station_code", "string_or_empty", "Official Indian Railways station code when mode=suburban_rail; empty otherwise."),
        ("interchange_connections.csv", "connection_role", "enum", "Role of the node: rail_station, metro_station, monorail_station, bus_terminal, ferry_jetty."),
        ("interchange_connections.csv", "transfer_infrastructure", "enum", "Documented transfer facility: same_concourse, shared_platform_complex, dedicated_fob, pedestrian_skywalk, underground_subway, street_level_mmi."),
        ("interchange_connections.csv", "paid_area_transfer", "enum", "Whether transfer remains inside a single paid fare zone: true, false, or unknown."),
        ("interchange_connections.csv", "status", "enum", "Connection status: operational, temporarily_suspended, under_construction, planned."),
        ("interchange_connections.csv", "effective_from", "date_or_empty", "ISO opening date (YYYY-MM-DD or YYYY-MM) when officially documented."),
        ("interchange_connections.csv", "effective_to", "date_or_empty", "ISO suspension/end date when applicable (e.g. 2025-09-20 for Mumbai Monorail)."),
        ("interchange_connections.csv", "source_authority", "string", "Connection-level authoritative body or joint owner/operator of record backing this specific connection (may intentionally be finer-grained than the single network-level authority string in networks.csv, e.g. MMRDA / MMMOCL or CIDCO / Maha Metro)."),
        ("interchange_connections.csv", "source_document", "string", "Official document or dataset title."),
        ("interchange_connections.csv", "source_url", "url", "Reference URL for provenance."),
        ("interchange_connections.csv", "source_page_or_section", "string", "Specific section, station key, or page reference."),
        ("interchange_connections.csv", "evidence_grade", "enum", "A_official_operational, B_official_dpr_or_tender, or C_schedule_derived."),
        ("interchange_connections.csv", "last_verified_date", "date", "ISO verification date (YYYY-MM-DD)."),
        ("interchange_connections.csv", "notes", "string", "Connection-level provenance or operational notes."),
        ("excluded_proximity_candidates.csv", "candidate_pair", "string", "Borderline station pair or intra-network junction evaluated and excluded."),
        ("excluded_proximity_candidates.csv", "exclusion_reason", "enum", "Reason code: street_proximity_only, unverified_official_interchange, intra_network_branch_junction, non_regular_corridor_service, out_of_scope_intercity_mode."),
        ("excluded_proximity_candidates.csv", "details", "string", "Audit explanation for exclusion."),
        ("excluded_proximity_candidates.csv", "last_verified_date", "date", "ISO verification date (YYYY-MM-DD)."),
    ]
    return [
        {"table_name": t, "field_name": f, "data_type": dt, "description": desc}
        for t, f, dt, desc in entries
    ]


def main() -> None:
    stations = load_suburban_stations()
    hub_specs = build_hub_specs(stations)

    interchange_rows: list[dict[str, Any]] = []
    connection_rows: list[dict[str, Any]] = []
    conn_counter = 1

    for idx, hub in enumerate(hub_specs, start=1):
        interchange_id = f"MTI{idx:03d}"
        rollups = compute_hub_rollups(hub["connections"])

        interchange_rows.append(
            {
                "interchange_id": interchange_id,
                "canonical_name": hub["canonical_name"],
                "display_name": hub["display_name"],
                "interchange_class": rollups["interchange_class"],
                "location_type": hub["location_type"],
                "latitude": hub["latitude"],
                "longitude": hub["longitude"],
                "municipality": hub["municipality"],
                "district": hub["district"],
                "hub_status": rollups["hub_status"],
                "operational_modes_count": rollups["operational_modes_count"],
                "operational_networks_count": rollups["operational_networks_count"],
                "total_connections_count": rollups["total_connections_count"],
                "last_verified_date": AS_OF_DATE,
                "notes": hub.get("notes", ""),
            }
        )

        for conn in hub["connections"]:
            connection_rows.append(
                {
                    "connection_id": f"MTC{conn_counter:04d}",
                    "interchange_id": interchange_id,
                    **conn,
                }
            )
            conn_counter += 1

    networks_path = PROCESSED_DIR / "networks.csv"
    interchanges_path = PROCESSED_DIR / "interchanges.csv"
    connections_path = PROCESSED_DIR / "interchange_connections.csv"
    excluded_path = PROCESSED_DIR / "excluded_proximity_candidates.csv"
    dict_path = PROCESSED_DIR / "data_dictionary.csv"
    manifest_path = PROCESSED_DIR / "source_manifest.json"

    write_csv(networks_path, list(NETWORKS[0].keys()), NETWORKS)
    write_csv(interchanges_path, list(interchange_rows[0].keys()), interchange_rows)
    write_csv(connections_path, list(connection_rows[0].keys()), connection_rows)
    write_csv(excluded_path, list(EXCLUDED_PROXIMITY_CANDIDATES[0].keys()), EXCLUDED_PROXIMITY_CANDIDATES)
    dd_rows = build_data_dictionary()
    write_csv(dict_path, list(dd_rows[0].keys()), dd_rows)

    manifest = {
        "dataset_id": "mumbai_transit_interchanges",
        "dataset_number": "#003",
        "version": DATASET_VERSION,
        "as_of_date": AS_OF_DATE,
        "upstream_dependencies": [
            {
                "dataset": "mumbai_suburban (#001)",
                "file": "mumbai_suburban/data/processed/mumbai_suburban_stations.csv",
                "sha256": sha256_file(STATIONS_CSV),
            }
        ],
        "generated_files": {
            p.name: {"rows": sum(1 for _ in p.open("r", encoding="utf-8")) - 1, "sha256": sha256_file(p)}
            for p in [networks_path, interchanges_path, connections_path, excluded_path, dict_path]
        },
        "authoritative_sources": [
            {"authority": "Indian Railways (Western Railway)", "url": URL_WR_TIMETABLE},
            {"authority": "Indian Railways (Central Railway)", "url": URL_CR_TIMETABLE},
            {"authority": "MRVC", "url": URL_MRVC},
            {"authority": "MMRDA (Metro Lines 1, 2A, 2B, 4, 5, 6, 7, 7A, 9 & Monorail)", "url": URL_MMRDA_L1},
            {"authority": "MMMOCL", "url": URL_MMMOCL},
            {"authority": "MMRCL (Metro Line 3 Aqua Line)", "url": URL_MMRCL_L3},
            {"authority": "CIDCO / Maha Metro (Navi Mumbai Metro Line 1)", "url": URL_CIDCO_NMM},
        ],
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    print(
        f"Built Dataset #003 v{DATASET_VERSION}: "
        f"{len(NETWORKS)} networks, {len(interchange_rows)} interchanges, "
        f"{len(connection_rows)} connections, {len(EXCLUDED_PROXIMITY_CANDIDATES)} excluded candidates."
    )


if __name__ == "__main__":
    main()
