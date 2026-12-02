"""Unified WR/CR suburban rail routing (0-transfer direct and 1-transfer multimodal)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
import pandas as pd

from .analytics import find_direct_trains, hhmm_to_minutes, minutes_to_hhmm

if TYPE_CHECKING:
    from .atlas import MumbaiAtlas

# Explicit pedestrian inter-railway transfer bridges connecting distinct physical station IDs
PEDESTRIAN_INTERCHANGE_BRIDGES: list[tuple[str, str, int, str]] = [
    ("DDR", "DR", 8, "Dadar Western <-> Dadar Central foot-overbridge"),
    ("DR", "DDR", 8, "Dadar Central <-> Dadar Western foot-overbridge"),
]

# Major shared/multi-corridor interchange hubs for fast 1-transfer routing
SHARED_HUB_CODES: tuple[str, ...] = (
    "DDR",
    "DR",
    "BA",
    "MM",
    "ADH",
    "GMN",
    "BVI",
    "CSMT",
    "VDLR",
    "CLA",
    "TNA",
    "VSH",
    "NEU",
    "BEPR",
    "KYN",
    "PNVL",
    "DIVA",
)


def _resolve_station_codes(atlas: MumbaiAtlas, query: str) -> set[str]:
    """Resolve a station name, CRIS code, or station_id to matching CRIS station_code(s)."""
    st = atlas.stations()
    key = query.strip().lower()
    mask = (
        (st["station_code"].str.lower() == key)
        | (st["station_id"].str.lower() == key)
        | (st["station_name"].str.lower() == key)
    )
    matched = set(st.loc[mask, "station_code"].dropna().astype(str).tolist())
    if matched:
        return matched
    # Fallback: partial match for 'dadar' returning both DDR and DR
    if key == "dadar":
        return {"DDR", "DR"}
    return {query.strip().upper()}


def plan_route(
    atlas: MumbaiAtlas,
    origin: str,
    destination: str,
    *,
    departure_time: str = "08:00",
    max_transfers: int = 1,
    min_transfer_minutes: int = 5,
    max_transfer_minutes: int = 45,
    max_results: int = 5,
) -> list[dict[str, Any]]:
    """Find earliest-arrival suburban rail itineraries across Western and Central Railway.

    Supports:
    - 0-transfer direct trains on Western Railway or Central Railway.
    - 1-transfer itineraries across shared physical stations (e.g. Bandra, Andheri,
      Goregaon, Vadala Road, Kurla, Thane, Nerul, Kalyan) AND the explicit Dadar
      pedestrian bridge (`DDR` <-> `DR`, 8-minute walk).

    Returns a list of structured itinerary dicts sorted by earliest arrival time,
    total travel duration, and fewest transfers.
    """
    if max_transfers not in (0, 1):
        raise ValueError("max_transfers must be 0 or 1 in v0.2.0.")

    dep_min = hhmm_to_minutes(departure_time)
    orig_codes = _resolve_station_codes(atlas, origin)
    dest_codes = _resolve_station_codes(atlas, destination)

    itineraries: list[dict[str, Any]] = []

    # 1. Direct (0-transfer) candidates
    for o_code in sorted(orig_codes):
        for d_code in sorted(dest_codes):
            if o_code == d_code:
                continue
            direct = find_direct_trains(atlas, o_code, d_code, after=departure_time)
            for _, row in direct.head(max_results).iterrows():
                dep_m = hhmm_to_minutes(row["departure_time"])
                arr_m = dep_m + int(row["travel_minutes"])
                itineraries.append(
                    {
                        "transfers": 0,
                        "departure_time": row["departure_time"],
                        "arrival_time": row["destination_time"],
                        "total_minutes": int(row["travel_minutes"]),
                        "_sort_arr": arr_m,
                        "legs": [
                            {
                                "railway": row["railway"],
                                "train_id": row["train_id"],
                                "train_number": row["train_number"],
                                "corridor": row["corridor"],
                                "service_type": row["service_type"],
                                "from_station_code": row["origin_station_code"],
                                "to_station_code": row["destination_station_code"],
                                "departure_time": row["departure_time"],
                                "arrival_time": row["destination_time"],
                                "stops_between": int(row["stops_between"]),
                                "leg_minutes": int(row["travel_minutes"]),
                            }
                        ],
                    }
                )

    # 2. 1-transfer candidates (same-station hubs + Dadar pedestrian bridge)
    if max_transfers >= 1:
        transfer_pairs: list[tuple[str, str, int, str]] = [
            (h, h, min_transfer_minutes, f"Platform transfer at {h}")
            for h in SHARED_HUB_CODES
        ] + list(PEDESTRIAN_INTERCHANGE_BRIDGES)

        seen_pairs: set[tuple[str, str]] = set()
        for o_code in sorted(orig_codes):
            for d_code in sorted(dest_codes):
                if o_code == d_code:
                    continue
                for hub_in, hub_out, min_walk, transfer_note in transfer_pairs:
                    if hub_in == o_code or hub_out == d_code:
                        continue
                    leg1_df = find_direct_trains(atlas, o_code, hub_in, after=departure_time)
                    if leg1_df.empty:
                        continue
                    # Limit to earliest 3 leg-1 trains within 60 min of requested departure
                    leg1_df = leg1_df[
                        leg1_df["departure_time"].map(hhmm_to_minutes) <= dep_min + 60
                    ].head(3)
                    if leg1_df.empty:
                        continue

                    min_leg1_arr = min(
                        hhmm_to_minutes(r["departure_time"]) + int(r["travel_minutes"])
                        for _, r in leg1_df.iterrows()
                    )
                    leg2_earliest_hhmm = minutes_to_hhmm(min_leg1_arr + max(min_transfer_minutes, min_walk))
                    leg2_all = find_direct_trains(atlas, hub_out, d_code, after=leg2_earliest_hhmm)
                    if leg2_all.empty:
                        continue

                    for _, r1 in leg1_df.iterrows():
                        l1_dep = hhmm_to_minutes(r1["departure_time"])
                        l1_arr = l1_dep + int(r1["travel_minutes"])
                        req_min = max(min_transfer_minutes, min_walk)

                        for _, r2 in leg2_all.iterrows():
                            l2_dep = hhmm_to_minutes(r2["departure_time"])
                            if l2_dep < l1_arr and l1_arr - l2_dep > 600:
                                l2_dep += 1440
                            wait = l2_dep - l1_arr
                            if wait < req_min:
                                continue
                            if wait > max_transfer_minutes:
                                break
                            pair_key = (r1["train_id"], r2["train_id"])
                            if pair_key in seen_pairs:
                                continue
                            seen_pairs.add(pair_key)

                            l2_arr = l2_dep + int(r2["travel_minutes"])
                            total_min = l2_arr - l1_dep
                            itineraries.append(
                                {
                                    "transfers": 1,
                                    "departure_time": r1["departure_time"],
                                    "arrival_time": r2["destination_time"],
                                    "total_minutes": int(total_min),
                                    "transfer_from": hub_in,
                                    "transfer_to": hub_out,
                                    "transfer_wait_minutes": int(wait),
                                    "transfer_note": transfer_note,
                                    "_sort_arr": l2_arr,
                                    "legs": [
                                        {
                                            "railway": r1["railway"],
                                            "train_id": r1["train_id"],
                                            "train_number": r1["train_number"],
                                            "corridor": r1["corridor"],
                                            "service_type": r1["service_type"],
                                            "from_station_code": r1["origin_station_code"],
                                            "to_station_code": r1["destination_station_code"],
                                            "departure_time": r1["departure_time"],
                                            "arrival_time": r1["destination_time"],
                                            "stops_between": int(r1["stops_between"]),
                                            "leg_minutes": int(r1["travel_minutes"]),
                                        },
                                        {
                                            "railway": r2["railway"],
                                            "train_id": r2["train_id"],
                                            "train_number": r2["train_number"],
                                            "corridor": r2["corridor"],
                                            "service_type": r2["service_type"],
                                            "from_station_code": r2["origin_station_code"],
                                            "to_station_code": r2["destination_station_code"],
                                            "departure_time": r2["departure_time"],
                                            "arrival_time": r2["destination_time"],
                                            "stops_between": int(r2["stops_between"]),
                                            "leg_minutes": int(r2["travel_minutes"]),
                                        },
                                    ],
                                }
                            )
                            break  # earliest valid leg2 for this leg1

    itineraries.sort(key=lambda it: (it["_sort_arr"], it["total_minutes"], it["transfers"]))
    cleaned = []
    for it in itineraries[:max_results]:
        item = dict(it)
        item.pop("_sort_arr", None)
        cleaned.append(item)
    return cleaned
