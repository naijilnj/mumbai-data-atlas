"""Generate a self-contained interactive HTML Leaflet map of Urbionic Dataset #001
(`visuals/mumbai_suburban_railway_interactive.html`) for exploring all 133 stations.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = BASE_DIR / "data" / "processed"
VISUALS_DIR = BASE_DIR / "visuals"

LINE_COLORS = {
    "Western": "#38BDF8",
    "Central": "#F97316",
    "Harbour": "#22C55E",
    "Trans-Harbour": "#A855F7",
    "Nerul-Uran": "#F43F5E",
    "Vasai-Diva-Panvel": "#FACC15",
}


def main() -> None:
    VISUALS_DIR.mkdir(parents=True, exist_ok=True)
    with (PROCESSED_DIR / "mumbai_suburban_stations.csv").open(encoding="utf-8") as f:
        stations = list(csv.DictReader(f))
    with (PROCESSED_DIR / "mumbai_suburban_station_lines.csv").open(encoding="utf-8") as f:
        line_stops = list(csv.DictReader(f))

    branches: dict[str, dict] = {}
    for row in line_stops:
        b = row["corridor_branch"]
        if b not in branches:
            branches[b] = {"line": row["line"], "color": LINE_COLORS[row["line"]], "coords": []}
        branches[b]["coords"].append([float(row["latitude"]), float(row["longitude"])])

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Urbionic #001 - Mumbai Suburban Railway Interactive Atlas</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; background: #09111E; color: #F8FAFC; }}
    #map {{ width: 100vw; height: 100vh; }}
    .header-card {{
      position: absolute; top: 16px; left: 56px; z-index: 1000;
      background: rgba(14, 26, 43, 0.92); backdrop-filter: blur(8px);
      border: 1px solid #1E293B; border-radius: 10px; padding: 14px 18px;
      max-width: 430px; box-shadow: 0 10px 25px rgba(0,0,0,0.45);
    }}
    .header-card h1 {{ font-size: 16px; font-weight: 700; letter-spacing: 0.3px; margin-bottom: 4px; }}
    .header-card p {{ font-size: 12.5px; color: #94A3B8; line-height: 1.4; }}
    .kpi-row {{ display: flex; gap: 14px; margin-top: 10px; padding-top: 10px; border-top: 1px solid #1E293B; }}
    .kpi {{ font-size: 11.5px; color: #CBD5E1; }}
    .kpi strong {{ display: block; font-size: 15px; color: #38BDF8; }}
    .legend-card {{
      position: absolute; bottom: 24px; right: 16px; z-index: 1000;
      background: rgba(14, 26, 43, 0.92); backdrop-filter: blur(8px);
      border: 1px solid #1E293B; border-radius: 10px; padding: 12px 16px;
      font-size: 12px; box-shadow: 0 10px 25px rgba(0,0,0,0.45);
    }}
    .legend-item {{ display: flex; align-items: center; gap: 8px; margin: 5px 0; color: #E2E8F0; }}
    .swatch {{ width: 18px; height: 4px; border-radius: 2px; }}
    .leaflet-popup-content-wrapper, .leaflet-popup-tip {{
      background: #0F172A; color: #F8FAFC; border: 1px solid #334155;
    }}
    .popup-title {{ font-size: 14px; font-weight: 700; margin-bottom: 6px; color: #38BDF8; }}
    .popup-grid {{ font-size: 12px; line-height: 1.55; color: #CBD5E1; }}
    .popup-grid b {{ color: #94A3B8; }}
    a {{ color: #38BDF8; }}
  </style>
</head>
<body>
  <div class="header-card">
    <h1>Urbionic Dataset #001 - Mumbai Suburban Railway</h1>
    <p>Interactive validation &amp; network explorer across Western &amp; Central Railway suburban corridors.</p>
    <div class="kpi-row">
      <div class="kpi"><strong>133</strong>Stations</div>
      <div class="kpi"><strong>6</strong>Corridors</div>
      <div class="kpi"><strong>486</strong>Platforms</div>
      <div class="kpi"><strong>35</strong>Interchanges</div>
    </div>
  </div>
  <div class="legend-card">
    <div style="font-weight:700;margin-bottom:6px;color:#94A3B8;">CORRIDORS</div>
    <div class="legend-item"><span class="swatch" style="background:#38BDF8"></span>Western Line</div>
    <div class="legend-item"><span class="swatch" style="background:#F97316"></span>Central Line</div>
    <div class="legend-item"><span class="swatch" style="background:#22C55E"></span>Harbour Line</div>
    <div class="legend-item"><span class="swatch" style="background:#A855F7"></span>Trans-Harbour Line</div>
    <div class="legend-item"><span class="swatch" style="background:#F43F5E"></span>Port Line (Nerul–Uran)</div>
    <div class="legend-item"><span class="swatch" style="background:#FACC15"></span>Vasai Rd–Diva–Panvel</div>
  </div>
  <div id="map"></div>
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <script>
    const map = L.map('map').setView([19.12, 72.96], 11);
    L.tileLayer('https://{{s}}.basemaps.cartocdn.com/dark_all/{{z}}/{{x}}/{{y}}{{r}}.png', {{
      attribution: '&copy; OpenStreetMap contributors &copy; CARTO | Urbionic Dataset #001',
      maxZoom: 19
    }}).addTo(map);

    const branches = {json.dumps(branches)};
    const stations = {json.dumps(stations)};
    const colors = {json.dumps(LINE_COLORS)};

    Object.entries(branches).forEach(([name, b]) => {{
      L.polyline(b.coords, {{ color: b.color, weight: 3.5, opacity: 0.85 }})
        .bindTooltip(name, {{ sticky: true }})
        .addTo(map);
    }});

    stations.forEach(s => {{
      const isTerm = s.is_terminus === 'True';
      const isInter = s.is_interchange === 'True';
      const col = colors[s.line] || '#38BDF8';
      const marker = L.circleMarker([parseFloat(s.latitude), parseFloat(s.longitude)], {{
        radius: isTerm ? 7.5 : (isInter ? 6 : 4.5),
        fillColor: isTerm ? '#FFFFFF' : (isInter ? '#0F172A' : col),
        color: isTerm ? col : (isInter ? '#F8FAFC' : '#09111E'),
        weight: isTerm ? 2.5 : (isInter ? 2 : 1),
        fillOpacity: 1
      }}).addTo(map);

      marker.bindPopup(`
        <div class="popup-title">${{s.station_name}} (${{s.station_code}})</div>
        <div class="popup-grid">
          <b>ID:</b> ${{s.station_id}} &nbsp;|&nbsp; <b>Zone:</b> ${{s.railway_zone}} (${{s.division}})<br/>
          <b>Lines Served:</b> ${{s.lines_served}}<br/>
          <b>Primary Sequence:</b> #${{s.station_sequence}} on ${{s.line}}<br/>
          <b>Active Platforms:</b> ${{s.platform_count}}<br/>
          <b>Interchange:</b> ${{s.is_interchange}} &nbsp;|&nbsp; <b>Terminus:</b> ${{s.is_terminus}}<br/>
          <b>Coordinates:</b> ${{s.latitude}}, ${{s.longitude}}<br/>
          <b>Confidence:</b> ${{s.confidence}} (${{s.last_verified}})<br/>
          <b>Reference:</b> <a href="${{s.source_url}}" target="_blank" rel="noopener">Source Link ↗</a>
        </div>
      `);
    }});
  </script>
</body>
</html>
"""
    out_html = VISUALS_DIR / "mumbai_suburban_railway_interactive.html"
    out_html.write_text(html, encoding="utf-8")
    print(f"Saved interactive map -> {out_html} ({out_html.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
