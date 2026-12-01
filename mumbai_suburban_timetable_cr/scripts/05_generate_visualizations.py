"""Generate 300-DPI 4-panel Operations & Frequency Atlas for Urbionic Dataset #002B (Central Railway)."""

from __future__ import annotations

from collections import Counter
import csv
from pathlib import Path
import matplotlib.pyplot as plt

BASE_DIR = Path(__file__).resolve().parents[1]
PROC_DIR = BASE_DIR / "data" / "processed"
VIS_DIR = BASE_DIR / "visuals"


def main() -> None:
    VIS_DIR.mkdir(parents=True, exist_ok=True)
    with (PROC_DIR / "trains.csv").open(encoding="utf-8") as f:
        trains = list(csv.DictReader(f))
    with (PROC_DIR / "stop_times.csv").open(encoding="utf-8") as f:
        stops = list(csv.DictReader(f))

    # 1. Hourly origin departure profile by corridor
    corridors = ["Central Main", "Harbour", "Trans-Harbour", "Port Line"]
    colors = {
        "Central Main": "#0055A4",
        "Harbour": "#00A878",
        "Trans-Harbour": "#E67E22",
        "Port Line": "#8E44AD",
    }
    hours = list(range(24))
    hourly_by_corr = {c: [0] * 24 for c in corridors}
    for s in stops:
        if s["stop_sequence"] == "1" and s["departure_time"]:
            hr = int(s["departure_time"].split(":")[0])
            hourly_by_corr[s["corridor"]][hr] += 1

    # 2. Top 15 busiest stations by scheduled daily stop events
    st_counts = Counter(f"{s['station_name']} ({s['station_code']})" for s in stops)
    top_stations = st_counts.most_common(15)[::-1]

    # 3. Corridor breakdown (Suburban EMU vs AC EMU)
    sub_counts = [sum(1 for t in trains if t["corridor"] == c and t["service_type"] == "Suburban EMU") for c in corridors]
    ac_counts = [sum(1 for t in trains if t["corridor"] == c and t["service_type"] == "AC EMU") for c in corridors]

    # 4. Top 12 Origin-Destination pairs
    od_counts = Counter(f"{t['origin_station_code']} -> {t['destination_station_code']}" for t in trains)
    top_od = od_counts.most_common(12)[::-1]

    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#CCCCCC", "axes.linewidth": 0.8})
    fig, axes = plt.subplots(2, 2, figsize=(16, 10.5), dpi=300)
    fig.patch.set_facecolor("#F9FAFB")

    # Panel A: Hourly departure stacked bar
    ax = axes[0, 0]
    ax.set_facecolor("#FFFFFF")
    bottom = [0] * 24
    for c in corridors:
        vals = hourly_by_corr[c]
        ax.bar(hours, vals, bottom=bottom, label=c, color=colors[c], width=0.8, alpha=0.92)
        bottom = [b + v for b, v in zip(bottom, vals)]
    ax.set_title("A. Hourly Scheduled Departures by Corridor (1,818 Services)", fontsize=11.5, fontweight="bold", pad=10)
    ax.set_xlabel("Hour of Day (00:00–23:59)", fontsize=9.5)
    ax.set_ylabel("Originating Trains / Hour", fontsize=9.5)
    ax.set_xticks(range(0, 24, 2))
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")

    # Panel B: Corridor & AC EMU mix
    ax = axes[0, 1]
    ax.set_facecolor("#FFFFFF")
    y_pos = range(len(corridors))
    ax.barh(y_pos, sub_counts, color="#2C5282", label="Non-AC Suburban EMU (1,710)", height=0.55)
    ax.barh(y_pos, ac_counts, left=sub_counts, color="#00B5D8", label="AC EMU (108: 80 Main + 28 Harbour)", height=0.55)
    for i, (s_v, a_v) in enumerate(zip(sub_counts, ac_counts)):
        tot = s_v + a_v
        ax.text(tot + 12, i, f"{tot:,} ({a_v} AC)" if a_v else f"{tot:,}", va="center", fontsize=9, fontweight="bold", color="#1A202C")
    ax.set_yticks(list(y_pos))
    ax.set_yticklabels(corridors, fontsize=9.5, fontweight="bold")
    ax.invert_yaxis()
    ax.set_xlim(0, 1060)
    ax.set_title("B. Scheduled Services by Corridor & Rolling Stock Class", fontsize=11.5, fontweight="bold", pad=10)
    ax.set_xlabel("Daily Scheduled Services", fontsize=9.5)
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")

    # Panel C: Top 15 Busiest Stations
    ax = axes[1, 0]
    ax.set_facecolor("#FFFFFF")
    st_labels = [x[0] for x in top_stations]
    st_vals = [x[1] for x in top_stations]
    ax.barh(st_labels, st_vals, color="#0055A4", alpha=0.88, height=0.68)
    for i, v in enumerate(st_vals):
        ax.text(v + 20, i, f"{v:,}", va="center", fontsize=8.2, color="#1A202C")
    ax.set_xlim(0, max(st_vals) * 1.16)
    ax.set_title("C. Top 15 Central Railway Stations by Daily Scheduled Stops", fontsize=11.5, fontweight="bold", pad=10)
    ax.set_xlabel("Scheduled Stop Events / Day", fontsize=9.5)
    ax.tick_params(axis="y", labelsize=8.3)
    ax.grid(axis="x", linestyle="--", alpha=0.4)

    # Panel D: Top 12 Origin-Destination Pairs
    ax = axes[1, 1]
    ax.set_facecolor("#FFFFFF")
    od_labels = [x[0] for x in top_od]
    od_vals = [x[1] for x in top_od]
    ax.barh(od_labels, od_vals, color="#00A878", alpha=0.88, height=0.68)
    for i, v in enumerate(od_vals):
        ax.text(v + 3, i, f"{v}", va="center", fontsize=8.5, color="#1A202C")
    ax.set_xlim(0, max(od_vals) * 1.15)
    ax.set_title("D. Top 12 Origin → Destination Service Pairs", fontsize=11.5, fontweight="bold", pad=10)
    ax.set_xlabel("Scheduled Services / Day", fontsize=9.5)
    ax.tick_params(axis="y", labelsize=8.8)
    ax.grid(axis="x", linestyle="--", alpha=0.4)

    fig.suptitle(
        "Mumbai Central Railway Suburban Timetable - Operations & Frequency Atlas (Urbionic Dataset #002B)",
        fontsize=14.5,
        fontweight="bold",
        y=0.98,
        color="#0F172A",
    )
    fig.text(
        0.5,
        0.01,
        "Source: Official Central Railway Mumbai Suburban PTT PDFs (Main ML'24, Harbour 2026-05-01, Trans-Harbour 2024-01-13, Port Line 2025-12-15) | 1,818 services · 32,094 stops · 97 stations",
        ha="center",
        fontsize=8.5,
        color="#475569",
    )
    plt.tight_layout(rect=[0.01, 0.03, 0.99, 0.95])
    out_png = VIS_DIR / "mumbai_cr_timetable_2026_analysis.png"
    fig.savefig(out_png, dpi=300)
    plt.close(fig)
    print(f"Saved 300-DPI Operations Atlas -> {out_png}")


if __name__ == "__main__":
    main()
