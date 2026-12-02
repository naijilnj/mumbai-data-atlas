"""Build deterministic, versioned data bundle for `mumbai_atlas` standalone distribution.

Packages untouched copies of the validated Dataset #001, #002A, #002B, and #003 CSVs
and metadata JSONs into `src/mumbai_atlas/_data/mumbai_atlas_bundle_v0.3.0.zip`
alongside a SHA-256 verified `bundle_manifest.json`.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import zipfile

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "src" / "mumbai_atlas" / "_data"

BUNDLE_VERSION = "0.3.0"
MIN_LIBRARY_VERSION = "0.3.0"
MAX_LIBRARY_VERSION_EXCLUSIVE = "0.4.0"
ARCHIVE_FILENAME = f"mumbai_atlas_bundle_v{BUNDLE_VERSION}.zip"
FIXED_ZIP_DATETIME = (2026, 12, 2, 0, 0, 0)

BUNDLE_FILES: list[tuple[str, str]] = [
    ("stations", "mumbai_suburban/data/processed/mumbai_suburban_stations.csv"),
    ("stations", "mumbai_suburban/data/processed/mumbai_suburban_station_lines.csv"),
    ("wr_timetable", "mumbai_suburban_timetable_wr/data/processed/trains.csv"),
    ("wr_timetable", "mumbai_suburban_timetable_wr/data/processed/stop_times.csv"),
    ("wr_timetable", "mumbai_suburban_timetable_wr/data/processed/stations.csv"),
    ("wr_timetable", "mumbai_suburban_timetable_wr/data/processed/service_notes.csv"),
    ("wr_timetable", "mumbai_suburban_timetable_wr/data/processed/data_dictionary.csv"),
    ("wr_timetable", "mumbai_suburban_timetable_wr/data/processed/dataset_metadata.json"),
    ("wr_timetable", "mumbai_suburban_timetable_wr/data/validation/validation_report.json"),
    ("cr_timetable", "mumbai_suburban_timetable_cr/data/processed/trains.csv"),
    ("cr_timetable", "mumbai_suburban_timetable_cr/data/processed/stop_times.csv"),
    ("cr_timetable", "mumbai_suburban_timetable_cr/data/processed/stations.csv"),
    ("cr_timetable", "mumbai_suburban_timetable_cr/data/processed/service_notes.csv"),
    ("cr_timetable", "mumbai_suburban_timetable_cr/data/processed/data_dictionary.csv"),
    ("cr_timetable", "mumbai_suburban_timetable_cr/data/processed/dataset_metadata.json"),
    ("cr_timetable", "mumbai_suburban_timetable_cr/data/validation/validation_report.json"),
    ("interchanges", "mumbai_transit_interchanges/data/processed/networks.csv"),
    ("interchanges", "mumbai_transit_interchanges/data/processed/interchanges.csv"),
    ("interchanges", "mumbai_transit_interchanges/data/processed/interchange_connections.csv"),
    ("interchanges", "mumbai_transit_interchanges/data/processed/excluded_proximity_candidates.csv"),
    ("interchanges", "mumbai_transit_interchanges/data/processed/data_dictionary.csv"),
    ("interchanges", "mumbai_transit_interchanges/data/processed/source_manifest.json"),
    ("interchanges", "mumbai_transit_interchanges/data/processed/validation_report.json"),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_bundle() -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    archive_path = OUT_DIR / ARCHIVE_FILENAME

    file_entries: list[dict] = []
    uncompressed_total = 0

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for ds_key, rel_path in BUNDLE_FILES:
            src_path = REPO_ROOT / rel_path
            if not src_path.is_file():
                raise FileNotFoundError(f"Required validated dataset file missing: {src_path}")
            raw_bytes = src_path.read_bytes()
            uncompressed_total += len(raw_bytes)

            zinfo = zipfile.ZipInfo(filename=rel_path, date_time=FIXED_ZIP_DATETIME)
            zinfo.compress_type = zipfile.ZIP_DEFLATED
            zinfo.external_attr = 0o644 << 16
            zf.writestr(zinfo, raw_bytes, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)

            file_entries.append(
                {
                    "dataset_key": ds_key,
                    "path": rel_path,
                    "bytes": len(raw_bytes),
                    "sha256": sha256_bytes(raw_bytes),
                }
            )

    archive_bytes = archive_path.read_bytes()
    manifest = {
        "schema_version": 1,
        "bundle_version": BUNDLE_VERSION,
        "min_library_version": MIN_LIBRARY_VERSION,
        "max_library_version_exclusive": MAX_LIBRARY_VERSION_EXCLUSIVE,
        "archive_filename": ARCHIVE_FILENAME,
        "archive_bytes": len(archive_bytes),
        "archive_sha256": sha256_bytes(archive_bytes),
        "uncompressed_bytes": uncompressed_total,
        "file_count": len(file_entries),
        "datasets": {
            "stations": {"dataset_id": "Urbionic Dataset #001", "version": "1.0.0"},
            "wr_timetable": {"dataset_id": "Urbionic Dataset #002A", "version": "1.0.1"},
            "cr_timetable": {"dataset_id": "Urbionic Dataset #002B", "version": "1.0.0"},
            "interchanges": {"dataset_id": "Urbionic Dataset #003", "version": "1.0.0"},
        },
        "files": file_entries,
    }
    manifest_path = OUT_DIR / "bundle_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    print(
        f"Built {archive_path.name}: {len(file_entries)} files | "
        f"uncompressed={uncompressed_total:,} B | compressed={len(archive_bytes):,} B "
        f"({len(archive_bytes)/1024:.1f} KB) | sha256={manifest['archive_sha256'][:16]}..."
    )
    return manifest


if __name__ == "__main__":
    build_bundle()
