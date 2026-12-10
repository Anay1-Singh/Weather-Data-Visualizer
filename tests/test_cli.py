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

    def test_missing_column_leaves_no_outputs(self):
        result = self.run_cli(self.write_csv("date,temp,rain\n2026-01-01,20,0\n"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Missing required CSV columns: humidity", result.stderr)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
