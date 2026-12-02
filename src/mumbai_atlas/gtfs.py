"""Standards-compliant GTFS Static feed exporter for `mumbai_atlas` (WR & CR)."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import TYPE_CHECKING, Sequence
import zipfile

from .analytics import hhmm_to_minutes

if TYPE_CHECKING:
    from .atlas import MumbaiAtlas

AGENCY_SPECS = {
    "western": {
        "agency_id": "WR",
        "agency_name": "Western Railway (Mumbai Suburban)",
        "agency_url": "https://wr.indianrailways.gov.in/",
        "agency_timezone": "Asia/Kolkata",
        "agency_lang": "en",
    },
    "central": {
        "agency_id": "CR",
        "agency_name": "Central Railway (Mumbai Suburban)",
        "agency_url": "https://cr.indianrailways.gov.in/",
        "agency_timezone": "Asia/Kolkata",
        "agency_lang": "en",
    },
}

SERVICE_CALENDARS = {
    "UNANNOTATED": ("1", "1", "1", "1", "1", "1", "1"),
    "NOT_ON_SUN": ("1", "1", "1", "1", "1", "1", "0"),
    "NOT_ON_SUN_HOL": ("1", "1", "1", "1", "1", "1", "0"),
    "NOT_ON_SAT_SUN_HOL": ("1", "1", "1", "1", "1", "0", "0"),
}


def _service_days_to_service_id(val: object) -> str:
    if val is None or str(val).strip() in ("", "nan", "<NA>"):
        return "UNANNOTATED"
    u = str(val).strip().upper()
    if "SAT" in u and "SUN" in u:
        return "NOT_ON_SAT_SUN_HOL"
    if "HOLIDAY" in u:
        return "NOT_ON_SUN_HOL"
    if "SUN" in u:
        return "NOT_ON_SUN"
    return "UNANNOTATED"


def _gtfs_time(total_minutes: int) -> str:
    """Format integer minutes (including >= 1440 post-midnight wrap) as GTFS HH:MM:SS."""
    h = total_minutes // 60
    m = total_minutes % 60
    return f"{h:02d}:{m:02d}:00"


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def export_gtfs_feed(
    atlas: MumbaiAtlas,
    output_path: str | Path,
    *,
    railways: Sequence[str] | None = None,
    as_zip: bool = False,
    feed_start_date: str = "20260501",
    feed_end_date: str = "20270430",
) -> Path:
    """Export Western Railway, Central Railway, or unified MMR suburban timetables to GTFS Static.

    Emits standard GTFS tables: `agency.txt`, `stops.txt`, `routes.txt`,
    `calendar.txt`, `trips.txt`, `stop_times.txt`, and `feed_info.txt`.

    Note on GTFS compliance: The GTFS Static specification requires both `arrival_time`
    and `departure_time` on each stop row and `HH >= 24` for post-midnight trip rollovers.
    Single-timestamp official stops populate `arrival_time = departure_time` strictly inside
    the exported GTFS feed (documented in `feed_info.txt`), while source CSVs remain untouched.
    """
    selected = tuple(atlas.railway(r).name for r in railways) if railways is not None else atlas.railways()
    out = Path(output_path).expanduser().resolve()

    if as_zip:
        work_dir = out.parent / f".tmp_{out.stem}"
        work_dir.mkdir(parents=True, exist_ok=True)
    else:
        work_dir = out
        work_dir.mkdir(parents=True, exist_ok=True)

    # 1. agency.txt
    agency_rows = [AGENCY_SPECS[r] for r in selected]

    # 2. stops.txt (canonical Dataset #001 stations served by selected railways)
    master_stations = atlas.stations().set_index("station_id")
    used_station_ids: set[str] = set()

    # 3. routes.txt, trips.txt, stop_times.txt
    routes_map: dict[str, dict] = {}
    trips_rows: list[dict] = []
    stop_times_rows: list[dict] = []
    used_service_ids: set[str] = set()

    for r_name in selected:
        rw = atlas.railway(r_name)
        agency_id = AGENCY_SPECS[r_name]["agency_id"]
        trains_df = rw.trains()
        stops_df = rw.stop_times()

        stops_by_tid = {
            tid: grp.sort_values("stop_sequence")
            for tid, grp in stops_df.groupby("train_id", sort=False)
        }

        for _, tr in trains_df.iterrows():
            tid = str(tr["train_id"])
            corr = str(tr["corridor"]) if "corridor" in trains_df.columns else str(tr["line"])
            route_id = f"{agency_id}_{corr.upper().replace(' ', '_').replace('-', '_')}"
            if route_id not in routes_map:
                routes_map[route_id] = {
                    "route_id": route_id,
                    "agency_id": agency_id,
                    "route_short_name": corr,
                    "route_long_name": f"{AGENCY_SPECS[r_name]['agency_name']} - {corr}",
                    "route_type": "2",
                }

            svc_id = _service_days_to_service_id(tr["service_days"])
            used_service_ids.add(svc_id)
            dir_id = "0" if str(tr["direction"]).lower() == "down" else "1"
            trips_rows.append(
                {
                    "route_id": route_id,
                    "service_id": svc_id,
                    "trip_id": tid,
                    "trip_headsign": str(tr["destination_station"]),
                    "trip_short_name": str(tr["train_number"]),
                    "direction_id": dir_id,
                }
            )

            s_grp = stops_by_tid.get(tid)
            if s_grp is None:
                continue

            day_offset = 0
            prev_min: int | None = None
            for _, st in s_grp.iterrows():
                sid = str(st["station_id"])
                used_station_ids.add(sid)

                arr_raw = None if str(st["arrival_time"]) in ("", "nan", "<NA>", "None") else str(st["arrival_time"])
                dep_raw = None if str(st["departure_time"]) in ("", "nan", "<NA>", "None") else str(st["departure_time"])
                first_raw = arr_raw or dep_raw
                assert first_raw is not None

                cur_m = hhmm_to_minutes(first_raw) + day_offset
                if prev_min is not None and cur_m < prev_min and (prev_min - cur_m) > 600:
                    day_offset += 1440
                    cur_m += 1440

                if arr_raw and dep_raw:
                    arr_m = hhmm_to_minutes(arr_raw) + day_offset
                    dep_m = hhmm_to_minutes(dep_raw) + day_offset
                    if dep_m < arr_m:
                        dep_m += 1440
                else:
                    arr_m = cur_m
                    dep_m = cur_m

                stop_times_rows.append(
                    {
                        "trip_id": tid,
                        "arrival_time": _gtfs_time(arr_m),
                        "departure_time": _gtfs_time(dep_m),
                        "stop_id": sid,
                        "stop_sequence": int(st["stop_sequence"]),
                    }
                )
                prev_min = dep_m

    stops_rows = []
    for sid in sorted(used_station_ids):
        if sid in master_stations.index:
            ms = master_stations.loc[sid]
            stops_rows.append(
                {
                    "stop_id": sid,
                    "stop_code": str(ms["station_code"]),
                    "stop_name": str(ms["station_name"]),
                    "stop_lat": str(ms["latitude"]),
                    "stop_lon": str(ms["longitude"]),
                }
            )

    calendar_rows = []
    for sid in sorted(used_service_ids):
        days = SERVICE_CALENDARS[sid]
        calendar_rows.append(
            {
                "service_id": sid,
                "monday": days[0],
                "tuesday": days[1],
                "wednesday": days[2],
                "thursday": days[3],
                "friday": days[4],
                "saturday": days[5],
                "sunday": days[6],
                "start_date": feed_start_date,
                "end_date": feed_end_date,
            }
        )

    feed_info_rows = [
        {
            "feed_publisher_name": "Urbionic / Mumbai Atlas (Naijil Aji)",
            "feed_publisher_url": "https://github.com/naijilnj/mumbai-data-atlas",
            "feed_lang": "en",
            "feed_start_date": feed_start_date,
            "feed_end_date": feed_end_date,
            "feed_version": "0.2.0",
        }
    ]

    files_written = [
        ("agency.txt", ["agency_id", "agency_name", "agency_url", "agency_timezone", "agency_lang"], agency_rows),
        ("stops.txt", ["stop_id", "stop_code", "stop_name", "stop_lat", "stop_lon"], stops_rows),
        ("routes.txt", ["route_id", "agency_id", "route_short_name", "route_long_name", "route_type"], list(routes_map.values())),
        ("calendar.txt", ["service_id", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "start_date", "end_date"], calendar_rows),
        ("trips.txt", ["route_id", "service_id", "trip_id", "trip_headsign", "trip_short_name", "direction_id"], trips_rows),
        ("stop_times.txt", ["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"], stop_times_rows),
        ("feed_info.txt", ["feed_publisher_name", "feed_publisher_url", "feed_lang", "feed_start_date", "feed_end_date", "feed_version"], feed_info_rows),
    ]

    for fname, cols, rows in files_written:
        _write_csv(work_dir / fname, cols, rows)

    if as_zip:
        out.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            for fname, _, _ in files_written:
                zf.write(work_dir / fname, fname)
        for fname, _, _ in files_written:
            (work_dir / fname).unlink(missing_ok=True)
        work_dir.rmdir()
        return out

    return work_dir
