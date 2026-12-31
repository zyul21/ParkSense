"""Clean the real KLCC parking data (Kaggle: mypapit/klccparking) for ParkSense.

Run: python clean_klcc_data.py      Needs: pip install pandas
Input:  parking-klcc-2016-2017.txt   (lines like KLCC;1642;2016-06-01 10:12:37)
Output: klcc_clean.csv
"""
import pandas as pd

CAPACITY = 5500        # the highest count the display normally shows, not an official figure
NIGHT_MINIMUM = 3500   # fewer free spaces than this at 2-6am suggests a faulty counter

# Kuala Lumpur public holidays, including Monday/Tuesday replacement days
HOLIDAYS = pd.to_datetime([
    "2016-06-04", "2016-06-22", "2016-07-06", "2016-07-07", "2016-08-31", "2016-09-12",
    "2016-09-16", "2016-10-02", "2016-10-03", "2016-10-29", "2016-12-12", "2016-12-25",
    "2016-12-26", "2017-01-01", "2017-01-02", "2017-01-28", "2017-01-29", "2017-01-30",
    "2017-02-01", "2017-02-09", "2017-04-24", "2017-05-01", "2017-05-10", "2017-06-12",
    "2017-06-25", "2017-06-26", "2017-06-27"])
FESTIVALS = pd.to_datetime(["2016-07-06", "2016-10-29", "2016-12-25", "2017-01-28",
                            "2017-06-25", "2017-10-18"])
RAMADAN = [("2016-06-07", "2016-07-05"), ("2017-05-27", "2017-06-24")]
SCHOOL_HOLIDAYS = [("2016-05-28", "2016-06-12"), ("2016-09-10", "2016-09-18"),
                   ("2016-11-26", "2017-01-01"), ("2017-03-18", "2017-03-26"),
                   ("2017-05-27", "2017-06-11")]


def in_ranges(dates, ranges):
    result = pd.Series(False, index=dates.index)
    for start, end in ranges:
        result |= dates.between(start, end)
    return result.astype(int)


df = pd.read_csv("parking-klcc-2016-2017.txt", sep=";", header=None,
                 names=["site", "status", "datetime"], dtype=str)
df["datetime"] = pd.to_datetime(df["datetime"])
print(f"Raw readings: {len(df)}")

# 1. The display showed only OPEN after this time, so there are no counts to use
df = df[df["datetime"] < "2017-08-09 02:30"]

# 2. FULL means 0 free spaces. OPEN means no count was shown, so drop it.
df["free_spaces"] = pd.to_numeric(df["status"].replace("FULL", "0"), errors="coerce")
df = df.dropna(subset=["free_spaces"])
df["date"] = df["datetime"].dt.normalize()

# 3. Drop days when the counter had drifted: too few free spaces the night before or after
hour = df["datetime"].dt.hour
night = df[hour.between(2, 5) & (df["status"] != "FULL")].groupby("date")["free_spaces"].median()
low = night[night < NIGHT_MINIMUM].index
bad = set(low) | set(low - pd.Timedelta(days=1))
bad |= set(pd.date_range("2017-04-19", "2017-05-08"))  # counter frozen or stuck on FULL
bad |= set(pd.date_range("2016-08-27", "2016-08-29"))  # counter frozen at 2825
removed = df["date"].isin(bad)
print(f"Days removed for counter faults: {df.loc[removed, 'date'].nunique()}")
df = df[~removed].copy()

# 4. Keep mall hours only, 10am to 10pm
df["hour"] = df["datetime"].dt.hour + (df["datetime"].dt.minute // 15) / 4
df = df[df["hour"].between(10, 22)]

# 5. Add the features the models will use
df["free_spaces"] = df["free_spaces"].clip(0, CAPACITY).astype(int)
df["occupied"] = CAPACITY - df["free_spaces"]
df["day_of_week"] = df["datetime"].dt.dayofweek  # Monday = 0
df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
df["is_public_holiday"] = df["date"].isin(HOLIDAYS).astype(int)
df["is_school_holiday"] = in_ranges(df["date"], SCHOOL_HOLIDAYS)
df["is_ramadan"] = in_ranges(df["date"], RAMADAN)
df["days_to_festival"] = df["date"].map(
    lambda d: min(min((f - d).days for f in FESTIVALS if f >= d), 30))
df["is_payday_week"] = ((df["date"].dt.day >= 25) | (df["date"].dt.day <= 2)).astype(int)
df["is_friday_prayer"] = ((df["day_of_week"] == 4) & df["hour"].between(12.75, 14.25)).astype(int)
df["capacity"] = CAPACITY

df.drop(columns=["site", "status", "date"]).to_csv("klcc_clean.csv", index=False)
print(f"Clean readings: {len(df)} on {df['date'].nunique()} days, "
      f"{df['date'].min():%d %b %Y} to {df['date'].max():%d %b %Y}. Saved to klcc_clean.csv")
