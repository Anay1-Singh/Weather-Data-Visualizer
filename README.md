# Weather Data Visualizer

A Python script that reads daily weather observations, summarizes temperature, rainfall, and humidity, and saves charts and a text report.

## Run locally

Use Python 3.10–3.13. From the repository folder, install the dependencies:

```sh
python -m pip install "pandas>=2.2,<3" numpy matplotlib
```

The script uses the legacy `M` and `Y` resampling aliases, so use pandas 2.x.

Create a file named `weather.csv` in the repository folder. The required columns are `date`, `temp`, `rain`, and `humidity`. Use ISO dates and plain numbers. For a quick test, copy this synthetic sample:

```csv
date,temp,rain,humidity
2025-01-30,18.2,0.0,65
2025-01-31,19.5,1.2,68
2025-02-01,20.1,0.0,63
2025-02-02,19.8,3.4,72
2025-02-03,21.0,0.0,62
2025-02-04,22.4,0.2,60
```

From that same folder, run:

```sh
python "Assignment 4 Python.py"
```

On Windows, you can replace `python` with `py` if needed. The script drops rows with invalid dates or missing required values.

## Output

- `daily_temperature.png`: temperature over time
- `monthly_rainfall.png`: rainfall totals by month
- `humidity_vs_temperature.png`: humidity versus temperature
- `combined_temp_rain.png`: temperature and rainfall stacked in one figure
- `weather_cleaned.csv`: cleaned data with month and season columns
- `weather_report.txt`: summary tables and prompts to interpret the results

The script writes these files to the folder you run it from and replaces previous outputs with the same names. With the sample above, the monthly rainfall totals are **1.2** for January and **3.6** for February.
