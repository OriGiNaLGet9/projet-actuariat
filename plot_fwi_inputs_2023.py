"""
Plot the four meteorological inputs used in the FWI calculation.
"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt


PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "Bases_de_données"
RESULTS = DATA_DIR / "analyse FWI" / "fwi_results_gps_42.5443_2.98998.csv"
OUTPUT_DIR = DATA_DIR / "analyse FWI"
EVENT_DATE = datetime(2023, 8, 14)
PEAK_DATE = datetime(2023, 8, 4)


def read_results() -> tuple[list[datetime], dict[str, list[float]], dict[str, list[float]]]:
    dates: list[datetime] = []
    weather = {"temperature_c": [], "relative_humidity": [], "wind_kmh": [], "rain_mm": []}
    indices = {"ffmc": [], "dmc": [], "dc": [], "isi": [], "bui": [], "fwi": [], "dsr": []}

    with RESULTS.open(newline="", encoding="utf-8") as csvfile:
        for row in csv.DictReader(csvfile):
            dates.append(datetime.strptime(row["date"], "%Y-%m-%d"))
            for field in weather:
                weather[field].append(float(row[field]))
            for field in indices:
                indices[field].append(float(row[field]))
    return dates, weather, indices


def add_event(ax, event_date: datetime) -> None:
    ax.axvline(event_date, color="#d62728", linewidth=1.8)
    ax.scatter([event_date], [0], color="#d62728", s=0)


def main() -> None:
    dates, weather, indices = read_results()
    event_index = dates.index(EVENT_DATE)

    fig, axes = plt.subplots(4, 1, figsize=(14, 12), sharex=True)
    panels = (
        ("temperature_c", "Temperature (C)", "Temperature a midi", "#e67e22"),
        ("relative_humidity", "Humidite relative (%)", "Humidite relative", "#7b1fa2"),
        ("wind_kmh", "Vent (km/h)", "Vent a midi", "#1565c0"),
        ("rain_mm", "Precipitations (mm/24 h)", "Pluie des dernieres 24 h", "#00897b"),
    )

    for ax, (field, label, title, color) in zip(axes, panels):
        ax.plot(dates, weather[field], color=color, linewidth=1.5)
        ax.axvline(EVENT_DATE, color="#d62728", linewidth=1.8, label="14 août 2023")
        ax.axvline(
            PEAK_DATE,
            color="#f57c00",
            linewidth=1.8,
            linestyle="--",
            label="Pic du 4 août 2023",
        )
        ax.scatter(
            [EVENT_DATE],
            [weather[field][event_index]],
            color="#d62728",
            s=38,
            zorder=4,
        )
        ax.set_title(title)
        ax.set_ylabel(label)
        ax.grid(alpha=0.25)

    axes[-1].set_xlabel("Date")
    axes[-1].xaxis.set_major_locator(mdates.MonthLocator())
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    axes[0].legend(loc="upper right")
    fig.suptitle(
        "Donnees d'entree du FWI en 2023 - 42.544278, 2.989980",
        fontsize=15,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.985))
    output = OUTPUT_DIR / "fwi_input_data_2023.png"
    fig.savefig(output, dpi=170, bbox_inches="tight")
    plt.close(fig)

    zoom_start = datetime(2023, 7, 28)
    zoom_end = datetime(2023, 8, 18)
    fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True)

    axes[0].plot(dates, indices["fwi"], color="#1565c0", linewidth=1.8, label="FWI")
    axes[0].axvline(EVENT_DATE, color="#d62728", linewidth=1.8, label="14 août 2023")
    axes[0].axvline(
        PEAK_DATE,
        color="#f57c00",
        linewidth=1.8,
        linestyle="--",
        label="Pic du 4 août 2023",
    )
    axes[0].scatter([EVENT_DATE], [indices["fwi"][event_index]], color="#d62728", s=40)
    axes[0].set_ylabel("FWI")
    axes[0].set_title("Zoom sur le pic puis la baisse du FWI")
    axes[0].grid(alpha=0.25)
    axes[0].legend(loc="upper left")

    axes[1].plot(dates, weather["relative_humidity"], color="#7b1fa2", linewidth=1.5, label="Humidité (%)")
    axes[1].plot(dates, weather["wind_kmh"], color="#1565c0", linewidth=1.5, label="Vent (km/h)")
    axes[1].axvline(EVENT_DATE, color="#d62728", linewidth=1.8)
    axes[1].set_ylabel("Humidité / vent")
    axes[1].set_xlabel("Date")
    axes[1].set_xlim(zoom_start, zoom_end)
    axes[1].grid(alpha=0.25)
    axes[1].legend(loc="upper right")
    axes[1].xaxis.set_major_locator(mdates.DayLocator(interval=2))
    axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    fig.tight_layout()
    zoom_output = OUTPUT_DIR / "fwi_peak_zoom_2023.png"
    fig.savefig(zoom_output, dpi=170, bbox_inches="tight")
    plt.close(fig)

    print(output)
    print(zoom_output)


if __name__ == "__main__":
    main()
