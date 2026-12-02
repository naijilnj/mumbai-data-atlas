"""Versioned data-bundle verification and local cache materialization for `mumbai_atlas`.

Enables `pip install mumbai-atlas` to work completely offline and out of the box
using a SHA-256 verified, explicitly versioned data bundle extracted once into
the user's local cache directory.
"""

from __future__ import annotations

import hashlib
from importlib import resources
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from typing import Any
import zipfile

from .exceptions import DatasetNotFoundError, IncompatibleBundleError

MANIFEST_FILENAME = "bundle_manifest.json"
VERIFIED_MARKER = ".verified.json"
DATA_PACKAGE = "mumbai_atlas._data"


def parse_semver(version: str) -> tuple[int, int, int]:
    """Parse a semantic version string (e.g. '0.2.0' or '0.2.0.post1') into (major, minor, patch)."""
    m = re.match(r"^\s*(\d+)\.(\d+)\.(\d+)", str(version))
    if not m:
        raise IncompatibleBundleError(f"Invalid semantic version string: {version!r}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_cache_dir(cache_dir: str | Path | None = None) -> Path:
    """Resolve the local cache root for extracted Mumbai Atlas data bundles.

    Priority:
    1. Explicit `cache_dir` argument.
    2. `MUMBAI_ATLAS_CACHE_DIR` environment variable.
    3. OS-standard user cache directory (`%LOCALAPPDATA%/mumbai_atlas/cache` on Windows,
       `$XDG_CACHE_HOME/mumbai_atlas` or `~/.cache/mumbai_atlas` on POSIX).
    """
    if cache_dir is not None:
        return Path(cache_dir).expanduser().resolve()

    env_cache = os.environ.get("MUMBAI_ATLAS_CACHE_DIR")
    if env_cache:
        return Path(env_cache).expanduser().resolve()

    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            return (Path(local_app_data) / "mumbai_atlas" / "cache").resolve()

    xdg_cache = os.environ.get("XDG_CACHE_HOME")
    if xdg_cache:
        return (Path(xdg_cache) / "mumbai_atlas").resolve()

    return (Path.home() / ".cache" / "mumbai_atlas").resolve()


def validate_bundle_compatibility(manifest: dict[str, Any], library_version: str) -> None:
    """Ensure the dataset bundle manifest is well-formed and compatible with `library_version`."""
    required_keys = (
        "schema_version",
        "bundle_version",
        "min_library_version",
        "max_library_version_exclusive",
        "archive_filename",
        "archive_sha256",
        "files",
    )
    missing = [k for k in required_keys if k not in manifest]
    if missing:
        raise IncompatibleBundleError(
            f"Dataset bundle manifest is missing required fields: {missing}"
        )

    if manifest["schema_version"] != 1:
        raise IncompatibleBundleError(
            f"Unsupported bundle manifest schema_version={manifest['schema_version']!r} "
            f"(expected 1)."
        )

    lib_v = parse_semver(library_version)
    min_v = parse_semver(manifest["min_library_version"])
    max_v = parse_semver(manifest["max_library_version_exclusive"])
    if not (min_v <= lib_v < max_v):
        raise IncompatibleBundleError(
            f"Dataset bundle v{manifest['bundle_version']} requires mumbai-atlas "
            f">={manifest['min_library_version']}, <{manifest['max_library_version_exclusive']}, "
            f"but installed library version is {library_version}."
        )


def load_packaged_manifest() -> dict[str, Any]:
    """Load `bundle_manifest.json` from the installed `mumbai_atlas._data` package."""
    try:
        data_root = resources.files(DATA_PACKAGE)
        manifest_res = data_root.joinpath(MANIFEST_FILENAME)
        if not manifest_res.is_file():
            raise DatasetNotFoundError(
                f"Packaged bundle manifest '{MANIFEST_FILENAME}' not found in '{DATA_PACKAGE}'."
            )
        return json.loads(manifest_res.read_text(encoding="utf-8"))
    except ModuleNotFoundError as exc:
        raise DatasetNotFoundError(
            f"Packaged data module '{DATA_PACKAGE}' is unavailable."
        ) from exc


def _is_cache_valid(bundle_dir: Path, manifest: dict[str, Any]) -> bool:
    marker_path = bundle_dir / VERIFIED_MARKER
    if not marker_path.is_file():
        return False
    try:
        marker = json.loads(marker_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if (
        marker.get("bundle_version") != manifest["bundle_version"]
        or marker.get("archive_sha256") != manifest["archive_sha256"]
    ):
        return False
    return all((bundle_dir / entry["path"]).is_file() for entry in manifest["files"])


def materialize_bundle(
    *,
    library_version: str,
    cache_dir: str | Path | None = None,
    manifest: dict[str, Any] | None = None,
    archive_bytes: bytes | None = None,
) -> tuple[Path, dict[str, Any]]:
    """Verify and extract the versioned dataset bundle into the local cache directory.

    Returns `(extracted_bundle_root, manifest)`. Subsequent calls hit the verified
    local cache immediately without re-extracting.
    """
    active_manifest = manifest if manifest is not None else load_packaged_manifest()
    validate_bundle_compatibility(active_manifest, library_version)

    cache_root = resolve_cache_dir(cache_dir)
    bundles_root = cache_root / "bundles"
    target_dir = bundles_root / f"v{active_manifest['bundle_version']}"

    if _is_cache_valid(target_dir, active_manifest):
        return target_dir, active_manifest

    if archive_bytes is None:
        data_pkg = resources.files(DATA_PACKAGE)
        archive_res = data_pkg.joinpath(active_manifest["archive_filename"])
        if not archive_res.is_file():
            raise DatasetNotFoundError(
                f"Packaged dataset archive '{active_manifest['archive_filename']}' "
                f"not found in '{DATA_PACKAGE}'."
            )
        archive_bytes = archive_res.read_bytes()

    actual_archive_sha = sha256_bytes(archive_bytes)
    if actual_archive_sha != active_manifest["archive_sha256"]:
        raise IncompatibleBundleError(
            f"Dataset bundle archive SHA-256 mismatch for '{active_manifest['archive_filename']}': "
            f"expected {active_manifest['archive_sha256']}, got {actual_archive_sha}."
        )

    bundles_root.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix=f".tmp_v{active_manifest['bundle_version']}_", dir=bundles_root))
    try:
        tmp_zip = tmp_dir / active_manifest["archive_filename"]
        tmp_zip.write_bytes(archive_bytes)

        extract_dir = tmp_dir / "extracted"
        extract_dir.mkdir()
        with zipfile.ZipFile(tmp_zip, "r") as zf:
            for entry in active_manifest["files"]:
                rel_path = entry["path"]
                dest_path = (extract_dir / rel_path).resolve()
                if not str(dest_path).startswith(str(extract_dir.resolve())):
                    raise IncompatibleBundleError(f"Unsafe path in dataset bundle: {rel_path!r}")
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                content = zf.read(rel_path)
                actual_file_sha = sha256_bytes(content)
                if actual_file_sha != entry["sha256"]:
                    raise IncompatibleBundleError(
                        f"SHA-256 mismatch for bundled file '{rel_path}': "
                        f"expected {entry['sha256']}, got {actual_file_sha}."
                    )
                dest_path.write_bytes(content)

        marker = {
            "bundle_version": active_manifest["bundle_version"],
            "archive_sha256": active_manifest["archive_sha256"],
            "file_count": len(active_manifest["files"]),
        }
        (extract_dir / VERIFIED_MARKER).write_text(json.dumps(marker, indent=2), encoding="utf-8")

        if target_dir.exists():
            shutil.rmtree(target_dir)
        extract_dir.rename(target_dir)
    finally:
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)

    return target_dir, active_manifest
