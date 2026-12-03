"""CLI for plotting one variable from raw weather data."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from ..plotting.utils import (
    latest_fwi_results,
    parse_plot_date,
    read_fwi_run_context,
    validate_plot_date,
)
from ..plotting.weather import (
    available_fields,
    read_series,
    save_weather_plot,
)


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
    parser.add_argument(
        "--field",
        help="CSV column to plot, e.g. T or HU (prompted if omitted)",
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

    project_root = Path(__file__).resolve().parents[3]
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
            project_root
            / "data"
            / "raw"
            / "meteo_france"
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

    source_stem = run_results_path.stem if run_results_path else input_path.stem
    output = args.output or project_root / "outputs" / (
        f"weather_{source_stem}_{args.field}.png"
    )
    save_weather_plot(dates, values, args.field, output, args.mark_date)
    print(output)


if __name__ == "__main__":
    main()
