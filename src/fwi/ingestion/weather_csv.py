from ..models.weather_day import WeatherDay
from ..models.fwi_result import FWIResult
from dataclasses import asdict
from datetime import datetime
import gzip
from pathlib import Path
from typing import Iterable, TextIO
import csv
import math

QUOT_WEATHER_FIELDS = ("T", "HU", "FF", "PRELIQ")


def open_weather_csv(path: str | Path) -> TextIO:
    """Open a plain-text or gzip-compressed QUOT SIM2 CSV."""
    path = Path(path)
    if path.suffix.lower() == ".gz":
        return gzip.open(path, "rt", newline="", encoding="utf-8-sig")
    return path.open(newline="", encoding="utf-8-sig")


def read_weather_csv(
    path: str,
    lambx: float | None = None,
    lamby: float | None = None,
) -> list[WeatherDay]:
    """Read QUOT SIM2 weather data and optionally select one grid cell."""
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
        missing = {"DATE", *QUOT_WEATHER_FIELDS} - columns
        if missing:
            raise ValueError(
                "Expected a QUOT SIM2 CSV; missing columns: "
                + ", ".join(sorted(missing))
            )
        return _read_quot_weather(reader, lambx, lamby)


def _read_quot_weather(
    reader: csv.DictReader,
    selected_lambx: float | None = None,
    selected_lamby: float | None = None,
) -> list[WeatherDay]:
    fields = QUOT_WEATHER_FIELDS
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

