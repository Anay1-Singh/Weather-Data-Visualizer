# Weather Data Visualizer

A Python script that reads daily weather observations, summarizes temperature, rainfall, and humidity, and saves charts and a text report.

## Run locally

Use Python 3.10–3.13. From the repository folder, install the dependencies:

```sh
python -m pip install -r requirements.txt
```

Use pandas 2.2 or 3.x (pip selects a version compatible with your Python).

Create a file named `weather.csv` in the repository folder. The required columns are `date`, `temp`, `rain`, and `humidity`. Use ISO dates (`YYYY-MM-DD`) or local ISO timestamps (`YYYY-MM-DDTHH:MM:SS`) and plain numbers. Dates and timestamps can be mixed; timestamps with time-zone offsets or `Z` are dropped rather than shifted to a different day. For a quick test, use the [synthetic sample](weather.example.csv) directly with `--input weather.example.csv`.

From that same folder, run:

```sh
python "Assignment 4 Python.py"
```

On Windows, you can replace `python` with `py` if needed. The script drops rows with invalid dates, invalid numeric readings, or missing required values. Rainfall must be nonnegative and relative humidity must be a percentage from 0 to 100 inclusive. Negative temperatures are allowed.

## Interpreting the summaries

Use consistent temperature and rainfall units throughout the CSV; the script does not convert units. Enter rainfall as an amount for each non-overlapping observation interval, not a cumulative gauge total, because the report adds retained rainfall readings together.

Daily mean temperatures average readings on each local date. Monthly and yearly temperature and humidity means average individual retained readings, not daily averages; a day with more readings has more weight. The month-of-year and season tables pool observations across years. Seasons use fixed month groups (December-February, March-May, June-August and September-November), not a location-specific monsoon or climate classification.


## Output

- `daily_temperature.png`: average temperature per day, with gaps where no readings exist
- `monthly_rainfall.png`: rainfall totals by month; an × marks a month without observations
- `humidity_vs_temperature.png`: humidity versus temperature
- `combined_temp_rain.png`: temperature and rainfall stacked in one figure
- `weather_cleaned.csv`: cleaned data with month and season columns
- `weather_report.txt`: summary tables and prompts to interpret the results; records how many rows were kept or dropped and how many readings each month and year contains. Retained readings count CSV rows; observed days separately count distinct local dates with at least one valid reading. Rainfall totals use only rows that passed validation.

By default, the script writes to the current folder. Pass `--output-dir` to keep generated files separate. The script replaces existing files with the same output names. If one of those names is a directory or a dangling symbolic link, or two existing output names refer to the same file (for example, hard links), it stops before writing any outputs. Choose a different output folder in that case. For example:

```sh
python "Assignment 4 Python.py" --input weather.example.csv --output-dir demo-output
```
 With the sample above, the monthly rainfall totals are **1.2** for January and **3.6** for February.

## Run the regression tests

From the repository folder, run `python -m unittest discover -s tests`. The tests use synthetic data and do not overwrite local weather files.
