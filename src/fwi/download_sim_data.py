"""Download an annual Météo-France SIM archive and calculate one FWI series."""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import shutil
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .csv_utilisation import calculate_from_csv
from .station_fwi import calculate_fwi_for_gps_station


DATASET_API_URL = (
    "https://www.data.gouv.fr/api/1/datasets/6569b27598256cc583c917a7/"
)
REQUIRED_QUOT_COLUMNS = {"DATE", "T", "HU", "FF", "PRELIQ", "LAMBX", "LAMBY"}


def get_annual_resources() -> dict[int, str]:
    request = Request(DATASET_API_URL, headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=30) as response:
            metadata = json.load(response)
    except HTTPError as error:
        raise RuntimeError(
            f"data.gouv.fr returned HTTP {error.code} ({error.reason})"
        ) from error
    except URLError as error:
        raise RuntimeError(f"Could not reach data.gouv.fr: {error.reason}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError("data.gouv.fr returned invalid dataset metadata") from error

    resources: dict[int, str] = {}
    for resource in metadata.get("resources", []):
        title = resource.get("title", "")
        if not title.startswith("QUOT_SIM2_"):
            continue
        year_text = title.removeprefix("QUOT_SIM2_")
        if len(year_text) != 4 or not year_text.isdigit():
            continue
        if str(resource.get("format", "")).lower() != "csv.gz":
            continue
        url = resource.get("url")
        if url:
            resources[int(year_text)] = url

    if not resources:
        raise RuntimeError("No annual QUOT_SIM2 CSV archives were listed by data.gouv.fr")
    return resources


def validate_archive(path: Path) -> None:
    try:
        with gzip.open(path, "rt", newline="", encoding="utf-8-sig") as csvfile:
            header = csvfile.readline()
    except (OSError, EOFError) as error:
        raise ValueError(f"Invalid or incomplete gzip archive: {path}") from error

    if not header:
        raise ValueError(f"The SIM archive is empty: {path}")
    delimiter = ";" if header.count(";") > header.count(",") else ","
    columns = {column.strip() for column in next(csv.reader([header], delimiter=delimiter))}
    missing = REQUIRED_QUOT_COLUMNS - columns
    if missing:
        raise ValueError(
            f"The SIM archive is missing required columns: {', '.join(sorted(missing))}"
        )


def download_archive(url: str, archive_path: Path) -> None:
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    partial_path = archive_path.with_name(archive_path.name + ".part")
    request = Request(url, headers={"Accept": "application/gzip"})
    try:
        with urlopen(request, timeout=120) as response:
            with partial_path.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
        if partial_path.stat().st_size == 0:
            raise ValueError("The SIM archive download was empty")
        validate_archive(partial_path)
        partial_path.replace(archive_path)
    except HTTPError as error:
        raise RuntimeError(
            f"Météo-France returned HTTP {error.code} ({error.reason})"
        ) from error
    except URLError as error:
        raise RuntimeError(f"Could not download the SIM archive: {error.reason}") from error
    finally:
        partial_path.unlink(missing_ok=True)


def prompt_year(available_years: list[int]) -> int:
    if not sys.stdin.isatty():
        raise ValueError("Provide --year when running without an interactive terminal")
    print(
        f"Années disponibles : {min(available_years)}–{max(available_years)} "
        f"({len(available_years)} archives)"
    )
    try:
        return int(input("Année à télécharger : ").strip())
    except ValueError as error:
        raise ValueError("The year must be a four-digit number") from error


def prompt_coordinates() -> tuple[str, tuple[float, float]]:
    if not sys.stdin.isatty():
        raise ValueError(
            "Provide GPS coordinates or --lambx/--lamby without an interactive terminal"
        )
    coordinate_type = input(
        "Type de coordonnées [gps / maille SAFRAN] (gps) : "
    ).strip().lower()
    if not coordinate_type:
        coordinate_type = "gps"
    if coordinate_type in {"gps", "g"}:
        first_label, second_label = "Latitude", "Longitude"
        coordinate_type = "gps"
    elif coordinate_type in {"maille", "safran", "grille", "grid"}:
        first_label, second_label = "LAMBX", "LAMBY"
        coordinate_type = "grid"
    else:
        raise ValueError("Choose 'gps' or 'maille SAFRAN' for the coordinate type")

    try:
        first = float(input(f"{first_label} : ").strip())
        second = float(input(f"{second_label} : ").strip())
    except ValueError as error:
        raise ValueError("Coordinates must be numbers") from error
    if not math.isfinite(first) or not math.isfinite(second):
        raise ValueError("Coordinates must be finite numbers")
    return coordinate_type, (first, second)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Download or reuse a full annual Météo-France SIM archive, select "
            "one SAFRAN grid cell and calculate its FWI."
        )
    )
    parser.add_argument("--year", type=int, help="SIM year (prompted if omitted)")
    parser.add_argument("--latitude", type=float, help="GPS latitude")
    parser.add_argument("--longitude", type=float, help="GPS longitude")
    parser.add_argument("--lambx", type=float, help="SAFRAN grid coordinate LAMBX")
    parser.add_argument("--lamby", type=float, help="SAFRAN grid coordinate LAMBY")
    parser.add_argument(
        "--max-distance-km",
        type=float,
        default=8.0,
        help="Maximum GPS-to-grid distance in km (default: 8)",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Download the archive again even if it is already cached",
    )
    args = parser.parse_args()

    has_gps = args.latitude is not None or args.longitude is not None
    has_grid = args.lambx is not None or args.lamby is not None
    if has_gps and (args.latitude is None or args.longitude is None):
        parser.error("--latitude and --longitude must be supplied together")
    if has_grid and (args.lambx is None or args.lamby is None):
        parser.error("--lambx and --lamby must be supplied together")
    if has_gps and has_grid:
        parser.error("Choose either GPS coordinates or LAMBX/LAMBY")
    if args.max_distance_km <= 0 or not math.isfinite(args.max_distance_km):
        parser.error("--max-distance-km must be a positive finite number")

    try:
        annual_resources = get_annual_resources()
        year = args.year if args.year is not None else prompt_year(
            sorted(annual_resources)
        )
        if year not in annual_resources:
            raise ValueError(
                f"No QUOT_SIM2 archive for {year}. Available years: "
                f"{min(annual_resources)}–{max(annual_resources)}"
            )

        if has_gps:
            coordinate_type = "gps"
            coordinates = (args.latitude, args.longitude)
        elif has_grid:
            coordinate_type = "grid"
            coordinates = (args.lambx, args.lamby)
        else:
            coordinate_type, coordinates = prompt_coordinates()
        first, second = coordinates
        if coordinate_type == "gps":
            if not -90.0 <= first <= 90.0 or not -180.0 <= second <= 180.0:
                raise ValueError("GPS latitude/longitude must be within valid ranges")
        elif not math.isfinite(first) or not math.isfinite(second):
            raise ValueError("SAFRAN grid coordinates must be finite numbers")
    except (RuntimeError, ValueError) as error:
        parser.error(str(error))

    project_root = Path(__file__).resolve().parents[2]
    archive_path = (
        project_root / "data" / "raw" / "meteo_france" / f"QUOT_SIM2_{year}.csv.gz"
    )
    try:
        if archive_path.exists() and not args.refresh:
            validate_archive(archive_path)
            print(f"Archive déjà téléchargée, réutilisation : {archive_path}")
        else:
            print(f"Téléchargement de l’archive annuelle {year}…")
            download_archive(annual_resources[year], archive_path)
            print(f"Archive complète enregistrée : {archive_path}")
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))

    output_dir = project_root / "outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    first, second = coordinates
    try:
        if coordinate_type == "gps":
            output_path = output_dir / (
                f"fwi_{year}_gps_{first:g}_{second:g}.csv"
            )
            cell, results = calculate_fwi_for_gps_station(
                latitude=first,
                longitude=second,
                input_path=archive_path,
                output_path=output_path,
                max_distance_km=args.max_distance_km,
            )
            print(
                f"Position associée à la maille SAFRAN "
                f"LAMBX={cell.lambx:g}, LAMBY={cell.lamby:g} "
                f"({cell.distance_km:.2f} km)"
            )
        else:
            output_path = output_dir / f"fwi_{year}_grid_{first:g}_{second:g}.csv"
            results = calculate_from_csv(
                str(archive_path),
                str(output_path),
                lambx=first,
                lamby=second,
            )
    except (OSError, ValueError) as error:
        parser.error(str(error))

    print(f"{len(results)} jours calculés. Résultats : {output_path}")


if __name__ == "__main__":
    main()
