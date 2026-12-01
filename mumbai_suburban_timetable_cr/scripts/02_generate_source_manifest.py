"""Generate SHA-256 cryptographic source manifest for official Central Railway Mumbai Suburban PDFs."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import pdfplumber

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw" / "cr_official_2026"
PORTAL_URL = "https://cr.indianrailways.gov.in/offerings/schemes-and-services/preview/1122"
ARCHIVE_PORTAL_URL = "https://oldcr.indianrailways.gov.in/view_section.jsp?lang=0&id=0,5,2360"
RETRIEVED_ON = "2026-12-01"

DOC_SPECS = [
    {
        "filename": "cr_ptt_dn_main_2024-10-05.pdf",
        "corridor": "Central Main Line",
        "direction_scope": "Down",
        "role": "Primary Timetable",
        "timetable_effective_from": "2024-10-05",
        "title": "Central Railway Suburban Public Time Table - Down Main Line (ML'24)",
        "source_url": "https://oldcr.indianrailways.gov.in/cris//uploads/files/1728294831372-SUB%20PTT%20DN%20ML'24.pdf",
    },
    {
        "filename": "cr_ptt_up_main_2024-10-05.pdf",
        "corridor": "Central Main Line",
        "direction_scope": "Up",
        "role": "Primary Timetable",
        "timetable_effective_from": "2024-10-05",
        "title": "Central Railway Suburban Public Time Table - Up Main Line (ML'24)",
        "source_url": "https://oldcr.indianrailways.gov.in/cris//uploads/files/1728294891897-SUB%20PTT%20UP%20ML'24.pdf",
    },
    {
        "filename": "cr_ptt_dn_harbour_2026-05-01.pdf",
        "corridor": "Harbour Line",
        "direction_scope": "Down",
        "role": "Primary Timetable",
        "timetable_effective_from": "2026-05-01",
        "title": "Central Railway Revised Harbour Line PTT - Down (w.e.f. 01.05.2026)",
        "source_url": "https://oldcr.indianrailways.gov.in/cris//uploads/files/1777550323377-DN%20HB%20REVISED%20PTT%20WEF%2001.05.2026.pdf",
    },
    {
        "filename": "cr_ptt_up_harbour_2026-05-01.pdf",
        "corridor": "Harbour Line",
        "direction_scope": "Up",
        "role": "Primary Timetable",
        "timetable_effective_from": "2026-05-01",
        "title": "Central Railway Revised Harbour Line PTT - Up (w.e.f. 01.05.2026)",
        "source_url": "https://oldcr.indianrailways.gov.in/cris//uploads/files/1777550366723-UP%20HB%20REVISED%20PTT%20WEF%2001.05.2026.pdf",
    },
    {
        "filename": "cr_ptt_trans_harbour_2024-01-13.pdf",
        "corridor": "Trans-Harbour Line",
        "direction_scope": "Down & Up",
        "role": "Primary Timetable",
        "timetable_effective_from": "2024-01-13",
        "title": "Central Railway Trans-Harbour Line PTT (w.e.f. 13.01.2024)",
        "source_url": "https://oldcr.indianrailways.gov.in/cris//uploads/files/1781174782507-THB%20PTT%20wef%20%20%2013.01.2024.pdf",
    },
    {
        "filename": "cr_ptt_port_line_2025-12-15.pdf",
        "corridor": "Port Line (Nerul/Belapur–Uran)",
        "direction_scope": "Down & Up",
        "role": "Primary Timetable",
        "timetable_effective_from": "2025-12-15",
        "title": "Central Railway Port Line PTT (w.e.f. 15.12.2025)",
        "source_url": "https://oldcr.indianrailways.gov.in/cris//uploads/files/1781160975368-PORT%20LINE%20PTT%20WEF%2015.12.2025.pdf",
    },
    {
        "filename": "cr_ptt_ac_main_2025-04-16.pdf",
        "corridor": "Central Main Line",
        "direction_scope": "Down & Up",
        "role": "AC Cross-Validation / Supplement",
        "timetable_effective_from": "2025-04-16",
        "title": "Central Railway Suburban AC Services - Main Line (w.e.f. 16.04.2025)",
        "source_url": "https://oldcr.indianrailways.gov.in/cris//uploads/files/1770378640224-Suburban%20AC%20Services%20wef%2016.04.2025.pdf",
    },
    {
        "filename": "cr_ptt_ac_harbour_2026-05-01.pdf",
        "corridor": "Harbour Line",
        "direction_scope": "Down & Up",
        "role": "AC Cross-Validation / Supplement",
        "timetable_effective_from": "2026-05-01",
        "title": "Central Railway AC Services on Harbour Line (w.e.f. 01.05.2026)",
        "source_url": "https://oldcr.indianrailways.gov.in/cris//uploads/files/1777550442158-HB%20AC%20PTT%20WEF%2001.05.2026%20(1).pdf",
    },
    {
        "filename": "cr_ptt_main_15car_2026-08-15.pdf",
        "corridor": "Central Main Line",
        "direction_scope": "Down & Up",
        "role": "15-Car Supplement / Cross-Validation",
        "timetable_effective_from": "2026-08-15",
        "title": "Central Railway Main Line 15-Car Suburban PTT (w.e.f. 15.08.2026)",
        "source_url": "https://oldcr.indianrailways.gov.in/cris//uploads/files/1786691264142-PTT%20OF%2015%20CAR%20TT%20ON%20MAINLINE%20WEF%2015%20AUG%2026.pdf",
    },
    {
        "filename": "cr_abbreviations.pdf",
        "corridor": "All CR Corridors",
        "direction_scope": "Reference",
        "role": "Official Legend / Abbreviations",
        "timetable_effective_from": None,
        "title": "Central Railway Suburban Timetable Abbreviations",
        "source_url": "https://oldcr.indianrailways.gov.in/cris//uploads/files/1640859089146-ABBREVIATIONS.pdf",
    },
    {
        "filename": "cr_sunday_holidays.pdf",
        "corridor": "All CR Corridors",
        "direction_scope": "Reference",
        "role": "Official Sunday-Schedule Holiday Calendar",
        "timetable_effective_from": None,
        "title": "List of Holidays on Which Trains Will Run as per Sunday Schedule",
        "source_url": "https://oldcr.indianrailways.gov.in/cris//uploads/files/1763721416458-list%20of%20holidays%20for%20website.pdf",
    },
    {
        "filename": "cr_services_summary_2025-01-13.png",
        "corridor": "All CR Corridors",
        "direction_scope": "Reference",
        "role": "Official Service Count Graphic",
        "timetable_effective_from": "2025-01-13",
        "title": "Suburban Services Handled by Central Railway",
        "source_url": "https://oldcr.indianrailways.gov.in/cris//uploads/files/1736760185562-Trains%20handled%20by%20CR%2013.01.2025.png",
    },
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    docs_out = []
    for spec in DOC_SPECS:
        fpath = RAW_DIR / spec["filename"]
        if not fpath.exists():
            raise FileNotFoundError(f"Missing downloaded file: {fpath}")
        page_count = None
        if fpath.suffix.lower() == ".pdf":
            with pdfplumber.open(fpath) as pdf:
                page_count = len(pdf.pages)
        docs_out.append(
            {
                **spec,
                "bytes": fpath.stat().st_size,
                "pages": page_count,
                "sha256": sha256_file(fpath),
            }
        )

    manifest = {
        "dataset": "Urbionic Dataset #002B - Mumbai Central Railway Suburban Train Timetable",
        "operator": "Central Railway (Indian Railways - Mumbai Division)",
        "portal_url": PORTAL_URL,
        "archive_portal_url": ARCHIVE_PORTAL_URL,
        "retrieved_on": RETRIEVED_ON,
        "documents": docs_out,
    }
    out_path = RAW_DIR / "source_manifest.json"
    out_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Wrote {out_path} ({len(docs_out)} documents verified)")
    for d in docs_out:
        print(f"  {d['filename']:42s} | pages={str(d['pages']):>4s} | bytes={d['bytes']:>9,d} | eff={d['timetable_effective_from']}")


if __name__ == "__main__":
    main()
