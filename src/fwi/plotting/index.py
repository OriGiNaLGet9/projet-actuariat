"""Read and render a time series from calculated FWI results."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt

from .utils import add_plot_date_marker


FWI_INDICES = ("ffmc", "dmc", "dc", "isi", "bui", "fwi", "dsr")


def read_series(
    path: Path,
    index: str,
    year: int,
) -> tuple[list[datetime], list[float]]:
    with path.open(newline="", encoding="utf-8-sig") as csvfile:
        reader = csv.DictReader(csvfile)
        columns = set(reader.fieldnames or [])
        if index not in columns:
            raise ValueError(
                f"Index {index!r} not found in {path}. "
                f"Available FWI indices: {', '.join(FWI_INDICES)}"
            )

        records: list[tuple[datetime, float]] = []
        for line_number, row in enumerate(reader, start=2):
            date_text = (row.get("date") or "").strip()
            try:
                if date_text:
                    date = datetime.strptime(date_text, "%Y-%m-%d")
                else:
                    date = datetime(year, int(row["month"]), int(row["day"]))
                value = float(row[index])
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError(
                    f"Invalid date or value for {index} on CSV line {line_number}"
                ) from error
            records.append((date, value))

    if not records:
        raise ValueError(f"No daily records found in {path}")
    records.sort(key=lambda record: record[0])
    dates, values = zip(*records)
    return list(dates), list(values)


def save_index_plot(
    dates: list[datetime],
    values: list[float],
    index: str,
    output: Path,
    marker_date: datetime | None = None,
) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(dates, values, color="#1565c0", linewidth=1.5)
    add_plot_date_marker(ax, marker_date)
    ax.set_title(f"Évolution de l’indice {index.upper()}")
    ax.set_xlabel("Date")
    ax.set_ylabel(index.upper())
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    ax.xaxis.set_major_formatter(
        mdates.ConciseDateFormatter(ax.xaxis.get_major_locator())
    )
    ax.grid(alpha=0.25)
    fig.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=160, bbox_inches="tight")
    plt.close(fig)
