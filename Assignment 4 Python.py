# weather_lab.py
# Weather Data Visualizer - Basic Version (No config changes needed)

import argparse
from pathlib import Path

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

parser = argparse.ArgumentParser(description="Summarize daily weather observations.")
parser.add_argument("--input", type=Path, default=Path("weather.csv"),
                    help="weather CSV to read (default: weather.csv)")
parser.add_argument("--output-dir", type=Path, default=Path("."),
                    help="folder for charts and reports (default: current directory)")
args = parser.parse_args()

# ---------- Task 1: Load Data ----------
print("=== Task 1: Data Loading ===")
try:
    df = pd.read_csv(args.input)
except FileNotFoundError:
    parser.error(f"input CSV not found: {args.input}")
except pd.errors.EmptyDataError:
    parser.error(f"input CSV is empty: {args.input}")
except (pd.errors.ParserError, UnicodeError) as exc:
    parser.error(f"could not parse input CSV {args.input}: {exc}")
except OSError as exc:
    parser.error(f"could not read input CSV {args.input}: {exc.strerror or exc}")
rows_read = len(df)
required_columns = ["date", "temp", "rain", "humidity"]
missing_columns = [name for name in required_columns if name not in df.columns]
if missing_columns:
    raise SystemExit("Missing required CSV columns: " + ", ".join(missing_columns))

print("\nHead:")
print(df.head())

print("\nInfo:")
print(df.info())

print("\nDescribe:")
print(df.describe(include="all"))

# ---------- Task 2: Cleaning & Processing ----------
print("\n=== Task 2: Cleaning & Processing ===")

# Parse documented ISO dates as local readings, not UTC. Explicitly accept
# mixed date-only and timestamp rows without guessing from the first row.
date_text = df["date"].astype("string").str.strip()
local_iso = date_text.str.fullmatch(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:[T ][0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]{1,9})?)?)?",
    na=False,
)
df["date"] = pd.to_datetime(date_text.where(local_iso), format="ISO8601", errors="coerce")

# Keep only required columns
df = df[required_columns].copy()

# Treat malformed readings like other missing values.
for column in ("temp", "rain", "humidity"):
    readings = pd.to_numeric(df[column], errors="coerce")
    df[column] = readings.where(np.isfinite(readings))

# Rainfall amounts cannot be negative; relative humidity is a percentage.
df["rain"] = df["rain"].where(df["rain"] >= 0)
df["humidity"] = df["humidity"].where(df["humidity"].between(0, 100))

# Drop rows with missing values
df = df.dropna()

# Sort by date
df = df.sort_values(by="date")
if df.empty:
    raise SystemExit("No valid weather observations remain after cleaning.")

print("\nAfter cleaning:")
print(df.head())

# ---------- Prepare for resampling ----------
df = df.set_index("date")

# ---------- Task 3: Statistical Analysis ----------
print("\n=== Task 3: Statistical Analysis ===")

# Daily stats (mean temp per day)
daily_mean_temp = df["temp"].resample("D").mean()
print("\nDaily mean temperature (first 5):")
print(daily_mean_temp.head())

# Count each local calendar day once, regardless of the number of retained readings.
observed_days = pd.Series(1, index=df.index.normalize().unique())

# Monthly stats
monthly_stats = df.resample("ME").agg({
    "temp": ["mean", "min", "max", "std"],
    "rain": ["sum", "mean"],
    "humidity": ["mean"]
})
monthly_stats[("rain", "sum")] = df["rain"].resample("ME").sum(min_count=1)
monthly_stats[("retained", "readings")] = df.resample("ME").size()
monthly_stats[("observed", "days")] = observed_days.resample("ME").sum()
print("\nMonthly stats (first 5):")
print(monthly_stats.head())

# Yearly stats
yearly_stats = df.resample("YE").agg({
    "temp": ["mean", "min", "max", "std"],
    "rain": ["sum", "mean"],
    "humidity": ["mean"]
})
yearly_stats[("rain", "sum")] = df["rain"].resample("YE").sum(min_count=1)
yearly_stats[("retained", "readings")] = df.resample("YE").size()
yearly_stats[("observed", "days")] = observed_days.resample("YE").sum()
print("\nYearly stats:")
print(yearly_stats)

outputs = {
    "daily_temperature": args.output_dir / "daily_temperature.png",
    "monthly_rainfall": args.output_dir / "monthly_rainfall.png",
    "humidity_temperature": args.output_dir / "humidity_vs_temperature.png",
    "combined": args.output_dir / "combined_temp_rain.png",
    "cleaned": args.output_dir / "weather_cleaned.csv",
    "report": args.output_dir / "weather_report.txt",
}
existing_outputs = []
for destination in outputs.values():
    try:
        if destination.is_symlink() and not destination.exists():
            parser.error(f"output {destination} is a dangling symbolic link; choose another output directory")
        aliases_input = destination.samefile(args.input)
        output_is_directory = destination.is_dir()
    except (FileNotFoundError, NotADirectoryError):
        continue
    except OSError as exc:
        parser.error(f"could not check output path {destination}: {exc.strerror or exc}")
    if aliases_input:
        parser.error(f"output {destination} would overwrite the input CSV; choose another output directory")
    if output_is_directory:
        parser.error(f"output {destination} is a directory; choose another output directory")
    try:
        for previous in existing_outputs:
            if destination.samefile(previous):
                parser.error(f"outputs {previous} and {destination} refer to the same file; choose another output directory")
    except OSError as exc:
        parser.error(f"could not check output path {destination}: {exc.strerror or exc}")
    existing_outputs.append(destination)
