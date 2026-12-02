"""Unified WR/CR departure, headway, and direct-service analytics for `mumbai_atlas`."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
import pandas as pd

if TYPE_CHECKING:
    from .atlas import MumbaiAtlas


def hhmm_to_minutes(hhmm: str) -> int:
    """Convert 'HH:MM' (00:00..23:59) to integer minutes since midnight."""
    parts = str(hhmm).strip().split(":")
    return int(parts[0]) * 60 + int(parts[1])


def minutes_to_hhmm(total_minutes: int) -> str:
    """Convert integer minutes (possibly >= 1440) to 'HH:MM' modulo 24h."""
    m = total_minutes % 1440
    return f"{m // 60:02d}:{m % 60:02d}"


def _match_station_mask(df: pd.DataFrame, station_query: str) -> pd.Series:
    key = station_query.strip().lower()
    return (
        (df["station_code"].str.lower() == key)
        | (df["station_id"].str.lower() == key)
        | (df["station_name"].str.lower() == key)
    )


def _load_combined_stop_times(
    atlas: MumbaiAtlas,
    railway: str | None = None,
) -> pd.DataFrame:
    railways = (atlas.railway(railway).name,) if railway is not None else atlas.railways()
    frames = []
    for r_name in railways:
        st = atlas.railway(r_name).stop_times()
        st.insert(0, "railway", r_name)
        if "corridor" not in st.columns:
            st["corridor"] = st["line"] if "line" in st.columns else r_name.title()
        frames.append(st)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def get_departures(
    atlas: MumbaiAtlas,
    station: str,
    *,
    railway: str | None = None,
    direction: str | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
) -> pd.DataFrame:
    """Return all scheduled departures at a station across Western and/or Central Railway."""
    stops = _load_combined_stop_times(atlas, railway=railway)
    if stops.empty:
        return stops

    mask = _match_station_mask(stops, station) & stops["departure_time"].notna()
    df = stops[mask].copy()
    if direction is not None:
        df = df[df["direction"].str.lower() == direction.strip().lower()]
    if start_time is not None:
        s_min = hhmm_to_minutes(start_time)
        df = df[df["departure_time"].map(hhmm_to_minutes) >= s_min]
    if end_time is not None:
        e_min = hhmm_to_minutes(end_time)
        df = df[df["departure_time"].map(hhmm_to_minutes) <= e_min]

    if df.empty:
        return df.reset_index(drop=True)

    df["_dep_min"] = df["departure_time"].map(hhmm_to_minutes)
    df = df.sort_values(["_dep_min", "railway", "train_id"]).drop(columns=["_dep_min"])
    return df.reset_index(drop=True)


def compute_headways(
    atlas: MumbaiAtlas,
    station: str,
    *,
    railway: str | None = None,
    direction: str | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
) -> pd.DataFrame:
    """Compute scheduled headway statistics (in minutes) grouped by (railway, direction).

    Returns a DataFrame with one row per `(railway, direction)` group containing:
    `railway`, `direction`, `departures_count`, `first_departure`, `last_departure`,
    `mean_headway_min`, `median_headway_min`, `min_headway_min`, `max_headway_min`.
    """
    deps = get_departures(
        atlas,
        station,
        railway=railway,
        direction=direction,
        start_time=start_time,
        end_time=end_time,
    )
    cols = [
        "railway",
        "direction",
        "departures_count",
        "first_departure",
        "last_departure",
        "mean_headway_min",
        "median_headway_min",
        "min_headway_min",
        "max_headway_min",
    ]
    if deps.empty:
        return pd.DataFrame(columns=cols)

    rows: list[dict[str, Any]] = []
    for (r_name, d_name), grp in deps.groupby(["railway", "direction"], sort=True):
        mins = sorted(grp["departure_time"].map(hhmm_to_minutes).tolist())
        diffs = [mins[i + 1] - mins[i] for i in range(len(mins) - 1)]
        if diffs:
            s_diffs = pd.Series(diffs, dtype="float64")
            mean_hw = round(float(s_diffs.mean()), 2)
            med_hw = round(float(s_diffs.median()), 2)
            min_hw = int(s_diffs.min())
            max_hw = int(s_diffs.max())
        else:
            mean_hw = med_hw = min_hw = max_hw = None

        rows.append(
            {
                "railway": r_name,
                "direction": d_name,
                "departures_count": len(mins),
                "first_departure": minutes_to_hhmm(mins[0]),
                "last_departure": minutes_to_hhmm(mins[-1]),
                "mean_headway_min": mean_hw,
                "median_headway_min": med_hw,
                "min_headway_min": min_hw,
                "max_headway_min": max_hw,
            }
        )
    return pd.DataFrame(rows, columns=cols)


def compute_hourly_frequency(
    atlas: MumbaiAtlas,
    station: str,
    *,
    railway: str | None = None,
    direction: str | None = None,
) -> pd.DataFrame:
    """Return scheduled departure counts per hour (0..23) at a station."""
    deps = get_departures(atlas, station, railway=railway, direction=direction)
    if deps.empty:
        return pd.DataFrame(columns=["hour", "railway", "direction", "departures_count"])
    deps["hour"] = deps["departure_time"].map(lambda t: int(str(t).split(":")[0]))
    summary = (
        deps.groupby(["hour", "railway", "direction"], as_index=False)
        .size()
        .rename(columns={"size": "departures_count"})
        .sort_values(["hour", "railway", "direction"])
        .reset_index(drop=True)
    )
    return summary


def find_direct_trains(
    atlas: MumbaiAtlas,
    origin: str,
    destination: str,
    *,
    railway: str | None = None,
    after: str | None = None,
    before: str | None = None,
) -> pd.DataFrame:
    """Find all direct (0-transfer) trains calling at `origin` before `destination`.

    Uses printed `departure_time` at `origin` and printed `arrival_time` (at terminal)
    or printed `departure_time` (at en-route stops) at `destination`, labeled
    `destination_time` so no arrival time is ever fabricated.
    """
    stops = _load_combined_stop_times(atlas, railway=railway)
    cols = [
        "railway",
        "train_id",
        "train_number",
        "corridor",
        "direction",
        "service_type",
        "origin_station_code",
        "origin_station",
        "departure_time",
        "destination_station_code",
        "destination_station",
        "destination_time",
        "stops_between",
        "travel_minutes",
    ]
    if stops.empty:
        return pd.DataFrame(columns=cols)

    orig_df = stops[_match_station_mask(stops, origin) & stops["departure_time"].notna()][
        [
            "railway",
            "train_id",
            "train_number",
            "corridor",
            "direction",
            "service_type",
            "stop_sequence",
            "station_code",
            "station_name",
            "departure_time",
        ]
    ].rename(
        columns={
            "stop_sequence": "orig_seq",
            "station_code": "origin_station_code",
            "station_name": "origin_station",
        }
    )

    dest_time = stops["arrival_time"].fillna(stops["departure_time"])
    dest_df = stops[_match_station_mask(stops, destination) & dest_time.notna()].copy()
    dest_df["destination_time"] = dest_time.loc[dest_df.index]
    dest_df = dest_df[
        [
            "railway",
            "train_id",
            "stop_sequence",
            "station_code",
            "station_name",
            "destination_time",
        ]
    ].rename(
        columns={
            "stop_sequence": "dest_seq",
            "station_code": "destination_station_code",
            "station_name": "destination_station",
        }
    )

    merged = orig_df.merge(dest_df, on=["railway", "train_id"], how="inner")
    merged = merged[merged["dest_seq"] > merged["orig_seq"]].copy()
    if merged.empty:
        return pd.DataFrame(columns=cols)

    if after is not None:
        a_min = hhmm_to_minutes(after)
        merged = merged[merged["departure_time"].map(hhmm_to_minutes) >= a_min]
    if before is not None:
        b_min = hhmm_to_minutes(before)
        merged = merged[merged["departure_time"].map(hhmm_to_minutes) <= b_min]
    if merged.empty:
        return pd.DataFrame(columns=cols)

    def _calc_duration(row: pd.Series) -> int:
        dep_m = hhmm_to_minutes(row["departure_time"])
        dst_m = hhmm_to_minutes(row["destination_time"])
        if dst_m < dep_m:
            dst_m += 1440
        return dst_m - dep_m

    merged["stops_between"] = merged["dest_seq"] - merged["orig_seq"]
    merged["travel_minutes"] = merged.apply(_calc_duration, axis=1)
    merged["_dep_min"] = merged["departure_time"].map(hhmm_to_minutes)
    merged = merged.sort_values(["_dep_min", "travel_minutes", "train_id"])
    return merged[cols].reset_index(drop=True)
