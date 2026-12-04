"""Console summaries for FWI calculation commands."""

import argparse
from datetime import date, timedelta
from typing import Sequence

from ..models.fwi_result import FWIResult


def parse_reference_date(value: str) -> date:
    """Parse a reference date in YYYY-MM-DD format for CLI arguments."""
    try:
        parsed_date = date.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            f"Invalid date {value!r}; expected YYYY-MM-DD"
        ) from error
    if parsed_date.isoformat() != value:
        raise argparse.ArgumentTypeError(
            f"Invalid date {value!r}; expected YYYY-MM-DD"
        )
    return parsed_date


def print_recent_fwi_max(
    results: Sequence[FWIResult],
    reference_date: date | None = None,
) -> None:
    """Print the maximum FWI for seven days ending at the latest date or reference date."""
    if not results:
        raise ValueError("Cannot summarize an empty FWI result series")

    dated_results = [
        (date.fromisoformat(result.date), result)
        for result in results
        if result.date is not None
    ]
    if dated_results and len(dated_results) != len(results):
        raise ValueError("FWI results must either all have dates or none have dates")

    if reference_date is not None and not dated_results:
        raise ValueError(
            "A reference date requires dated FWI results; this input has no dates"
        )

    if dated_results:
        end_date = (
            reference_date - timedelta(days=1)
            if reference_date is not None
            else max(result_date for result_date, _ in dated_results)
        )
        first_date = end_date - timedelta(days=6)
        window = [
            (result_date, result)
            for result_date, result in dated_results
            if first_date <= result_date <= end_date
        ]
        if not window:
            raise ValueError(
                f"No FWI records found from {first_date.isoformat()} "
                f"to {end_date.isoformat()}"
            )
        maximum_date, maximum_result = max(window, key=lambda item: item[1].fwi)
        print(
            f"FWI maximum du {first_date.isoformat()} au {end_date.isoformat()} "
            f"({len(window)} jour(s) avec données) : "
            f"{maximum_result.fwi:.2f} le {maximum_date.isoformat()}"
        )
        return

    window_results = results[-7:]
    maximum_result = max(window_results, key=lambda result: result.fwi)
    print(
        f"FWI maximum sur les {len(window_results)} derniers jours calculés : "
        f"{maximum_result.fwi:.2f}"
    )
