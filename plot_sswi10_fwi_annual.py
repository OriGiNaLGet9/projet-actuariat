"""
Plot annual FWI and SSWI_10J evolution for one SAFRAN grid cell.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt


def read_fwi(path: Path) -> tuple[list[datetime], list[float]]:
    dates = []
    values = []
    with path.open(newline="", encoding="utf-8") as csvfile:
        for row in csv.DictReader(csvfile):
            dates.append(datetime.strptime(row["date"], "%Y-%m-%d"))
            values.append(float(row["fwi"]))
    return dates, values


def read_sswi(path: Path, lambx: float, lamby: float) -> tuple[list[datetime], list[float]]:
    dates = []
    values = []
    with path.open(newline="", encoding="utf-8-sig") as csvfile:
        reader = csv.DictReader(csvfile, delimiter=";")
        for row in reader:
            if float(row["LAMBX"]) != lambx or float(row["LAMBY"]) != lamby:
                continue
            dates.append(datetime.strptime(row["DATE"], "%Y%m%d"))
            values.append(float(row["SSWI_10J"]))
    return dates, values


def main() -> None:
    project_dir = Path(__file__).resolve().parent
    data_dir = project_dir / "Bases_de_données"
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--lambx", type=float, required=True)
    parser.add_argument("--lamby", type=float, required=True)
    parser.add_argument("--event-date", required=True)
    parser.add_argument("--latitude", type=float, required=True)
    parser.add_argument("--longitude", type=float, required=True)
    args = parser.parse_args()

    fwi_path = data_dir / f"fwi_results_gps_{args.latitude:g}_{args.longitude:g}.csv"
    weather_path = data_dir / f"QUOT_SIM2_{args.year}.csv"
    event_date = datetime.strptime(args.event_date, "%Y-%m-%d")

    fwi_dates, fwi_values = read_fwi(fwi_path)
    sswi_dates, sswi_values = read_sswi(weather_path, args.lambx, args.lamby)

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
        event_date,
        color="#d62728",
        linewidth=2,
        label=event_date.strftime("%-d %B %Y"),
    )
    ax_fwi.scatter(
        [event_date],
        [fwi_values[fwi_dates.index(event_date)]],
        color="#d62728",
        s=36,
        zorder=5,
    )
    ax_sswi.scatter(
        [event_date],
        [sswi_values[sswi_dates.index(event_date)]],
        color="#d62728",
        s=36,
        zorder=5,
    )

    ax_fwi.set_title(
        f"Evolution du FWI et du SSWI sur 10 jours en {args.year} - "
        f"{args.latitude}, {args.longitude}",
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
        ["FWI", "SSWI_10J", event_date.strftime("%-d %B %Y")],
        loc="upper left",
    )

    fig.tight_layout()
    output_dir = data_dir / f"fwi_{args.year}_plots"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"fwi_sswi10_{args.year}_evolution.png"
    fig.savefig(output_path, dpi=170, bbox_inches="tight")
    plt.close(fig)

    print(
        f"FWI={fwi_values[fwi_dates.index(event_date)]:.3f}, "
        f"SSWI_10J={sswi_values[sswi_dates.index(event_date)]:.3f}"
    )
    print(output_path)


if __name__ == "__main__":
    main()
