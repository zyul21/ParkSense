"""Make the 2027 Kuala Lumpur calendar that the ParkSense app uses for predictions.

Run: python make_calendar_2027.py      Needs: pip install pandas
Output: calendar_2027.csv
If an official date changes, edit it below and run this file again.
"""
import pandas as pd

HOLIDAYS = {
    "2027-01-01": "New Year's Day", "2027-01-22": "Thaipusam",
    "2027-02-01": "Federal Territory Day", "2027-02-06": "Chinese New Year",
    "2027-02-07": "Chinese New Year (day 2)", "2027-02-08": "Chinese New Year (replacement)",
    "2027-02-24": "Nuzul Al-Quran", "2027-03-10": "Hari Raya Aidilfitri",  # Raya: tentative
    "2027-03-11": "Hari Raya Aidilfitri (day 2)", "2027-05-01": "Labour Day",
    "2027-05-17": "Hari Raya Haji",  # tentative
    "2027-05-20": "Wesak Day", "2027-06-06": "Awal Muharram", "2027-06-07": "Agong's Birthday",
    "2027-06-08": "Awal Muharram (replacement)",  # assumed: 6 June is a Sunday
    "2027-08-15": "Maulidur Rasul",
    "2027-08-16": "Maulidur Rasul (replacement)",  # assumed: 15 August is a Sunday
    "2027-08-31": "National Day", "2027-09-16": "Malaysia Day",
    "2027-10-28": "Deepavali",  # tentative: some calendars say 29 October
    "2027-12-25": "Christmas Day",
}
# Main Group B breaks only, to match how the 2016-2017 training data was labelled
SCHOOL_HOLIDAYS = [("2027-01-01", "2027-01-03"), ("2027-03-06", "2027-03-14"),
                   ("2027-05-22", "2027-06-06"), ("2027-08-28", "2027-09-05"),
                   ("2027-12-04", "2027-12-31")]
RAMADAN = [("2027-02-08", "2027-03-09")]  # expected, depends on the moon sighting
FESTIVALS = pd.to_datetime(["2027-02-06", "2027-03-10", "2027-10-28", "2027-12-25", "2028-01-26"])


def in_ranges(dates, ranges):
    result = pd.Series(False, index=dates.index)
    for start, end in ranges:
        result |= dates.between(start, end)
    return result.astype(int)


df = pd.DataFrame({"date": pd.date_range("2027-01-01", "2027-12-31")})
key = df["date"].dt.strftime("%Y-%m-%d")
df["day_name"] = df["date"].dt.day_name()
df["day_of_week"] = df["date"].dt.dayofweek  # Monday = 0
df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
df["is_public_holiday"] = key.isin(HOLIDAYS).astype(int)
df["holiday_name"] = key.map(HOLIDAYS).fillna("")
df["is_school_holiday"] = in_ranges(df["date"], SCHOOL_HOLIDAYS)
df["is_ramadan"] = in_ranges(df["date"], RAMADAN)
df["days_to_festival"] = df["date"].map(
    lambda d: min(min((f - d).days for f in FESTIVALS if f >= d), 30))
df["is_payday_week"] = ((df["date"].dt.day >= 25) | (df["date"].dt.day <= 2)).astype(int)
df.to_csv("calendar_2027.csv", index=False)
print(f"Saved {len(df)} days, {df['is_public_holiday'].sum()} public holidays, "
      f"to calendar_2027.csv")
