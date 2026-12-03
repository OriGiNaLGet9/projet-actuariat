"""Coordinate weather-data parsing, daily FWI calculation, and result writing."""

from pathlib import Path

from ..ingestion.safran import SafranGridCell, find_nearest_safran_cell
from ..ingestion.weather_csv import read_weather_csv, write_results_csv
from ..models.fwi_result import FWIResult
from .calculator import FWICalculator


def calculate_from_csv(
    input_path: str,
    output_path: str,
    initial_ffmc: float = 85.0,
    initial_dmc: float = 6.0,
    initial_dc: float = 15.0,
    lambx: float | None = None,
    lamby: float | None = None,
) -> list[FWIResult]:
    """Read weather data, optionally select one grid cell, calculate FWI, write CSV."""
    weather = read_weather_csv(input_path, lambx=lambx, lamby=lamby)
    calculator = FWICalculator(initial_ffmc, initial_dmc, initial_dc)
    results = calculator.calculate_season(weather)
    write_results_csv(results, output_path)
    return results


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
