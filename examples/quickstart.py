"""Quick-start demonstration of the Mumbai Atlas Python library (v0.2.0)."""

from __future__ import annotations

from mumbai_atlas import MumbaiAtlas


def main() -> None:
    # Auto-detects local repo / MUMBAI_ATLAS_DATA_DIR, or extracts the versioned
    # packaged data bundle into the local cache when installed standalone via pip.
    atlas = MumbaiAtlas()
    print(f"Active data source: {atlas.data_source} ({atlas.data_root})")

    print("\n=== Registered Datasets ===")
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
    vdlr = sched_98901[sched_98901["station_code"] == "VDLR"]
    print("\nCentral Railway Through-Train 98901 reversal at Vadala Road:")
    print(
        vdlr[["stop_sequence", "station_code", "station_name", "arrival_time", "departure_time", "halt_minutes"]].to_string(
            index=False
        )
    )


if __name__ == "__main__":
    main()
