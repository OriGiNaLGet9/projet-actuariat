"""Helpers for finding and inspecting automatically generated FWI runs."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path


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
