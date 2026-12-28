import csv
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Assignment 4 Python.py"


class VisualizerCLI(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.output = self.work / "nested chart outputs"

    def run_cli(self, source):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--input", str(source),
             "--output-dir", str(self.output)],
            cwd=self.work, capture_output=True, text=True, encoding="utf-8",
            env=dict(os.environ, MPLBACKEND="Agg", PYTHONIOENCODING="utf-8"),
            timeout=30,
        )

    def write_csv(self, text):
        path = self.work / "input file.csv"
        path.write_text(text, encoding="utf-8")
        return path

    def test_sample_writes_all_outputs(self):
        result = self.run_cli(ROOT / "weather.example.csv")
        self.assertEqual(result.returncode, 0, result.stderr)
        names = {"daily_temperature.png", "monthly_rainfall.png",
                 "humidity_vs_temperature.png", "combined_temp_rain.png",
                 "weather_cleaned.csv", "weather_report.txt"}
        self.assertEqual({p.name for p in self.output.iterdir()}, names)
        for name in names:
            self.assertGreater((self.output / name).stat().st_size, 0, name)
        report = (self.output / "weather_report.txt").read_text(encoding="utf-8")
        self.assertIn("Total records after cleaning: 6", report)

    def test_output_filename_cannot_be_a_directory(self):
        self.output.mkdir()
        blocker = self.output / "monthly_rainfall.png"
        blocker.mkdir()
        original = self.output / "daily_temperature.png"
        original.write_bytes(b"keep existing output")
        result = self.run_cli(ROOT / "weather.example.csv")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(str(blocker), result.stderr)
        self.assertIn("is a directory", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(set(self.output.iterdir()), {blocker, original})
        self.assertEqual(list(blocker.iterdir()), [])
        self.assertEqual(original.read_bytes(), b"keep existing output")

        blocker.rmdir()
        result = self.run_cli(ROOT / "weather.example.csv")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(original.read_bytes()[:8], bytes.fromhex("89504e470d0a1a0a"))
        self.assertTrue(blocker.is_file())

    def test_existing_output_aliases_cannot_overwrite_each_other(self):
        self.output.mkdir()
        first = self.output / "daily_temperature.png"
        second = self.output / "weather_report.txt"
        first.write_bytes(b"keep previous output")
        try:
            os.link(first, second)
        except OSError as exc:
            self.skipTest(f"Hard links are unavailable: {exc}")
        result = self.run_cli(ROOT / "weather.example.csv")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("refer to the same file", result.stderr)
        self.assertIn(str(first), result.stderr)
        self.assertIn(str(second), result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(set(self.output.iterdir()), {first, second})
        self.assertEqual(first.read_bytes(), b"keep previous output")
        self.assertEqual(second.read_bytes(), b"keep previous output")

    def test_dangling_output_symlink_is_rejected_before_writes(self):
        self.output.mkdir()
        original = self.output / "daily_temperature.png"
        original.write_bytes(b"keep previous output")
        target = self.work / "unexpected-report.txt"
        alias = self.output / "weather_report.txt"
        try:
            alias.symlink_to(target)
        except OSError as exc:
            self.skipTest(f"Symbolic links are unavailable: {exc}")
        result = self.run_cli(ROOT / "weather.example.csv")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("dangling symbolic link", result.stderr)
        self.assertIn(str(alias), result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(set(self.output.iterdir()), {original, alias})
        self.assertEqual(original.read_bytes(), b"keep previous output")
        self.assertTrue(alias.is_symlink())
        self.assertFalse(target.exists())

    def test_output_directory_cannot_be_a_file(self):
        blocked = self.output
        blocked.write_text("keep this file", encoding="utf-8")
        for output in (blocked, blocked / "nested"):
            with self.subTest(output=output):
                self.output = output
                result = self.run_cli(ROOT / "weather.example.csv")
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("could not create output directory", result.stderr)
                self.assertIn(str(output), result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(blocked.read_text(encoding="utf-8"), "keep this file")
                self.assertEqual(list(self.work.iterdir()), [blocked])

    def test_missing_column_leaves_no_outputs(self):
        result = self.run_cli(self.write_csv("date,temp,rain\n2026-01-01,20,0\n"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Missing required CSV columns: humidity", result.stderr)
        self.assertFalse(self.output.exists())

    def test_file_read_errors_leave_no_outputs(self):
        cases = (
            (self.work / "missing.csv", "input CSV not found"),
            (self.work / "empty.csv", "input CSV is empty"),
            (self.work / "malformed.csv", "could not parse input CSV"),
        )
        cases[1][0].write_text("", encoding="utf-8")
        cases[2][0].write_text('date,temp,rain,humidity\n"2026-01-01,20,0,55\n', encoding="utf-8")
        for path, message in cases:
            with self.subTest(path=path):
                result = self.run_cli(path)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse(self.output.exists())

    def test_infinite_readings_are_not_weather_observations(self):
        source = self.write_csv(
            "date,temp,rain,humidity\n2026-01-01,20,0,50\n"
            "2026-01-02,inf,2,60\n2026-01-03,23,-inf,55\n"
            "2026-01-04,22,0,+inf\n"
        )
        result = self.run_cli(source)
        self.assertEqual(result.returncode, 0, result.stderr)
        with (self.output / "weather_cleaned.csv").open(newline="", encoding="utf-8") as out:
            rows = list(csv.DictReader(out))
        self.assertEqual([row["date"] for row in rows], ["2026-01-01"])


    def test_nonphysical_rain_and_humidity_are_dropped(self):
        source = self.write_csv(
            "date,temp,rain,humidity\n"
            "2026-01-01,-5,0,0\n"
            "2026-01-02,20,3,100\n"
            "2026-01-03,21,-1,50\n"
            "2026-01-04,22,50,-0.1\n"
            "2026-01-05,23,50,100.1\n"
        )
        result = self.run_cli(source)
        self.assertEqual(result.returncode, 0, result.stderr)
        with (self.output / "weather_cleaned.csv").open(newline="", encoding="utf-8") as out:
            rows = list(csv.DictReader(out))
        self.assertEqual([float(row["temp"]) for row in rows], [-5, 20])
        self.assertEqual([float(row["humidity"]) for row in rows], [0, 100])
        self.assertEqual(sum(float(row["rain"]) for row in rows), 3)
        report = (self.output / "weather_report.txt").read_text(encoding="utf-8")
        self.assertIn("Rows dropped during cleaning: 3", report)

    def test_iso_dates_and_local_timestamps_are_retained_in_either_order(self):
        date_only = "2026-01-01,20,0,55\n"
        timestamp = "2026-01-01T14:00:00,30,6,60\n"
        for readings in (date_only + timestamp, timestamp + date_only):
            with self.subTest(readings=readings):
                source = self.write_csv(
                    "date,temp,rain,humidity\n" + readings
                    + "2026-02-30,99,99,60\n"
                    + "2026-01-02T01:00:00+05:30,99,99,60\n"
                )
                result = self.run_cli(source)
                self.assertEqual(result.returncode, 0, result.stderr)
                with (self.output / "weather_cleaned.csv").open(newline="", encoding="utf-8") as out:
                    rows = list(csv.DictReader(out))
                self.assertEqual([float(row["temp"]) for row in rows], [20, 30])
                preview = result.stdout.split("Daily mean temperature (first 5):", 1)[1]
                self.assertRegex(preview, r"2026-01-01\s+25\.0\b")
                report = (self.output / "weather_report.txt").read_text(encoding="utf-8")
                self.assertIn("Rows dropped during cleaning: 2", report)

    def test_output_names_cannot_overwrite_input(self):
        self.output.mkdir()
        payload = b"date,temp,rain,humidity\n2026-01-01,20,0,55\n"
        names = (
            "daily_temperature.png", "monthly_rainfall.png", "humidity_vs_temperature.png",
            "combined_temp_rain.png", "weather_cleaned.csv", "weather_report.txt",
        )
        for name in names:
            with self.subTest(name=name):
                source = self.output / name
                source.write_bytes(payload)
                result = self.run_cli(source)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("would overwrite the input CSV", result.stderr)
                self.assertEqual(source.read_bytes(), payload)
                self.assertEqual(list(self.output.iterdir()), [source])
                source.unlink()

    def test_hard_link_output_cannot_overwrite_input(self):
        source = self.write_csv("date,temp,rain,humidity\n2026-01-01,20,0,55\n")
        payload = source.read_bytes()
        self.output.mkdir()
        alias = self.output / "weather_report.txt"
        try:
            os.link(source, alias)
        except OSError as exc:
            self.skipTest(f"Hard links are unavailable: {exc}")
        result = self.run_cli(source)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("would overwrite the input CSV", result.stderr)
        self.assertEqual(source.read_bytes(), payload)
        self.assertEqual(list(self.output.iterdir()), [alias])


    def test_report_discloses_removed_rows_and_rainfall_coverage(self):
        source = self.write_csv(
            "date,temp,rain,humidity\n2026-01-01,16,4,60\n"
            "2026-01-02,17,100,\n2026-01-03,18,2,64\n"
        )
        result = self.run_cli(source)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = (self.output / "weather_report.txt").read_text(encoding="utf-8")
        self.assertIn("Rows read from CSV: 3", report)
        self.assertIn("Total records after cleaning: 2", report)
        self.assertIn("Rows dropped during cleaning: 1", report)
        self.assertIn("Rainfall totals use retained rows only", report)
        with (self.output / "weather_cleaned.csv").open(newline="", encoding="utf-8") as out:
            self.assertEqual(sum(float(row["rain"]) for row in csv.DictReader(out)), 6)


    def test_report_distinguishes_calendar_months_from_pooled_months(self):
        source = self.write_csv(
            "date,temp,rain,humidity\n2025-01-01,20,2,55\n2026-01-01,24,5,61\n"
        )
        result = self.run_cli(source)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = (self.output / "weather_report.txt").read_text(encoding="utf-8")
        monthly = report.split("Monthly stats (all months):", 1)[1].split("Yearly stats:", 1)[0]
        rows = {row.split()[0]: row.split() for row in monthly.splitlines()
                if row.startswith(("2025-", "2026-"))}
        self.assertEqual(float(rows["2025-01-31"][5]), 2)
        self.assertEqual(float(rows["2026-01-31"][5]), 5)
        pooled = report.split("Grouped by month of year (all years pooled):", 1)[1]
        months, seasons = pooled.split("Grouped by season (all years pooled):", 1)
        january = next(row.split() for row in months.splitlines()
                       if row.split() and row.split()[0] == "1")
        winter = next(row.split() for row in seasons.splitlines()
                      if row.startswith("Winter"))
        self.assertEqual(float(january[2]), 7)
        self.assertEqual(float(winter[2]), 7)

    def test_observed_days_distinguish_coverage_from_readings(self):
        source = self.write_csv(
            "date,temp,rain,humidity\n2026-01-01T08:00:00,20,0,55\n"
            "2026-01-01T14:00:00,22,0,60\n"
            "2026-02-01,23,99,\n2026-03-03,24,8,61\n"
        )
        result = self.run_cli(source)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = (self.output / "weather_report.txt").read_text(encoding="utf-8")
        self.assertIn("Observed days count distinct local dates", report)
        monthly = report.split("Monthly stats (all months):", 1)[1].split("Yearly stats:", 1)[0]
        rows = {line.split()[0]: line.split()[1:] for line in monthly.splitlines()
                if line.startswith("2026-")}
        self.assertEqual([tuple(map(int, rows[day][-2:])) for day in
                          ("2026-01-31", "2026-02-28", "2026-03-31")],
                         [(2, 1), (0, 0), (1, 1)])
        self.assertEqual(float(rows["2026-01-31"][4]), 0)
        self.assertEqual(rows["2026-02-28"][4], "NaN")
        self.assertEqual(float(rows["2026-03-31"][4]), 8)
        yearly = report.split("Yearly stats:", 1)[1].split("Grouped by month of year (all years pooled):", 1)[0]
        year = next(line.split() for line in yearly.splitlines() if line.startswith("2026-12-31"))
        self.assertEqual(tuple(map(int, year[-2:])), (3, 2))

    def test_saved_report_includes_months_beyond_the_console_preview(self):
        source = self.write_csv(
            "date,temp,rain,humidity\n2026-01-01,20,0,55\n"
            "2026-01-01,22,0,60\n2026-01-02,23,99,\n2026-06-01,24,8,61\n"
        )
        result = self.run_cli(source)
        self.assertEqual(result.returncode, 0, result.stderr)
        preview = result.stdout.split("Monthly stats (first 5):", 1)[1].split("Yearly stats:", 1)[0]
        report = (self.output / "weather_report.txt").read_text(encoding="utf-8")
        monthly = report.split("Monthly stats (all months):", 1)[1].split("Yearly stats:", 1)[0]
        self.assertNotIn("2026-06-30", preview)
        rows = {line.split()[0]: line.split()[1:] for line in monthly.splitlines()
                if line.startswith("2026-")}
        self.assertEqual(len(rows), 6)
        self.assertEqual(float(rows["2026-01-31"][4]), 0)
        self.assertEqual(rows["2026-02-28"][4], "NaN")
        self.assertEqual(float(rows["2026-06-30"][4]), 8)
        self.assertIn("Retained readings count CSV rows after cleaning", report)
        self.assertEqual([int(rows[day][-2]) for day in
                          ("2026-01-31", "2026-02-28", "2026-06-30")], [2, 0, 1])
        yearly = report.split("Yearly stats:", 1)[1].split("Grouped by month of year (all years pooled):", 1)[0]
        year = next(line.split() for line in yearly.splitlines() if line.startswith("2026-12-31"))
        self.assertEqual(int(year[-2]), 3)
        self.assertEqual(float(year[5]), 8)


if __name__ == "__main__":
    unittest.main()