try:
    args.output_dir.mkdir(parents=True, exist_ok=True)
except OSError as exc:
    parser.error(f"could not create output directory {args.output_dir}: {exc.strerror or exc}")

# ---------- Task 4: Visualization ----------
print("\n=== Task 4: Visualization (PNG files will be saved) ===")

# 1. Line chart – daily temperature
plt.figure()
plt.plot(daily_mean_temp.index, daily_mean_temp, marker=".")
plt.title("Daily Mean Temperature")
plt.xlabel("Date")
plt.ylabel("Temperature")
plt.tight_layout()
plt.savefig(outputs["daily_temperature"])

# 2. Bar chart – monthly rainfall totals
monthly_rain_sum = monthly_stats["rain"]["sum"]
plt.figure()
def plot_monthly_rain(ax, rainfall):
    months = rainfall.index.strftime("%Y-%m")
    ax.bar(months, rainfall)
    missing = rainfall.isna().to_numpy()
    if missing.any():
        ax.scatter(months[missing], np.zeros(missing.sum()), marker="x",
                   color="dimgray", zorder=3, clip_on=False, label="No observations")
        ax.legend()


plot_monthly_rain(plt.gca(), monthly_rain_sum)
plt.title("Monthly Rainfall Total")
plt.xlabel("Month")
plt.ylabel("Rainfall")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig(outputs["monthly_rainfall"])

# 3. Scatter – humidity vs temperature
plt.figure()
plt.scatter(df["temp"], df["humidity"])
plt.title("Humidity vs Temperature")
plt.xlabel("Temperature")
plt.ylabel("Humidity")
plt.tight_layout()
plt.savefig(outputs["humidity_temperature"])

# 4. Combined figure – temp line + monthly rain bar
fig, axes = plt.subplots(2, 1)
axes[0].plot(daily_mean_temp.index, daily_mean_temp, marker=".")
axes[0].set_title("Daily Mean Temperature")
axes[0].set_ylabel("Temp")

plot_monthly_rain(axes[1], monthly_rain_sum)
axes[1].set_title("Monthly Rainfall Total")
axes[1].set_xlabel("Month")
axes[1].set_ylabel("Rainfall")
for label in axes[1].get_xticklabels():
    label.set_rotation(45)

plt.tight_layout()
plt.savefig(outputs["combined"])

# ---------- Task 5: Grouping & Aggregation ----------
print("\n=== Task 5: Grouping & Aggregation ===")

# Add month column
df["month"] = df.index.month

# Group by month
month_group = df.groupby("month").agg({
    "temp": "mean",
    "rain": "sum",
    "humidity": "mean"
})
print("\nGrouped by month of year (all years pooled):")
print(month_group)

# Simple season function
def get_season(m):
    if m in [12, 1, 2]:
        return "Winter"
    elif m in [3, 4, 5]:
        return "Spring"
    elif m in [6, 7, 8]:
        return "Summer"
    else:
        return "Autumn"

df["season"] = df["month"].apply(get_season)

season_group = df.groupby("season").agg({
    "temp": "mean",
    "rain": "sum",
    "humidity": "mean"
})
print("\nGrouped by season (all years pooled):")
print(season_group)

# ---------- Task 6: Export & Storytelling ----------
print("\n=== Task 6: Export & Report ===")

# Export cleaned data
df.to_csv(outputs["cleaned"])
print("Cleaned data saved to weather_cleaned.csv")

# Write simple text report
with (outputs["report"]).open("w", encoding="utf-8") as f:
    f.write("Weather Data Report\n")
    f.write("===================\n\n")
    f.write(f"Rows read from CSV: {rows_read}\n")
    f.write(f"Total records after cleaning: {len(df)}\n")
    f.write(f"Rows dropped during cleaning: {rows_read - len(df)}\n")
    f.write("Rainfall totals use retained rows only; rows with missing or invalid "
            "values in any required column are excluded.\n\n")

    f.write("Retained readings count CSV rows after cleaning, not distinct days.\n")
    f.write("Observed days count distinct local dates with at least one retained reading.\n")
    f.write("No observations: NaN rainfall totals indicate missing data, not zero.\n\n")
    f.write("Monthly stats (all months):\n")
    f.write(monthly_stats.to_string() + "\n\n")

    f.write("Yearly stats:\n")
    f.write(yearly_stats.to_string() + "\n\n")

    f.write("Grouped by month of year (all years pooled):\n")
    f.write(str(month_group) + "\n\n")

    f.write("Grouped by season (all years pooled):\n")
    f.write(str(season_group) + "\n\n")

    f.write("Interpretation (fill in by yourself):\n")
    f.write("- Comment on temperature trends.\n")
    f.write("- Comment on rainfall trends.\n")
    f.write("- Mention any extreme values / anomalies.\n")

print("Report saved to weather_report.txt")
print("All plots saved as PNG files: daily_temperature.png, monthly_rainfall.png, humidity_vs_temperature.png, combined_temp_rain.png")
print(f"Output folder: {args.output_dir.resolve()}")
print("\nDone ✅")
