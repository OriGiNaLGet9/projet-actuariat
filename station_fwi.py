"""Find the nearest SAFRAN grid cell to a GPS location and calculate its FWI."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path

from class_fwi_result import FWIResult
from csv_utilisation import calculate_from_csv

try:
    from pyproj import Transformer
except ImportError as error:
    raise ImportError(
        "GPS-to-grid conversion requires pyproj. Install it with "
        "'python3 -m pip install -r requirements.txt'."
    ) from error


# SAFRAN Lambert II extended coordinates are stored in hectometers in this CSV.
_GRID_CRS = "EPSG:27572"
_METERS_PER_GRID_UNIT = 100.0
_GPS_TO_GRID = Transformer.from_crs("EPSG:4326", _GRID_CRS, always_xy=True)


@dataclass(frozen=True)
class SafranGridCell:
    lambx: float
    lamby: float
    distance_km: float


def find_nearest_safran_cell(
    latitude: float,
    longitude: float,
    csv_path: str | Path,
    max_distance_km: float | None = 8.0,
) -> SafranGridCell:
    """Return the closest grid cell present in a QUOT CSV for GPS coordinates.

    The CSV's LAMBX/LAMBY values are interpreted as Lambert II extended
    coordinates (EPSG:27572) in hectometers. The default distance limit avoids
    silently assigning locations outside the available grid.
    """
    if not math.isfinite(latitude) or not -90.0 <= latitude <= 90.0:
        raise ValueError(f"latitude must be between -90 and 90; got {latitude}")
    if not math.isfinite(longitude) or not -180.0 <= longitude <= 180.0:
        raise ValueError(f"longitude must be between -180 and 180; got {longitude}")
    if max_distance_km is not None and (
        not math.isfinite(max_distance_km) or max_distance_km <= 0.0
    ):
        raise ValueError("max_distance_km must be a positive finite number or None")

    target_x, target_y = _GPS_TO_GRID.transform(longitude, latitude, errcheck=True)
    if not math.isfinite(target_x) or not math.isfinite(target_y):
        raise ValueError("GPS coordinates could not be transformed to the SAFRAN grid")

    path = Path(csv_path)
    with path.open(newline="", encoding="utf-8-sig") as csvfile:
        header = csvfile.readline()
        if not header:
            raise ValueError(f"The input CSV is empty: {path}")
        delimiter = ";" if header.count(";") > header.count(",") else ","
        csvfile.seek(0)
        reader = csv.DictReader(csvfile, delimiter=delimiter)
        missing = {"LAMBX", "LAMBY"} - set(reader.fieldnames or [])
        if missing:
            raise ValueError(
                "Missing QUOT coordinate columns: " + ", ".join(sorted(missing))
            )

        cells: set[tuple[float, float]] = set()
        for line_number, row in enumerate(reader, start=2):
            try:
                cells.add(
                    (
                        float((row.get("LAMBX") or "").strip()),
                        float((row.get("LAMBY") or "").strip()),
                    )
                )
            except ValueError as error:
                raise ValueError(
                    f"Invalid QUOT coordinates on CSV line {line_number}"
                ) from error

    if not cells:
        raise ValueError(f"No grid cells found in {path}")

    lambx, lamby = min(
        cells,
        key=lambda cell: (
            (cell[0] * _METERS_PER_GRID_UNIT - target_x) ** 2
            + (cell[1] * _METERS_PER_GRID_UNIT - target_y) ** 2
        ),
    )
    distance_km = math.hypot(
        lambx * _METERS_PER_GRID_UNIT - target_x,
        lamby * _METERS_PER_GRID_UNIT - target_y,
    ) / 1000.0

    if max_distance_km is not None and distance_km > max_distance_km:
        raise ValueError(
            f"The nearest SAFRAN cell is {distance_km:.2f} km away, exceeding "
            f"the limit of {max_distance_km:.2f} km. Check the GPS coordinates "
            "and the grid coverage, or set max_distance_km=None to disable "
            "this check."
        )

    return SafranGridCell(lambx, lamby, distance_km)


def calculate_fwi_for_gps_station(
    latitude: float,
    longitude: float,
    input_path: str | Path,
    output_path: str | Path,
    max_distance_km: float | None = 8.0,
    initial_ffmc: float = 85.0,
    initial_dmc: float = 6.0,
    initial_dc: float = 15.0,
) -> tuple[SafranGridCell, list[FWIResult]]:
    """Find a GPS location's SAFRAN cell and calculate its daily FWI series."""
    cell = find_nearest_safran_cell(
        latitude,
        longitude,
        input_path,
        max_distance_km=max_distance_km,
    )
    results = calculate_from_csv(
        str(input_path),
        str(output_path),
        initial_ffmc=initial_ffmc,
        initial_dmc=initial_dmc,
        initial_dc=initial_dc,
        lambx=cell.lambx,
        lamby=cell.lamby,
    )
    return cell, results
