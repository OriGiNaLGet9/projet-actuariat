"""
Plot the annual FWI evolution and save one graph per index.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.dates as mdates


INDEX_FIELDS = (
    ("ffmc", "FFMC", "Indice d'humidité des combustibles fins"),
    ("dmc", "DMC", "Indice d'humidité du sol organique superficiel"),
    ("dc", "DC", "Indice de sécheresse"),
    ("isi", "ISI", "Indice de propagation initiale"),
    ("bui", "BUI", "Indice de disponibilité du combustible"),
    ("fwi", "FWI", "Indice forêt-météo"),
    ("dsr", "DSR", "Indice quotidien de sévérité"),
)


def read_results(path: Path) -> tuple[list[datetime], dict[str, list[float]]]:
    values = {field: [] for field, _, _ in INDEX_FIELDS}
    dates: list[datetime] = []

    with path.open(newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            date = datetime.strptime(row["date"], "%Y-%m-%d")
            dates.append(date)
            for field, _, _ in INDEX_FIELDS:
                values[field].append(float(row[field]))

    if not dates:
        raise ValueError(f"No daily records found in {path}")
    return dates, values


def plot_index(
    dates: list[datetime],
    values: list[float],
    field: str,
    label: str,
    description: str,
    event_date: datetime,
    output_path: Path,
) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(dates, values, color="#1565c0", linewidth=1.6, label=label)
    ax.axvline(
        event_date,
        color="#d62728",
        linewidth=2,
        label=event_date.strftime("%-d %B %Y"),
    )
    ax.scatter([event_date], [values[dates.index(event_date)]], color="#d62728", s=35, zorder=4)
    ax.set_title(f"{label} - {description}", fontsize=13)
    ax.set_xlabel("Date")
    ax.set_ylabel(label)
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax.grid(alpha=0.25)
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def plot_combined(
    dates: list[datetime],
    values: dict[str, list[float]],
    event_date: datetime,
    output_path: Path,
    year: int,
) -> None:
    fig, axes = plt.subplots(4, 2, figsize=(15, 16), sharex=True)
    axes_flat = axes.ravel()

    for ax, (field, label, description) in zip(axes_flat, INDEX_FIELDS):
        ax.plot(dates, values[field], color="#1565c0", linewidth=1.3)
        ax.axvline(event_date, color="#d62728", linewidth=1.8)
        ax.scatter(
            [event_date],
            [values[field][dates.index(event_date)]],
            color="#d62728",
            s=24,
            zorder=4,
        )
        ax.set_title(f"{label} - {description}", fontsize=11)
        ax.grid(alpha=0.25)

    axes_flat[-1].remove()
    axes_flat[0].figure.suptitle(
        f"Evolution journaliere des indices FWI en {year}",
        fontsize=16,
        y=0.995,
    )
    for ax in axes_flat[:6]:
        ax.xaxis.set_major_locator(mdates.MonthLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    fig.tight_layout(rect=(0, 0, 1, 0.985))
    fig.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    project_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input",
        type=Path,
        default=project_dir
        / "Bases_de_données"
        / "fwi_results_gps_42.5443_2.98998.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=project_dir / "Bases_de_données" / "fwi_plots",
    )
    parser.add_argument("--event-date", default="2023-08-14")
    parser.add_argument("--year", type=int, default=2023)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    dates, values = read_results(args.input)
    event_date = datetime.strptime(args.event_date, "%Y-%m-%d")
    if event_date not in dates:
        raise ValueError(
            f"{event_date.strftime('%d/%m/%Y')} est absent des résultats calculés"
        )

    for field, label, description in INDEX_FIELDS:
        plot_index(
            dates,
            values[field],
            field,
            label,
            description,
            event_date,
            args.output_dir / f"{field.lower()}_{args.year}_evolution.png",
        )

    plot_combined(
        dates,
        values,
        event_date,
        args.output_dir / f"fwi_{args.year}_indices_combined.png",
        args.year,
    )
    print(f"7 graphiques individuels + 1 vue combinee ecrits dans {args.output_dir}")


if __name__ == "__main__":
    main()
