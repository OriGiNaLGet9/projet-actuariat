"""Helpers for finding and inspecting automatically generated FWI runs."""

from __future__ import annotations

import argparse
import csv
from datetime import datetime
from pathlib import Path


def parse_plot_date(value: str) -> datetime:
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d")
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            f"Invalid date {value!r}; expected YYYY-MM-DD"
        ) from error
    if parsed.strftime("%Y-%m-%d") != value:
        raise argparse.ArgumentTypeError(
            f"Invalid date {value!r}; expected YYYY-MM-DD"
        )
    return parsed


def validate_plot_date(dates: list[datetime], marker_date: datetime | None) -> None:
    if marker_date is None:
        return
    if not dates[0].date() <= marker_date.date() <= dates[-1].date():
        raise ValueError(
            f"Marker date {marker_date:%Y-%m-%d} is outside the plotted date range "
            f"({dates[0]:%Y-%m-%d} to {dates[-1]:%Y-%m-%d})"
        )


def add_plot_date_marker(
    ax,
    marker_date: datetime | None,
    percentile: int | None = None,
) -> None:
    if marker_date is None:
        return
    label = f"Date repère : {marker_date:%Y-%m-%d}"
    if percentile is not None:
        label += f" — percentile : {percentile} %"
    ax.axvline(
        marker_date,
        color="red",
        linestyle="--",
        linewidth=1.5,
        label=label,
    )
    ax.legend()


def latest_fwi_results(output_dir: Path) -> Path:
    candidates = [
        path
        for pattern in (
            "fwi_[0-9][0-9][0-9][0-9]_gps_*.csv",
            "fwi_[0-9][0-9][0-9][0-9]_grid_*.csv",
        )
        for path in output_dir.glob(pattern)
    ]
    if not candidates:
        raise FileNotFoundError(
            "No automatic FWI results found. Run `fwi-run-sim` first."
        )
    return max(candidates, key=lambda path: path.stat().st_mtime)


def read_fwi_run_context(path: Path) -> tuple[int, float, float]:
    with path.open(newline="", encoding="utf-8-sig") as csvfile:
        row = next(csv.DictReader(csvfile), None)
    if row is None:
        raise ValueError(f"No calculated records found in {path}")

    try:
        date = datetime.strptime(row["date"], "%Y-%m-%d")
        lambx = float(row["lambx"])
        lamby = float(row["lamby"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(
            f"{path} does not contain a dated SAFRAN FWI run"
        ) from error
    return date.year, lambx, lamby
