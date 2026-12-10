from contextlib import redirect_stdout
import io
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


class WeatherCharts(unittest.TestCase):
    def test_daily_average_and_missing_rainfall_are_visible(self):
        script = Path(__file__).resolve().parents[1] / "Assignment 4 Python.py"
        self.addCleanup(plt.close, "all")
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            source = work / "observations.csv"
            source.write_text(
                "date,temp,rain,humidity\n"
                "2026-01-15,20,0,55\n2026-01-15,30,0,60\n"
                "2026-03-15,24,3,65\n2028-01-01,15,1,50\n",
                encoding="utf-8",
            )
            command = [str(script), "--input", str(source), "--output-dir", str(work / "out")]
            with patch.object(sys, "argv", command), redirect_stdout(io.StringIO()):
                result = runpy.run_path(str(script), run_name="__main__")

            axes = [ax for n in plt.get_fignums() for ax in plt.figure(n).axes]
            daily = [ax for ax in axes if ax.get_title() == "Daily Mean Temperature"]
            rain = [ax for ax in axes if ax.get_title() == "Monthly Rainfall Total"]
            self.assertEqual(len(daily), 2)
            self.assertEqual(len(rain), 2)
            for ax in daily:
                values = ax.lines[0].get_ydata()
                self.assertEqual(values[0], 25)
                self.assertTrue(np.isnan(values[1]))
            for ax in rain:
                _, labels = ax.get_legend_handles_labels()
                self.assertIn("No observations", labels)
                self.assertIn(1, ax.collections[0].get_offsets()[:, 0])  # February

            monthly = result["monthly_stats"][("rain", "sum")]
            self.assertEqual(monthly.iloc[:3].fillna(-1).tolist(), [0, -1, 3])
            yearly = result["yearly_stats"][("rain", "sum")]
            self.assertEqual(yearly.fillna(-1).tolist(), [3, -1, 1])
            report = (work / "out" / "weather_report.txt").read_text(encoding="utf-8")
            self.assertIn("No observations", report)
