"""
Plot the 2025 FWI and SWI evolution for one SAFRAN grid cell.
"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt


PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "Bases_de_données"
FWI_PATH = DATA_DIR / "fwi_results_gps_43.089_2.70178.csv"
WEATHER_PATH = DATA_DIR / "QUOT_SIM2_2025.csv"
LAMBX = 6280.0
LAMBY = 17850.0
EVENT_DATE = datetime(2025, 8, 5)


def read_fwi() -> tuple[list[datetime], list[float]]:
    dates = []
    values = []
    with FWI_PATH.open(newline="", encoding="utf-8") as csvfile:
        for row in csv.DictReader(csvfile):
            dates.append(datetime.strptime(row["date"], "%Y-%m-%d"))
            values.append(float(row["fwi"]))
    return dates, values


def read_swi() -> tuple[list[datetime], list[float]]:
    dates = []
    values = []
    with WEATHER_PATH.open(newline="", encoding="utf-8-sig") as csvfile:
        reader = csv.DictReader(csvfile, delimiter=";")
        for row in reader:
            if float(row["LAMBX"]) != LAMBX or float(row["LAMBY"]) != LAMBY:
                continue
            date = datetime.strptime(row["DATE"], "%Y%m%d")
            dates.append(date)
            values.append(float(row["SWI"]))
    return dates, values


def main() -> None:
    fwi_dates, fwi_values = read_fwi()
    swi_dates, swi_values = read_swi()

    fig, ax_fwi = plt.subplots(figsize=(13, 6))
    ax_swi = ax_fwi.twinx()

    ax_fwi.plot(
        fwi_dates,
        fwi_values,
        color="#1565c0",
        linewidth=1.7,
        label="FWI",
    )
    ax_swi.plot(
        swi_dates,
        swi_values,
        color="#2e7d32",
        linewidth=1.7,
        label="SWI",
    )

    ax_fwi.axvline(
        EVENT_DATE,
        color="#d62728",
        linewidth=2,
        label="5 août 2025",
    )
    ax_fwi.scatter(
        [EVENT_DATE],
        [fwi_values[fwi_dates.index(EVENT_DATE)]],
        color="#d62728",
        s=36,
        zorder=5,
    )
    ax_swi.scatter(
        [EVENT_DATE],
        [swi_values[swi_dates.index(EVENT_DATE)]],
        color="#d62728",
        s=36,
        zorder=5,
    )

    ax_fwi.set_title(
        "Evolution du FWI et du SWI en 2025 - 43.08897, 2.70178",
        fontsize=13,
    )
    ax_fwi.set_xlabel("Date")
    ax_fwi.set_ylabel("FWI", color="#1565c0")
    ax_swi.set_ylabel("SWI", color="#2e7d32")
    ax_fwi.tick_params(axis="y", colors="#1565c0")
    ax_swi.tick_params(axis="y", colors="#2e7d32")
    ax_fwi.xaxis.set_major_locator(mdates.MonthLocator())
    ax_fwi.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax_fwi.grid(alpha=0.25)

    lines = ax_fwi.lines + ax_swi.lines
    labels = [line.get_label() for line in lines]
    ax_fwi.legend(lines, labels, loc="upper left")

    fig.tight_layout()
    output_dir = DATA_DIR / "fwi_2025_plots"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "fwi_swi_2025_evolution.png"
    fig.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(fig)

    fwi_event = fwi_values[fwi_dates.index(EVENT_DATE)]
    swi_event = swi_values[swi_dates.index(EVENT_DATE)]
    print(f"FWI au 5 août 2025 : {fwi_event:.3f}")
    print(f"SWI au 5 août 2025 : {swi_event:.3f}")
    print(output_path)


if __name__ == "__main__":
    main()
