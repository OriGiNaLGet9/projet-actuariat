"""Plot one numeric variable from a raw weather CSV."""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import sys

import matplotlib.dates as mdates
import matplotlib.pyplot as plt

from .csv_utilisation import open_weather_csv
from .plot_utils import (
    add_plot_date_marker,
    latest_fwi_results,
    parse_plot_date,
    read_fwi_run_context,
    validate_plot_date,
)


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


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Plot a raw weather variable from the most recent automatic FWI run, "
            "or from an explicitly provided weather CSV."
        )
    )
    parser.add_argument("--input", type=Path, help="Optional weather CSV or gzip archive")
    parser.add_argument(
        "--fwi-results",
        type=Path,
        help="FWI result used to identify the year and grid cell (default: latest run)",
    )
    parser.add_argument("--field", help="CSV column to plot, e.g. T or HU (prompted if omitted)")
    parser.add_argument(
        "--mark-date",
        type=parse_plot_date,
        metavar="YYYY-MM-DD",
        help="Draw a red vertical line on this date",
    )
    parser.add_argument(
        "--year",
        type=int,
        default=2000,
        help="Year used only when the CSV has month/day instead of DATE (default: 2000)",
    )
    parser.add_argument("--lambx", type=float, help="Override the run's grid-cell LAMBX")
    parser.add_argument("--lamby", type=float, help="Override the run's grid-cell LAMBY")
    parser.add_argument(
        "--output",
        type=Path,
        help="PNG path (default: outputs/weather_<latest-run>_<field>.png)",
    )
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parents[2]
    run_context = None
    run_results_path = None
    if args.input is None or args.fwi_results is not None:
        try:
            run_results_path = args.fwi_results or latest_fwi_results(
                project_root / "outputs"
            )
            run_context = read_fwi_run_context(run_results_path)
        except (FileNotFoundError, OSError, ValueError) as error:
            parser.error(str(error))

    if args.input is None:
        if run_context is None:
            parser.error("Could not determine the latest automatic FWI run")
        year, run_lambx, run_lamby = run_context
        args.input = (
            project_root / "data" / "raw" / "meteo_france"
            / f"QUOT_SIM2_{year}.csv.gz"
        )
        if args.lambx is None and args.lamby is None:
            args.lambx, args.lamby = run_lambx, run_lamby
        args.year = year
    input_path = args.input
    if input_path is None:
        parser.error("A weather input CSV is required")

    if (args.lambx is None) != (args.lamby is None):
        parser.error("--lambx and --lamby must be supplied together")
    if args.field is None:
        if not sys.stdin.isatty():
            parser.error("Provide --field when running without an interactive terminal")
        try:
            fields = available_fields(input_path)
        except (OSError, ValueError) as error:
            parser.error(str(error))
        default_field = "T" if "T" in fields else (
            "temperature_c" if "temperature_c" in fields else fields[0]
        )
        print("Colonnes disponibles : " + ", ".join(fields))
        args.field = input(f"Colonne à tracer [{default_field}] : ").strip() or default_field

    try:
        dates, values = read_series(
            input_path,
            args.field,
            args.year,
            args.lambx,
            args.lamby,
        )
        validate_plot_date(dates, args.mark_date)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(dates, values, color="#1565c0", linewidth=1.5)
    add_plot_date_marker(ax, args.mark_date)
    ax.set_title(f"Évolution de {args.field} — données brutes")
    ax.set_xlabel("Date")
    ax.set_ylabel(f"{args.field} (unité du fichier source)")
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(ax.xaxis.get_major_locator()))
    ax.grid(alpha=0.25)
    fig.tight_layout()

    source_stem = run_results_path.stem if run_results_path else input_path.stem
    output = args.output or project_root / "outputs" / (
        f"weather_{source_stem}_{args.field}.png"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=160, bbox_inches="tight")
    plt.close(fig)
    print(output)


if __name__ == "__main__":
    main()
