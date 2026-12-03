"""Read and render a time series from raw weather data."""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt

from ..ingestion.weather_csv import open_weather_csv
from .utils import add_plot_date_marker


def parse_date(row: dict[str, str], year: int, line_number: int) -> datetime:
    if row.get("DATE"):
        value = row["DATE"].strip()
        for date_format in ("%Y%m%d", "%Y-%m-%d"):
            try:
                return datetime.strptime(value, date_format)
            except ValueError:
                continue
        raise ValueError(
            f"Invalid DATE on CSV line {line_number}: {value!r}; "
            "expected YYYYMMDD or YYYY-MM-DD"
        )
    try:
        return datetime(year, int(row["month"]), int(row["day"]))
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(
            f"Invalid date on CSV line {line_number}; expected DATE or month/day columns"
        ) from error


def read_series(
    path: Path,
    field: str,
    year: int,
    lambx: float | None,
    lamby: float | None,
) -> tuple[list[datetime], list[float]]:
    if (lambx is None) != (lamby is None):
        raise ValueError("--lambx and --lamby must be supplied together")

    with open_weather_csv(path) as csvfile:
        header = csvfile.readline()
        if not header:
            raise ValueError(f"The input CSV is empty: {path}")
        delimiter = ";" if header.count(";") > header.count(",") else ","
        csvfile.seek(0)
        reader = csv.DictReader(csvfile, delimiter=delimiter)
        columns = set(reader.fieldnames or [])
        if field not in columns:
            raise ValueError(
                f"Column {field!r} not found. Available columns: "
                + ", ".join(sorted(columns))
            )
        if lambx is not None and not {"LAMBX", "LAMBY"}.issubset(columns):
            raise ValueError("Grid selection requires LAMBX and LAMBY columns")
        if "DATE" not in columns and not {"month", "day"}.issubset(columns):
            raise ValueError("The CSV must contain DATE or both month and day columns")

        grouped: dict[datetime, list[float]] = defaultdict(list)
        for line_number, row in enumerate(reader, start=2):
            if lambx is not None:
                try:
                    row_lambx = float(row["LAMBX"])
                    row_lamby = float(row["LAMBY"])
                except (TypeError, ValueError) as error:
                    raise ValueError(
                        f"Invalid grid coordinates on CSV line {line_number}"
                    ) from error
                if row_lambx != lambx or row_lamby != lamby:
                    continue

            value_text = (row.get(field) or "").strip()
            if not value_text:
                continue
            try:
                value = float(value_text)
            except ValueError as error:
                raise ValueError(
                    f"Invalid numeric value for {field} on CSV line {line_number}: "
                    f"{value_text!r}"
                ) from error
            date = parse_date(row, year, line_number)
            grouped[date].append(value)

    if not grouped:
        raise ValueError(f"No data found for column {field!r} in {path}")
    dates = sorted(grouped)
    values = [sum(grouped[date]) / len(grouped[date]) for date in dates]
    return dates, values


def available_fields(path: Path) -> list[str]:
    with open_weather_csv(path) as csvfile:
        header = csvfile.readline()
    if not header:
        raise ValueError(f"The input CSV is empty: {path}")
    delimiter = ";" if header.count(";") > header.count(",") else ","
    fields = next(csv.reader([header], delimiter=delimiter))
    available = [
        field for field in fields if field not in {"DATE", "LAMBX", "LAMBY"}
    ]
    if not available:
        raise ValueError(f"No weather columns found in {path}")
    return available


def save_weather_plot(
    dates: list[datetime],
    values: list[float],
    field: str,
    output: Path,
    marker_date: datetime | None = None,
) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(dates, values, color="#1565c0", linewidth=1.5)
    add_plot_date_marker(ax, marker_date)
    ax.set_title(f"Évolution de {field} — données brutes")
    ax.set_xlabel("Date")
    ax.set_ylabel(f"{field} (unité du fichier source)")
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    ax.xaxis.set_major_formatter(
        mdates.ConciseDateFormatter(ax.xaxis.get_major_locator())
    )
    ax.grid(alpha=0.25)
    fig.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=160, bbox_inches="tight")
    plt.close(fig)
