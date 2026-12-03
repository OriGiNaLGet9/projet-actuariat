from .class_weather_day import WeatherDay
from .class_fwi_result import FWIResult
from .FWI_calculator_class import FWICalculator
from dataclasses import asdict
from datetime import datetime
import gzip
from pathlib import Path
from typing import Iterable, TextIO
import csv
import math


def open_weather_csv(path: str | Path) -> TextIO:
    """Open plain-text or gzip-compressed weather CSV data."""
    path = Path(path)
    if path.suffix.lower() == ".gz":
        return gzip.open(path, "rt", newline="", encoding="utf-8-sig")
    return path.open(newline="", encoding="utf-8-sig")


def read_weather_csv(
    path: str,
    lambx: float | None = None,
    lamby: float | None = None,
) -> list[WeatherDay]:
    """
    Read a standard weather CSV or a QUOT SIM2 data file.

    Standard columns are month, day, temperature_c, relative_humidity,
    wind_kmh, and optionally rain_mm.

    QUOT columns are DATE, T, HU, FF, and PRELIQ. By default, values are
    averaged across coordinates by date. When lambx and lamby are provided,
    only that grid cell is used and its daily values are not spatially averaged.
    FF is converted from m/s to km/h; PRELIQ supplies liquid rainfall.
    """
    if (lambx is None) != (lamby is None):
        raise ValueError("lambx and lamby must be provided together")
    if lambx is not None and (not math.isfinite(lambx) or not math.isfinite(lamby)):
        raise ValueError("lambx and lamby must be finite numbers")

    with open_weather_csv(path) as csvfile:
        header = csvfile.readline()
        if not header:
            raise ValueError("The input CSV is empty")
        delimiter = ";" if header.count(";") > header.count(",") else ","
        csvfile.seek(0)
        reader = csv.DictReader(csvfile, delimiter=delimiter)
        columns = set(reader.fieldnames or [])

        if {"DATE", "T", "HU", "FF", "PRELIQ"}.issubset(columns):
            return _read_quot_weather(reader, lambx, lamby)
        if lambx is not None:
            raise ValueError(
                "Grid-cell selection requires a QUOT CSV with LAMBX and LAMBY columns"
            )

        required = {
            "month", "day", "temperature_c",
            "relative_humidity", "wind_kmh",
        }
        missing = required - columns
        if missing:
            raise ValueError(f"Missing CSV columns: {', '.join(sorted(missing))}")

        days: list[WeatherDay] = []
        for row in reader:
            try:
                days.append(
                    WeatherDay(
                        month=int(row["month"]),
                        day=int(row["day"]),
                        temperature_c=float(row["temperature_c"]),
                        relative_humidity=float(row["relative_humidity"]),
                        wind_kmh=float(row["wind_kmh"]),
                        rain_mm=float(row.get("rain_mm") or 0.0),
                    )
                )
            except (TypeError, ValueError) as error:
                raise ValueError(f"Invalid weather data in CSV row: {row}") from error
        return days


def _read_quot_weather(
    reader: csv.DictReader,
    selected_lambx: float | None = None,
    selected_lamby: float | None = None,
) -> list[WeatherDay]:
    fields = ("T", "HU", "FF", "PRELIQ")
    if selected_lambx is not None:
        missing_coordinates = {"LAMBX", "LAMBY"} - set(reader.fieldnames or [])
        if missing_coordinates:
            raise ValueError(
                "Missing QUOT coordinate columns: "
                + ", ".join(sorted(missing_coordinates))
            )

    daily_totals: dict[str, dict[str, list[float]]] = {}
    seen_selected_dates: set[str] = set()

    for line_number, row in enumerate(reader, start=2):
        lambx = lamby = None
        if selected_lambx is not None:
            try:
                lambx = float((row.get("LAMBX") or "").strip())
                lamby = float((row.get("LAMBY") or "").strip())
            except ValueError as error:
                raise ValueError(
                    f"Invalid QUOT coordinates on CSV line {line_number}"
                ) from error
            if lambx != selected_lambx or lamby != selected_lamby:
                continue

        date_text = (row.get("DATE") or "").strip()
        try:
            date = datetime.strptime(date_text, "%Y%m%d").date()
        except ValueError as error:
            raise ValueError(
                f"Invalid QUOT DATE on CSV line {line_number}: {date_text!r}; "
                "expected YYYYMMDD"
            ) from error

        if selected_lambx is not None:
            if date_text in seen_selected_dates:
                raise ValueError(
                    f"Duplicate QUOT record for {date_text} at "
                    f"LAMBX={selected_lambx:g}, LAMBY={selected_lamby:g}"
                )
            seen_selected_dates.add(date_text)

        totals = daily_totals.setdefault(
            date_text, {field: [0.0, 0.0] for field in fields}
        )
        for field in fields:
            text = (row.get(field) or "").strip()
            if not text:
                continue
            try:
                value = float(text)
            except ValueError as error:
                raise ValueError(
                    f"Invalid QUOT value for {field} on CSV line "
                    f"{line_number}: {text!r}"
                ) from error
            totals[field][0] += value
            totals[field][1] += 1

    days: list[WeatherDay] = []
    for date_text in sorted(daily_totals):
        date = datetime.strptime(date_text, "%Y%m%d").date()
        totals = daily_totals[date_text]
        means: dict[str, float] = {}
        for field in fields:
            total, count = totals[field]
            if count == 0:
                raise ValueError(
                    f"QUOT column {field} has no values for date {date_text}"
                )
            means[field] = total / count

        if selected_lambx is not None and days:
            previous_date = datetime.strptime(days[-1].date, "%Y-%m-%d").date()
            if (date - previous_date).days != 1:
                raise ValueError(
                    f"Missing daily QUOT record for the selected grid cell "
                    f"between {previous_date.isoformat()} and {date.isoformat()}"
                )

        days.append(
            WeatherDay(
                month=date.month,
                day=date.day,
                temperature_c=means["T"],
                relative_humidity=means["HU"],
                wind_kmh=means["FF"] * 3.6,
                rain_mm=means["PRELIQ"],
                date=date.isoformat(),
                lambx=selected_lambx,
                lamby=selected_lamby,
            )
        )
    if selected_lambx is not None and not days:
        raise ValueError(
            f"No QUOT records found for LAMBX={selected_lambx:g}, "
            f"LAMBY={selected_lamby:g}"
        )
    return days


def write_results_csv(results: Iterable[FWIResult], path: str) -> None:
    """Write calculated daily results to a CSV file."""
    rows = [asdict(result) for result in results]
    if not rows:
        raise ValueError("There are no results to write")
    with open(path, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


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