"""
Canadian Forest Fire Weather Index (FWI) System — 1984 equations
Python transcription of Program F-32 (Van Wagner & Pickett, 1985).

Weather inputs are metric:
    temperature_c : noon temperature, degrees Celsius
    relative_humidity : noon relative humidity, percent (0–100)
    wind_kmh : noon wind speed, km/h
    rain_mm : 24-hour rainfall, mm

The six daily outputs are FFMC, DMC, DC, ISI, BUI, FWI and DSR.
Moisture codes are carried forward at full Python floating-point precision.
No intermediate rounding is performed.

This module uses only the Python standard library.
"""

from __future__ import annotations
import argparse
from pathlib import Path

from ..calculations.workflow import (
    calculate_from_csv,
    calculate_fwi_for_gps_station,
)
from .summary import parse_reference_date, print_recent_fwi_max


def main() -> None:
    project_dir = Path(__file__).resolve().parents[3]
    output_dir = project_dir / "outputs"
    parser = argparse.ArgumentParser(
        description=(
            "Calculate daily FWI indices from an explicit QUOT SIM2 CSV, "
            "optionally for "
            "one LAMBX/LAMBY grid cell. These are grid coordinates, not "
            "latitude/longitude. GPS coordinates can also be supplied to "
            "select the nearest SAFRAN grid cell."
        )
    )
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Input QUOT SIM2 CSV or gzip-compressed archive",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Output CSV path (defaults to fwi_results[_LAMBX_LAMBY].csv)",
    )
    parser.add_argument(
        "--lambx",
        type=float,
        help="Select the LAMBX grid coordinate representing the station",
    )
    parser.add_argument(
        "--lamby",
        type=float,
        help="Select the LAMBY grid coordinate representing the station",
    )
    parser.add_argument(
        "--latitude",
        type=float,
        help="Station latitude in decimal degrees (use with --longitude)",
    )
    parser.add_argument(
        "--longitude",
        type=float,
        help="Station longitude in decimal degrees (use with --latitude)",
    )
    parser.add_argument(
        "--date",
        type=parse_reference_date,
        help=(
            "Reference date (YYYY-MM-DD); report the maximum FWI over the "
            "seven calendar days before this date"
        ),
    )
    args = parser.parse_args()
    if (args.lambx is None) != (args.lamby is None):
        parser.error("--lambx and --lamby must be supplied together")
    if (args.latitude is None) != (args.longitude is None):
        parser.error("--latitude and --longitude must be supplied together")
    if args.latitude is not None and args.lambx is not None:
        parser.error("Choose either GPS coordinates or LAMBX/LAMBY, not both")

    if args.output:
        output_path = args.output
    elif args.latitude is not None:
        output_path = output_dir / (
            f"fwi_results_gps_{args.latitude:g}_{args.longitude:g}.csv"
        )
    elif args.lambx is None:
        output_path = output_dir / "fwi_results.csv"
    else:
        output_path = output_dir / (
            f"fwi_results_{args.lambx:g}_{args.lamby:g}.csv"
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if args.latitude is not None:
        cell, results = calculate_fwi_for_gps_station(
            latitude=args.latitude,
            longitude=args.longitude,
            input_path=args.input,
            output_path=output_path,
        )
        print(
            f"GPS location mapped to LAMBX={cell.lambx:g}, "
            f"LAMBY={cell.lamby:g} ({cell.distance_km:.2f} km away)"
        )
    else:
        results = calculate_from_csv(
            str(args.input),
            str(output_path),
            lambx=args.lambx,
            lamby=args.lamby,
        )
    try:
        print_recent_fwi_max(results, reference_date=args.date)
    except ValueError as error:
        parser.error(str(error))
    print(f"{len(results)} daily records written to {output_path}")


if __name__ == "__main__":
    main()
