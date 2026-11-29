"""
Plot 2023 FWI and 10-day standardized soil wetness index for one grid cell.
"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt


PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "Bases_de_données"
FWI_PATH = DATA_DIR / "analyse FWI" / "fwi_results_gps_42.5443_2.98998.csv"
WEATHER_PATH = DATA_DIR / "QUOT_SIM2_2023.csv"
LAMBX = 6520.0
LAMBY = 17290.0
EVENT_DATE = datetime(2023, 8, 14)


def read_fwi() -> tuple[list[datetime], list[float]]:
    dates = []
    values = []
    with FWI_PATH.open(newline="", encoding="utf-8") as csvfile:
        for row in csv.DictReader(csvfile):
            dates.append(datetime.strptime(row["date"], "%Y-%m-%d"))
            values.append(float(row["fwi"]))
    return dates, values


def read_sswi() -> tuple[list[datetime], list[float]]:
    dates = []
    values = []
    with WEATHER_PATH.open(newline="", encoding="utf-8-sig") as csvfile:
        reader = csv.DictReader(csvfile, delimiter=";")
        for row in reader:
            if float(row["LAMBX"]) != LAMBX or float(row["LAMBY"]) != LAMBY:
                continue
            dates.append(datetime.strptime(row["DATE"], "%Y%m%d"))
            values.append(float(row["SSWI_10J"]))
    return dates, values


def main() -> None:
    fwi_dates, fwi_values = read_fwi()
    sswi_dates, sswi_values = read_sswi()

    fig, ax_fwi = plt.subplots(figsize=(13, 6))
    ax_sswi = ax_fwi.twinx()

    line_fwi, = ax_fwi.plot(
        fwi_dates,
        fwi_values,
        color="#1565c0",
        linewidth=1.7,
        label="FWI",
    )
    line_sswi, = ax_sswi.plot(
        sswi_dates,
        sswi_values,
        color="#6a1b9a",
        linewidth=1.7,
        label="SSWI_10J",
    )
    line_event = ax_fwi.axvline(
        EVENT_DATE,
        color="#d62728",
        linewidth=2,
        label="14 août 2023",
    )

    ax_fwi.scatter(
        [EVENT_DATE],
        [fwi_values[fwi_dates.index(EVENT_DATE)]],
        color="#d62728",
        s=36,
        zorder=5,
    )
    ax_sswi.scatter(
        [EVENT_DATE],
        [sswi_values[sswi_dates.index(EVENT_DATE)]],
        color="#d62728",
        s=36,
        zorder=5,
    )

    ax_fwi.set_title(
        "Evolution du FWI et du SSWI sur 10 jours en 2023 - "
        "42.544278, 2.989980",
        fontsize=13,
    )
    ax_fwi.set_xlabel("Date")
    ax_fwi.set_ylabel("FWI", color="#1565c0")
    ax_sswi.set_ylabel("SSWI_10J", color="#6a1b9a")
    ax_fwi.tick_params(axis="y", colors="#1565c0")
    ax_sswi.tick_params(axis="y", colors="#6a1b9a")
    ax_fwi.xaxis.set_major_locator(mdates.MonthLocator())
    ax_fwi.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax_fwi.grid(alpha=0.25)
    ax_fwi.legend(
        [line_fwi, line_sswi, line_event],
        ["FWI", "SSWI_10J", "14 août 2023"],
        loc="upper left",
    )

    fig.tight_layout()
    output_dir = DATA_DIR / "analyse FWI"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "fwi_sswi10_2023_evolution.png"
    fig.savefig(output_path, dpi=170, bbox_inches="tight")
    plt.close(fig)

    fwi_event = fwi_values[fwi_dates.index(EVENT_DATE)]
    sswi_event = sswi_values[sswi_dates.index(EVENT_DATE)]
    print(f"FWI={fwi_event:.3f}, SSWI_10J={sswi_event:.3f}")
    print(output_path)


if __name__ == "__main__":
    main()
