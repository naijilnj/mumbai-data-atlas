"""Generate the publication-grade Urbionic Dataset #001 cartographic map:
`Mumbai Suburban Railway Network — Station Map` (300 DPI PNG + zoomed core inset).
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_OSM_GEOM = BASE_DIR / "data" / "raw" / "osm" / "mmr_rail_and_coastline_geom.json"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
VISUALS_DIR = BASE_DIR / "visuals"

# Urbionic Editorial Cartography Palette
BG_OCEAN = "#09111E"
BG_PANEL = "#0E1A2B"
COAST_COLOR = "#1E3350"
RAIL_BG_TRACK = "#1B2A40"

LINE_COLORS = {
    "Western": "#38BDF8",            # Sky Cyan
    "Central": "#F97316",            # Vibrant Amber-Orange
    "Harbour": "#22C55E",            # Emerald Green
    "Trans-Harbour": "#A855F7",      # Royal Violet
    "Nerul-Uran": "#F43F5E",         # Coral Rose
    "Vasai-Diva-Panvel": "#FACC15",  # Warm Gold
}


def load_data() -> tuple[list[dict], list[dict], list[list[tuple[float, float]]], list[list[tuple[float, float]]]]:
    with (PROCESSED_DIR / "mumbai_suburban_stations.csv").open(encoding="utf-8") as f:
        stations = list(csv.DictReader(f))
    with (PROCESSED_DIR / "mumbai_suburban_station_lines.csv").open(encoding="utf-8") as f:
        line_stops = list(csv.DictReader(f))

    coastlines: list[list[tuple[float, float]]] = []
    rail_ways: list[list[tuple[float, float]]] = []
    if RAW_OSM_GEOM.exists():
        raw = json.loads(RAW_OSM_GEOM.read_text(encoding="utf-8"))
        for el in raw.get("elements", []):
            geom = el.get("geometry") or []
            if len(geom) < 2:
                continue
            pts = [(pt["lon"], pt["lat"]) for pt in geom]
            tags = el.get("tags") or {}
            if tags.get("natural") == "coastline":
                coastlines.append(pts)
            elif tags.get("railway") == "rail":
                rail_ways.append(pts)

    return stations, line_stops, coastlines, rail_ways


def draw_network(
    ax: plt.Axes,
    stations: list[dict],
    line_stops: list[dict],
    coastlines: list[list[tuple[float, float]]],
    rail_ways: list[list[tuple[float, float]]],
    xlim: tuple[float, float],
    ylim: tuple[float, float],
    corridor_lw: float = 2.0,
    node_scale: float = 1.0,
) -> None:
    ax.set_facecolor(BG_PANEL)

    # 1. Coastline & background rail context
    for pts in coastlines:
        xs, ys = zip(*pts)
        ax.plot(xs, ys, color=COAST_COLOR, linewidth=0.9, alpha=0.85, zorder=1)

    for pts in rail_ways:
        xs, ys = zip(*pts)
        ax.plot(xs, ys, color=RAIL_BG_TRACK, linewidth=0.55, alpha=0.45, zorder=2)

    # 2. Group ordered stops by corridor_branch and plot clean topological polylines
    branches: dict[tuple[str, str], list[dict]] = {}
    for row in line_stops:
        key = (row["line"], row["corridor_branch"])
        branches.setdefault(key, []).append(row)

    # Slight visual offset on shared multi-line segments for clarity
    offsets = {
        "Western": (-0.0012, 0.0),
        "Central": (0.0, 0.0),
        "Harbour": (0.0012, -0.0008),
        "Trans-Harbour": (0.0018, 0.0008),
        "Nerul-Uran": (0.0, -0.0012),
        "Vasai-Diva-Panvel": (0.0010, 0.0010),
    }

    for (line_name, _branch), stops in branches.items():
        stops_sorted = sorted(stops, key=lambda r: int(r["station_sequence"]))
        dx, dy = offsets.get(line_name, (0.0, 0.0))
        xs = [float(s["longitude"]) + dx for s in stops_sorted]
        ys = [float(s["latitude"]) + dy for s in stops_sorted]
        col = LINE_COLORS[line_name]
        ax.plot(
            xs,
            ys,
            color=col,
            linewidth=corridor_lw + 1.4,
            alpha=0.18,
            solid_capstyle="round",
            zorder=3,
        )
        ax.plot(
            xs,
            ys,
            color=col,
            linewidth=corridor_lw,
            alpha=0.95,
            solid_capstyle="round",
            zorder=4,
        )

    # 3. Plot stations
    for st in stations:
        lon = float(st["longitude"])
        lat = float(st["latitude"])
        if not (xlim[0] <= lon <= xlim[1] and ylim[0] <= lat <= ylim[1]):
            continue
        is_inter = st["is_interchange"] == "True"
        is_term = st["is_terminus"] == "True"
        col = LINE_COLORS[st["line"]]

        if is_term:
            ax.scatter(
                [lon],
                [lat],
                s=68 * node_scale,
                facecolor="#FFFFFF",
                edgecolor=col,
                linewidths=2.0,
                zorder=7,
            )
        elif is_inter:
            ax.scatter(
                [lon],
                [lat],
                s=44 * node_scale,
                facecolor="#0F172A",
                edgecolor="#F8FAFC",
                linewidths=1.5,
                zorder=6,
            )
        else:
            ax.scatter(
                [lon],
                [lat],
                s=18 * node_scale,
                facecolor=col,
                edgecolor="#09111E",
                linewidths=0.6,
                zorder=5,
            )

    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect(1.0 / 0.945)  # Cosine(19.2 deg) Mercator aspect correction


def annotate_labels(
    ax: plt.Axes,
    stations_by_code: dict[str, dict],
    labels_spec: list[tuple[str, str, tuple[float, float], str]],
    fontsize: float = 8.0,
) -> None:
    stroke = [pe.withStroke(linewidth=2.6, foreground="#09111E")]
    for code, display, (ox, oy), ha in labels_spec:
        st = stations_by_code.get(code)
        if not st:
            continue
        lon, lat = float(st["longitude"]), float(st["latitude"])
        is_term = st["is_terminus"] == "True"
        weight = "bold" if is_term else "medium"
        color = "#F8FAFC" if is_term else "#CBD5E1"
        ax.annotate(
            display,
            xy=(lon, lat),
            xytext=(ox, oy),
            textcoords="offset points",
            ha=ha,
            va="center",
            fontsize=fontsize if not is_term else fontsize + 0.6,
            fontweight=weight,
            color=color,
            path_effects=stroke,
            arrowprops={
                "arrowstyle": "-",
                "color": "#475569",
                "lw": 0.6,
                "shrinkA": 0,
                "shrinkB": 3,
            }
            if abs(ox) + abs(oy) >= 14
            else None,
            zorder=9,
        )


def main() -> None:
    VISUALS_DIR.mkdir(parents=True, exist_ok=True)
    stations, line_stops, coastlines, rail_ways = load_data()
    by_code = {s["station_code"]: s for s in stations}

    plt.rcParams["font.sans-serif"] = ["Segoe UI", "DejaVu Sans", "Arial"]
    fig = plt.figure(figsize=(18, 12.5), dpi=300, facecolor=BG_OCEAN)

    # Left panel: Full MMR Network (Dahanu Rd to Khopoli & Uran)
    ax_main = fig.add_axes([0.04, 0.07, 0.46, 0.79])
    draw_network(
        ax_main,
        stations,
        line_stops,
        coastlines,
        rail_ways,
        xlim=(72.68, 73.54),
        ylim=(18.74, 20.05),
        corridor_lw=2.1,
        node_scale=0.95,
    )

    main_labels = [
        ("DRD", "Dahanu Road (DRD)", (8, 2), "left"),
        ("BOR", "Boisar", (7, 0), "left"),
        ("PLG", "Palghar", (7, 0), "left"),
        ("VR", "Virar (VR)", (-8, 2), "right"),
        ("BSR", "Vasai Road", (-8, -2), "right"),
        ("BVI", "Borivali", (-8, 0), "right"),
        ("ADH", "Andheri", (-8, 0), "right"),
        ("CCG", "Churchgate", (-9, 4), "right"),
        ("CSMT", "Mumbai CSMT", (-9, -10), "right"),
        ("TNA", "Thane", (-9, 6), "right"),
        ("DIVA", "Diva Jn", (-6, -9), "right"),
        ("BIRD", "Bhiwandi Rd", (6, 6), "left"),
        ("KYN", "Kalyan Jn", (-8, 7), "right"),
        ("TLA", "Titwala", (-7, 5), "right"),
        ("ASO", "Asangaon", (-7, 5), "right"),
        ("KSRA", "Kasara (KSRA)", (-8, 6), "right"),
        ("BUD", "Badlapur", (8, 3), "left"),
        ("NRL", "Neral Jn", (8, 2), "left"),
        ("KJT", "Karjat", (8, 2), "left"),
        ("KHPI", "Khopoli (KHPI)", (8, -2), "left"),
        ("PNVL", "Panvel (PNVL)", (8, 2), "left"),
        ("URAN", "Uran (URAN)", (8, -4), "left"),
    ]
    annotate_labels(ax_main, by_code, main_labels, fontsize=8.2)

    # Draw dashed zoom indicator box on Main Map
    zx0, zx1 = 72.77, 73.185
    zy0, zy1 = 18.85, 19.34
    ax_main.plot(
        [zx0, zx1, zx1, zx0, zx0],
        [zy0, zy0, zy1, zy1, zy0],
        linestyle="--",
        linewidth=1.0,
        color="#94A3B8",
        alpha=0.75,
        zorder=8,
    )
    ax_main.text(
        zx1 - 0.01,
        zy1 + 0.015,
        "Core Inset →",
        color="#94A3B8",
        fontsize=8,
        ha="right",
        va="bottom",
    )

    ax_main.set_title(
        "A. Full Regional Coverage (MMR Suburban Extent)",
        color="#E2E8F0",
        fontsize=11.5,
        fontweight="bold",
        loc="left",
        pad=10,
    )
    ax_main.tick_params(colors="#64748B", labelsize=8)
    for spine in ax_main.spines.values():
        spine.set_edgecolor("#1E293B")
        spine.set_linewidth(1.2)
    ax_main.set_xlabel("Longitude (°E)", color="#94A3B8", fontsize=8.5)
    ax_main.set_ylabel("Latitude (°N)", color="#94A3B8", fontsize=8.5)
    ax_main.grid(color="#1E293B", linestyle=":", linewidth=0.6, alpha=0.6)

    # Right panel: Core Urban & Navi Mumbai Inset
    ax_inset = fig.add_axes([0.53, 0.21, 0.43, 0.65])
    draw_network(
        ax_inset,
        stations,
        line_stops,
        coastlines,
        rail_ways,
        xlim=(zx0, zx1),
        ylim=(zy0, zy1),
        corridor_lw=2.6,
        node_scale=1.25,
    )

    inset_labels = [
        ("BYR", "Bhayandar", (-8, 0), "right"),
        ("BVI", "Borivali (10p)", (-8, 0), "right"),
        ("GMN", "Goregaon", (-8, 0), "right"),
        ("ADH", "Andheri (9p)", (-8, 0), "right"),
        ("BA", "Bandra", (-8, 0), "right"),
        ("MM", "Mahim Jn", (-8, -1), "right"),
        ("DDR", "Dadar WR/CR (14p)", (-10, 0), "right"),
        ("PBHD", "Prabhadevi / Parel", (-10, -2), "right"),
        ("MMCT", "Mumbai Central", (-9, 0), "right"),
        ("CCG", "Churchgate", (-9, 2), "right"),
        ("CSMT", "Mumbai CSMT (18p)", (10, -5), "left"),
        ("VDLR", "Vadala Rd", (9, -2), "left"),
        ("CLA", "Kurla (8p)", (10, -6), "left"),
        ("GC", "Ghatkopar", (-10, 5), "right"),
        ("TNA", "Thane (10p)", (-10, 6), "right"),
        ("DIGH", "Digha Gaon", (-9, -9), "right"),
        ("DIVA", "Diva Jn (8p)", (9, -6), "left"),
        ("KOPR", "Kopar", (-9, 5), "right"),
        ("KYN", "Kalyan Jn (8p)", (-8, 9), "right"),
        ("BIRD", "Bhiwandi Rd", (7, 3), "left"),
        ("TUH", "Turbhe", (8, 3), "left"),
        ("VSH", "Vashi", (-8, -5), "right"),
        ("JNJ", "Juinagar", (8, 2), "left"),
        ("NEU", "Nerul (6p)", (-8, -3), "right"),
        ("BEPR", "CBD Belapur", (8, 11), "left"),
        ("PNVL", "Panvel (7p)", (8, 3), "left"),
        ("TRGR", "Targhar (NMIA)", (-9, -3), "right"),
        ("KARP", "Kharkopar", (-8, -2), "right"),
        ("GAVN", "Gavhan", (8, 0), "left"),
        ("SEMK", "Shematikhar", (8, -1), "left"),
        ("NESA", "Nhava Sheva", (8, -1), "left"),
        ("URAN", "Uran", (-8, -6), "right"),
    ]
    annotate_labels(ax_inset, by_code, inset_labels, fontsize=8.0)

    ax_inset.set_title(
        "B. Greater Mumbai, Thane & Navi Mumbai Core (Interchanges & Platform Hubs)",
        color="#E2E8F0",
        fontsize=11.5,
        fontweight="bold",
        loc="left",
        pad=10,
    )
    ax_inset.tick_params(colors="#64748B", labelsize=8)
    for spine in ax_inset.spines.values():
        spine.set_edgecolor("#334155")
        spine.set_linewidth(1.2)
    ax_inset.set_xlabel("Longitude (°E)", color="#94A3B8", fontsize=8.5)
    ax_inset.grid(color="#1E293B", linestyle=":", linewidth=0.6, alpha=0.6)

    # Legend & Summary Card (bottom right below inset)
    ax_leg = fig.add_axes([0.53, 0.055, 0.43, 0.115])
    ax_leg.set_facecolor(BG_PANEL)
    ax_leg.set_xticks([])
    ax_leg.set_yticks([])
    for spine in ax_leg.spines.values():
        spine.set_edgecolor("#1E293B")
        spine.set_linewidth(1.2)

    legend_handles = [
        Line2D([0], [0], color=LINE_COLORS["Western"], lw=3, label="Western Line (37 stn)"),
        Line2D([0], [0], color=LINE_COLORS["Central"], lw=3, label="Central Line (51 primary)"),
        Line2D([0], [0], color=LINE_COLORS["Harbour"], lw=3, label="Harbour Line (CSMT–Panvel/Goregaon)"),
        Line2D([0], [0], color=LINE_COLORS["Trans-Harbour"], lw=3, label="Trans-Harbour (Thane–Vashi/Panvel)"),
        Line2D([0], [0], color=LINE_COLORS["Nerul-Uran"], lw=3, label="Port Line (Nerul/Belapur–Uran)"),
        Line2D([0], [0], color=LINE_COLORS["Vasai-Diva-Panvel"], lw=3, label="Vasai Rd–Diva–Panvel Line"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor="#FFFFFF", markeredgecolor="#38BDF8", markersize=8, markeredgewidth=2, label="Corridor Terminus"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor="#0F172A", markeredgecolor="#F8FAFC", markersize=7, markeredgewidth=1.5, label="Interchange / Junction"),
    ]
    leg = ax_leg.legend(
        handles=legend_handles,
        loc="center",
        ncol=2,
        frameon=False,
        fontsize=8.5,
        labelcolor="#E2E8F0",
        columnspacing=1.6,
        handlelength=2.2,
    )
    for txt in leg.get_texts():
        txt.set_fontweight("medium")

    # Header Block
    fig.text(
        0.04,
        0.945,
        "MUMBAI SUBURBAN RAILWAY NETWORK — STATION & CORRIDOR ATLAS",
        color="#F8FAFC",
        fontsize=18.5,
        fontweight="bold",
    )
    fig.text(
        0.04,
        0.913,
        "Urbionic Dataset #001  ·  133 Operational Stations  ·  6 Corridors (10 Branches)  ·  486 Passenger Platforms  ·  WGS84 Geospatial Reference",
        color="#94A3B8",
        fontsize=10.8,
    )

    # Footer Attribution
    fig.text(
        0.04,
        0.02,
        "Urbionic Open Urban Mobility Series (#001)  |  Sources: Indian Railways (Western & Central Railway), OpenStreetMap Contributors (ODbL), Wikidata  |  Verified: 2026-11-29",
        color="#64748B",
        fontsize=8.5,
    )

    out_png = VISUALS_DIR / "mumbai_suburban_railway_map.png"
    fig.savefig(out_png, dpi=300, facecolor=BG_OCEAN)
    plt.close(fig)
    print(f"Saved high-resolution map -> {out_png} ({out_png.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
