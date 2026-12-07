"""CLI for plotting one index from calculated FWI results."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from ..plotting.index import (
    FWI_INDICES,
    read_series,
    save_index_plot,
    value_percentile_for_date,
)
from ..plotting.utils import (
    latest_fwi_results,
    parse_plot_date,
    validate_plot_date,
)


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

    project_root = Path(__file__).resolve().parents[3]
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
        date_value_percentile = (
            value_percentile_for_date(dates, values, args.mark_date)
            if args.mark_date is not None
            else None
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))

    output = args.output or project_root / "outputs" / (
        f"{input_path.stem}_{args.index}.png"
    )
    save_index_plot(
        dates,
        values,
        args.index,
        output,
        args.mark_date,
        date_value_percentile[1] if date_value_percentile is not None else None,
    )
    print(output)
    if date_value_percentile is not None:
        value, percentile = date_value_percentile
        print(
            f"{args.index.upper()} du {args.mark_date:%Y-%m-%d} : {value:g}, "
            f"percentile empirique {percentile} % "
            f"(sur {len(values)} jours calculés)"
        )


if __name__ == "__main__":
    main()
