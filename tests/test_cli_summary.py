import contextlib
import io
import unittest
from argparse import ArgumentTypeError

from fwi.cli.summary import print_recent_fwi_max
from fwi.cli.summary import parse_reference_date
from fwi.models.fwi_result import FWIResult


def make_result(fwi: float, date: str | None = None) -> FWIResult:
    return FWIResult(
        month=1,
        day=1,
        temperature_c=10.0,
        relative_humidity=50.0,
        wind_kmh=5.0,
        rain_mm=0.0,
        ffmc=80.0,
        dmc=6.0,
        dc=15.0,
        isi=1.0,
        bui=1.0,
        fwi=fwi,
        dsr=0.1,
        date=date,
    )


class RecentFWISummaryTests(unittest.TestCase):
    def test_uses_the_latest_seven_calendar_days(self) -> None:
        results = [
            make_result(99.0, "2025-01-01"),
            make_result(10.0, "2025-01-02"),
            make_result(20.0, "2025-01-03"),
            make_result(30.0, "2025-01-04"),
            make_result(40.0, "2025-01-05"),
            make_result(50.0, "2025-01-06"),
            make_result(60.0, "2025-01-07"),
            make_result(70.0, "2025-01-08"),
        ]
        output = io.StringIO()

        with contextlib.redirect_stdout(output):
            print_recent_fwi_max(results)

        self.assertIn("du 2025-01-02 au 2025-01-08", output.getvalue())
        self.assertIn("70.00 le 2025-01-08", output.getvalue())
        self.assertNotIn("99.00", output.getvalue())

    def test_uses_the_last_seven_results_when_dates_are_unavailable(self) -> None:
        results = [make_result(float(value)) for value in range(1, 10)]
        output = io.StringIO()

        with contextlib.redirect_stdout(output):
            print_recent_fwi_max(results)

        self.assertIn("sur les 7 derniers jours calculés", output.getvalue())
        self.assertIn("9.00", output.getvalue())
        self.assertNotIn("1.00", output.getvalue())

    def test_reference_date_uses_the_seven_preceding_calendar_days(self) -> None:
        results = [
            make_result(99.0, "2025-01-01"),
            make_result(10.0, "2025-01-02"),
            make_result(20.0, "2025-01-03"),
            make_result(30.0, "2025-01-04"),
            make_result(40.0, "2025-01-05"),
            make_result(50.0, "2025-01-06"),
            make_result(60.0, "2025-01-07"),
            make_result(70.0, "2025-01-08"),
            make_result(999.0, "2025-01-09"),
        ]
        output = io.StringIO()

        with contextlib.redirect_stdout(output):
            print_recent_fwi_max(
                results,
                reference_date=parse_reference_date("2025-01-09"),
            )

        self.assertIn("du 2025-01-02 au 2025-01-08", output.getvalue())
        self.assertIn("70.00 le 2025-01-08", output.getvalue())
        self.assertNotIn("999.00", output.getvalue())
        self.assertNotIn("99.00", output.getvalue())

    def test_reference_date_requires_dated_results(self) -> None:
        with self.assertRaisesRegex(ValueError, "requires dated FWI results"):
            print_recent_fwi_max(
                [make_result(10.0)],
                reference_date=parse_reference_date("2025-01-09"),
            )

    def test_reference_date_parser_requires_iso_format(self) -> None:
        with self.assertRaisesRegex(ArgumentTypeError, "expected YYYY-MM-DD"):
            parse_reference_date("2025-1-9")


if __name__ == "__main__":
    unittest.main()
