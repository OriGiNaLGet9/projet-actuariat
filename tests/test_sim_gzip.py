import csv
import gzip
import tempfile
import unittest
from argparse import ArgumentTypeError
from io import BytesIO, StringIO
from pathlib import Path
from unittest.mock import patch

from pyproj import Transformer

from fwi.calculations.workflow import (
    calculate_from_csv,
    calculate_fwi_for_gps_station,
)
from fwi.ingestion.weather_csv import read_weather_csv
from fwi.cli.run_sim import prompt_coordinates, prompt_year
from fwi.ingestion.sim_archive import (
    download_archive,
    validate_archive,
)
from fwi.plotting.utils import latest_fwi_results, read_fwi_run_context
from fwi.plotting.utils import (
    add_plot_date_marker,
    parse_plot_date,
    validate_plot_date,
)
from fwi.plotting.index import value_percentile_for_date
from fwi.plotting.index import save_index_plot
from fwi.plotting.weather import read_series as read_weather_plot_series
from fwi.ingestion.safran import find_nearest_safran_cell
from matplotlib.figure import Figure
from fwi.cli.plot_index import main as plot_index_main


SAMPLE_CSV = (
    "LAMBX;LAMBY;DATE;T;HU;FF;PRELIQ\n"
    "6280;17850;20250101;15.0;40.0;2.0;0.0\n"
    "6280;17850;20250102;16.0;35.0;3.0;1.0\n"
    "6000;24010;20250101;10.0;70.0;1.0;0.0\n"
    "6000;24010;20250102;11.0;65.0;2.0;0.0\n"
).encode("utf-8")


class InteractiveInput(StringIO):
    def isatty(self) -> bool:
        return True


class CompressedSimTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.directory = Path(self.temp_dir.name)
        self.archive_path = self.directory / "QUOT_SIM2_2025.csv.gz"
        self.archive_path.write_bytes(gzip.compress(SAMPLE_CSV))

    def test_reads_only_the_requested_grid_cell_from_gzip(self) -> None:
        days = read_weather_csv(
            str(self.archive_path),
            lambx=6280.0,
            lamby=17850.0,
        )

        self.assertEqual([day.date for day in days], ["2025-01-01", "2025-01-02"])
        self.assertEqual([day.temperature_c for day in days], [15.0, 16.0])
        self.assertAlmostEqual(days[0].wind_kmh, 7.2)
        self.assertAlmostEqual(days[1].wind_kmh, 10.8)

    def test_weather_plot_reads_selected_cell_from_gzip(self) -> None:
        dates, values = read_weather_plot_series(
            self.archive_path,
            "T",
            6280.0,
            17850.0,
        )

        self.assertEqual([date.strftime("%Y-%m-%d") for date in dates], [
            "2025-01-01",
            "2025-01-02",
        ])
        self.assertEqual(values, [15.0, 16.0])

    def test_rejects_non_quot_weather_csv(self) -> None:
        standard_csv = self.directory / "weather.csv"
        standard_csv.write_text(
            "month,day,temperature_c,relative_humidity,wind_kmh\n"
            "1,1,15,40,2\n",
            encoding="utf-8",
        )

        with self.assertRaisesRegex(ValueError, "Expected a QUOT SIM2 CSV"):
            read_weather_csv(str(standard_csv))
        with self.assertRaisesRegex(ValueError, "Expected a QUOT SIM2 CSV"):
            read_weather_plot_series(standard_csv, "T", None, None)

    def test_finds_nearest_cell_in_gzip_archive(self) -> None:
        grid_to_gps = Transformer.from_crs("EPSG:27572", "EPSG:4326", always_xy=True)
        longitude, latitude = grid_to_gps.transform(6280 * 100, 17850 * 100)

        cell = find_nearest_safran_cell(
            latitude,
            longitude,
            self.archive_path,
        )

        self.assertEqual((cell.lambx, cell.lamby), (6280.0, 17850.0))

    def test_calculates_from_gzip_and_preserves_dates(self) -> None:
        output_path = self.directory / "fwi_results.csv"
        results = calculate_from_csv(
            str(self.archive_path),
            str(output_path),
            lambx=6280.0,
            lamby=17850.0,
        )

        self.assertEqual(len(results), 2)
        with output_path.open(newline="", encoding="utf-8") as csvfile:
            rows = list(csv.DictReader(csvfile))
        self.assertEqual([row["date"] for row in rows], ["2025-01-01", "2025-01-02"])

    def test_calculates_fwi_for_the_nearest_gps_grid_cell(self) -> None:
        grid_to_gps = Transformer.from_crs("EPSG:27572", "EPSG:4326", always_xy=True)
        longitude, latitude = grid_to_gps.transform(6280 * 100, 17850 * 100)
        output_path = self.directory / "gps_fwi_results.csv"

        cell, results = calculate_fwi_for_gps_station(
            latitude,
            longitude,
            self.archive_path,
            output_path,
        )

        self.assertEqual((cell.lambx, cell.lamby), (6280.0, 17850.0))
        self.assertEqual(len(results), 2)
        self.assertTrue(all(result.lambx == 6280.0 for result in results))

    def test_download_validates_and_saves_gzip_archive(self) -> None:
        output_path = self.directory / "downloaded.csv.gz"
        response = BytesIO(gzip.compress(SAMPLE_CSV))
        with patch("fwi.ingestion.sim_archive.urlopen", return_value=response):
            download_archive("https://example.test/annual.csv.gz", output_path)

        validate_archive(output_path)
        self.assertEqual(gzip.decompress(output_path.read_bytes()), SAMPLE_CSV)
        self.assertFalse(output_path.with_name(output_path.name + ".part").exists())

    def test_prompts_for_year_and_gps_coordinates(self) -> None:
        with (
            patch("fwi.cli.run_sim.sys.stdin", InteractiveInput("")),
            patch("builtins.input", side_effect=["2025", "gps", "43.1", "2.7"]),
        ):
            year = prompt_year([2024, 2025, 2026])
            coordinate_type, coordinates = prompt_coordinates()

        self.assertEqual(year, 2025)
        self.assertEqual(coordinate_type, "gps")
        self.assertEqual(coordinates, (43.1, 2.7))

    def test_plots_can_find_the_latest_automatic_run(self) -> None:
        output_dir = self.directory / "outputs"
        output_dir.mkdir()
        results_path = output_dir / "fwi_2025_gps_43.1_2.7.csv"
        results_path.write_text(
            "date,fwi,lambx,lamby\n2025-01-01,3.2,6280,17850\n",
            encoding="utf-8",
        )

        self.assertEqual(latest_fwi_results(output_dir), results_path)
        self.assertEqual(
            read_fwi_run_context(results_path),
            (2025, 6280.0, 17850.0),
        )

    def test_plot_date_marker_is_validated_and_drawn_in_red(self) -> None:
        marker_date = parse_plot_date("2025-01-02")
        dates = [parse_plot_date("2025-01-01"), marker_date]
        validate_plot_date(dates, marker_date)

        figure = Figure()
        axis = figure.subplots()
        add_plot_date_marker(axis, marker_date, percentile=75)

        line = axis.lines[0]
        self.assertEqual(line.get_color(), "red")
        self.assertEqual(line.get_xdata()[0], marker_date)
        self.assertEqual(line.get_linestyle(), "--")
        legend = axis.get_legend()
        self.assertIsNotNone(legend)
        self.assertEqual(
            legend.get_texts()[0].get_text(),
            "Date repère : 2025-01-02 — percentile : 75 %",
        )

    def test_plot_date_marker_rejects_dates_outside_the_series(self) -> None:
        dates = [parse_plot_date("2025-01-01"), parse_plot_date("2025-01-02")]

        with self.assertRaisesRegex(ValueError, "outside the plotted date range"):
            validate_plot_date(dates, parse_plot_date("2025-01-03"))

    def test_index_date_percentile_uses_empirical_cdf_with_ties(self) -> None:
        dates = [
            parse_plot_date("2025-01-01"),
            parse_plot_date("2025-01-02"),
            parse_plot_date("2025-01-03"),
            parse_plot_date("2025-01-04"),
        ]

        value, percentile = value_percentile_for_date(
            dates,
            [10.0, 20.0, 20.0, 30.0],
            dates[1],
        )

        self.assertEqual(value, 20.0)
        self.assertEqual(percentile, 75)

    def test_index_date_percentile_requires_an_observation_on_marker_date(self) -> None:
        dates = [parse_plot_date("2025-01-01"), parse_plot_date("2025-01-03")]

        with self.assertRaisesRegex(ValueError, "No calculated value"):
            value_percentile_for_date(
                dates,
                [10.0, 30.0],
                parse_plot_date("2025-01-02"),
            )

    def test_plot_index_prints_percentile_for_marked_date(self) -> None:
        results_path = self.directory / "results.csv"
        results_path.write_text(
            "date,fwi\n"
            "2025-01-01,10\n"
            "2025-01-02,20\n"
            "2025-01-03,30\n",
            encoding="utf-8",
        )
        output_path = self.directory / "fwi.png"
        stdout = StringIO()
        with_plot = patch(
            "fwi.cli.plot_index.save_index_plot",
            wraps=save_index_plot,
        )

        with (
            patch(
                "sys.argv",
                [
                    "fwi-plot-index",
                    "--input",
                    str(results_path),
                    "--index",
                    "fwi",
                    "--mark-date",
                    "2025-01-02",
                    "--output",
                    str(output_path),
                ],
            ),
            patch("sys.stdout", stdout),
            with_plot as save_plot,
        ):
            plot_index_main()

        self.assertTrue(output_path.exists())
        self.assertEqual(save_plot.call_args.args[-1], 67)
        self.assertIn(
            "FWI du 2025-01-02 : 20, percentile empirique 67 %",
            stdout.getvalue(),
        )

    def test_plot_date_parser_requires_iso_format(self) -> None:
        with self.assertRaisesRegex(ArgumentTypeError, "expected YYYY-MM-DD"):
            parse_plot_date("2025-1-2")


if __name__ == "__main__":
    unittest.main()
