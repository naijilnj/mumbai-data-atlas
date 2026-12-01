"""Quick-start demonstration of the Mumbai Atlas Python library (v0.1.0)."""

from __future__ import annotations

from mumbai_atlas import MumbaiAtlas


def main() -> None:
    atlas = MumbaiAtlas()

    print("=== Registered Datasets ===")
    print(atlas.datasets()[["key", "dataset_id", "available"]].to_string(index=False))

    stations = atlas.stations()
    print(f"\nMaster stations (Dataset #001): {len(stations)} stations across {stations['line'].nunique()} corridors")

    wr_trains = atlas.trains(railway="western")
    cr_trains = atlas.trains(railway="central")
    all_trains = atlas.trains()
    print(f"Western Railway (#002A): {len(wr_trains):,} trains")
    print(f"Central Railway (#002B): {len(cr_trains):,} trains")
    print(f"Combined MMR Suburban  : {len(all_trains):,} trains")

    western = atlas.railway("western")
    print(f"\nWestern Railway stations: {len(western.stations())}")
    sched_93001 = western.schedule("93001")
    print("\nSchedule for Western Railway Train 93001 (Virar -> Dahanu Road):")
    print(
        sched_93001[["stop_sequence", "station_code", "station_name", "arrival_time", "departure_time", "source_page"]].to_string(
            index=False
        )
    )

    central = atlas.railway("central")
    sched_98901 = central.schedule("98901")
    print("\nSchedule for Central Railway Through-Train 98901 (Panvel -> Vadala Road -> Goregaon, first 5 & VDLR):")
    vdlr = sched_98901[sched_98901["station_code"] == "VDLR"]
    print(
        vdlr[["stop_sequence", "station_code", "station_name", "arrival_time", "departure_time", "halt_minutes"]].to_string(
            index=False
        )
    )


if __name__ == "__main__":
    main()
