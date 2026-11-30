"""Generate SHA-256 cryptographic source manifest (`source_manifest.json`)
for all official Western Railway SWTT-78 (w.e.f. 2026-05-01) raw PDF documents.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import pdfplumber

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw" / "wr_official_2026"

SOURCE_SPECS = [
    {
        "local_filename": "wr_ptt78_dn_2026-05-01.pdf",
        "document_type": "Down Main Line Suburban Public Time Table (SWTT-78)",
        "source_url": "https://wr.indianrailways.gov.in/wr-view/HQ/Head%20Quarter/1777701123504-DN%20PTT%20W.E.F.%20%2001.05.2026.pdf",
    },
    {
        "local_filename": "wr_ptt78_up_2026-05-01.pdf",
        "document_type": "Up Main Line Suburban Public Time Table (SWTT-78)",
        "source_url": "https://wr.indianrailways.gov.in/wr-view/HQ/Head%20Quarter/1777701192855-UP%20PTT%20W.E.F%2001.05.2026.pdf",
    },
    {
        "local_filename": "wr_ptt78_dn_ac_2026-05-01.pdf",
        "document_type": "Down AC EMU Public Time Table (SWTT-78 Cross-Validation Reference)",
        "source_url": "https://wr.indianrailways.gov.in/wr-view/HQ/Head%20Quarter/1777701279370-DN%20AC%20%20PTT%20%20%2001.05.2026.pdf",
    },
    {
        "local_filename": "wr_ptt78_up_ac_2026-05-01.pdf",
        "document_type": "Up AC EMU Public Time Table (SWTT-78 Cross-Validation Reference)",
        "source_url": "https://wr.indianrailways.gov.in/wr-view/HQ/Head%20Quarter/1777701330288-UP%20AC%20PTT%20%2001.05.2026.pdf",
    },
    {
        "local_filename": "wr_ptt78_dahanu_2026-05-01.pdf",
        "document_type": "Dahanu Road EMU Services Public Time Table (SWTT-78)",
        "source_url": "https://wr.indianrailways.gov.in/wr-view/HQ/Head%20Quarter/1777728749169-PTT%2078%20FOR%20DAHANU%20ROAD%20SERVICES%20W.E.F.%20%2001.05.2026.pdf",
    },
]


def build_manifest() -> dict:
    entries = []
    for spec in SOURCE_SPECS:
        pdf_path = RAW_DIR / spec["local_filename"]
        if not pdf_path.exists():
            raise FileNotFoundError(f"Missing raw PDF: {pdf_path}")
        raw_bytes = pdf_path.read_bytes()
        sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
        with pdfplumber.open(pdf_path) as pdf:
            page_count = len(pdf.pages)

        entries.append(
            {
                "source_url": spec["source_url"],
                "index_page_url": "https://wr.indianrailways.gov.in/offerings/custom/Mumbai%20Suburban/preview/523",
                "local_filename": spec["local_filename"],
                "retrieved_at": "2026-11-30",
                "timetable_effective_from": "2026-05-01",
                "operator": "Western Railway (Indian Railways)",
                "document_type": spec["document_type"],
                "file_size_bytes": len(raw_bytes),
                "page_count": page_count,
                "sha256": sha256_hex,
            }
        )

    manifest = {
        "dataset_id": "Urbionic Dataset #002A",
        "portal_url": "https://wr.indianrailways.gov.in/offerings/custom/Mumbai%20Suburban/preview/523",
        "timetable_edition": "SWTT-78",
        "timetable_effective_from": "2026-05-01",
        "retrieved_at": "2026-11-30",
        "documents": entries,
    }
    out_path = RAW_DIR / "source_manifest.json"
    out_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Wrote {out_path} ({len(entries)} official PDFs hashed).")
    return manifest


if __name__ == "__main__":
    build_manifest()
