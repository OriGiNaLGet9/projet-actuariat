"""Discover, download, and validate annual Météo-France SIM archives."""

from __future__ import annotations

import csv
import gzip
import json
import shutil
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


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
    columns = {
        column.strip()
        for column in next(csv.reader([header], delimiter=delimiter))
    }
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
