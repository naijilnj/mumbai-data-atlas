"""Parse cached Wikipedia wikitext (already downloaded) using `platform` & `platforms`
and compare against OSM platform `ref` numbers for all 133 stations.
"""

from __future__ import annotations

import json
from pathlib import Path
import re

BASE_DIR = Path(__file__).resolve().parents[1]
WIKI_CACHE = BASE_DIR / "data" / "raw" / "wikipedia" / "enwiki_infobox_raw.json"
INTERIM_DIR = BASE_DIR / "data" / "interim"


def extract_field(wt: str, names: tuple[str, ...]) -> str | None:
    for name in names:
        m = re.search(rf"^\s*\|\s*{name}\s*=\s*(.+?)$", wt, flags=re.MULTILINE | re.IGNORECASE)
        if m:
            val = m.group(1).strip()
            val = re.sub(r"<ref[^>]*>.*?</ref>", "", val)
            val = re.sub(r"<ref[^/>]*/>", "", val)
            val = re.sub(r"<!--.*?-->", "", val)
            val = val.strip()
            if val:
                return val
    return None


def main() -> None:
    wikitexts = json.loads(WIKI_CACHE.read_text(encoding="utf-8"))
    enriched = json.loads((INTERIM_DIR / "enriched_audit.json").read_text(encoding="utf-8"))

    matched_wiki = 0
    for r in enriched:
        wt = wikitexts.get(r["name"], "")
        plat = extract_field(wt, ("platform", "platforms"))
        code = extract_field(wt, ("code",))
        tracks = extract_field(wt, ("tracks",))
        r["wiki_platform_raw"] = plat
        r["wiki_code_raw"] = code
        r["wiki_tracks_raw"] = tracks
        if plat:
            matched_wiki += 1

    (INTERIM_DIR / "enriched_audit.json").write_text(json.dumps(enriched, indent=2), encoding="utf-8")
    print(f"Matched Wiki platform field: {matched_wiki} / {len(enriched)}")
    for r in enriched:
        osm_n = len(r["osm_platform_refs"])
        print(
            f"{r['sid']:9s} | {r['name']:36s} | code={r['code']:5s} | wiki_code={str(r['wiki_code_raw']):12s} "
            f"| wiki_plat={str(r['wiki_platform_raw'])[:32]:32s} | osm_refs({osm_n})={','.join(r['osm_platform_refs'][:8])}"
        )


if __name__ == "__main__":
    main()
