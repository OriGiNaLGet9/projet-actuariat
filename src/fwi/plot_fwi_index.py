"""Plot one selected index from a calculated FWI results CSV."""

from __future__ import annotations

import argparse
import csv
from datetime import datetime
from pathlib import Path
import sys

import matplotlib.dates as mdates
import matplotlib.pyplot as plt

from .plot_utils import (
    add_plot_date_marker,
    latest_fwi_results,
    parse_plot_date,
    validate_plot_date,
)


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


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Plot an index from the most recent automatic FWI run, or from "
            "an explicitly provided results CSV."
        )
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="FWI results CSV (default: most recent automatic run)",
    )
    parser.add_argument(
        "--index",
        choices=FWI_INDICES,
        help="Index to plot (prompted if omitted)",
    )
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
        help="Year used only when the results CSV has no date column (default: 2000)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="PNG path (default: outputs/<input>_<index>.png)",
    )
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parents[2]
    try:
        input_path = args.input or latest_fwi_results(project_root / "outputs")
    except (FileNotFoundError, OSError) as error:
        parser.error(str(error))
    if args.index is None:
        if not sys.stdin.isatty():
            parser.error("Provide --index when running without an interactive terminal")
        print("Indices disponibles : " + ", ".join(FWI_INDICES))
        args.index = input("Indice à tracer [fwi] : ").strip().lower() or "fwi"
        if args.index not in FWI_INDICES:
            parser.error(f"Unknown index {args.index!r}")

    try:
        dates, values = read_series(input_path, args.index, args.year)
        validate_plot_date(dates, args.mark_date)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(dates, values, color="#1565c0", linewidth=1.5)
    add_plot_date_marker(ax, args.mark_date)
    ax.set_title(f"Évolution de l’indice {args.index.upper()}")
    ax.set_xlabel("Date")
    ax.set_ylabel(args.index.upper())
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(ax.xaxis.get_major_locator()))
    ax.grid(alpha=0.25)
    fig.tight_layout()

    output = args.output or project_root / "outputs" / (
        f"{input_path.stem}_{args.index}.png"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=160, bbox_inches="tight")
    plt.close(fig)
    print(output)


if __name__ == "__main__":
    main()
