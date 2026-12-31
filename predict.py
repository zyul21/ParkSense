"""ParkSense predictions: give a date and time, get the expected free spaces at KLCC.

Try it: python predict.py
"""
from datetime import date, time
from pathlib import Path

import joblib
import pandas as pd

FOLDER = Path(__file__).parent
bundle = joblib.load(FOLDER / "parksense_klcc.joblib")
MODEL, FEATURES = bundle["model"], bundle["features"]
CAPACITY, TYPICAL_ERROR = bundle["capacity"], bundle["mae"]
MODEL.n_jobs = 1

calendar = pd.read_csv(FOLDER / "calendar_2027.csv", parse_dates=["date"],
                       keep_default_na=False).set_index("date")
FIRST_DAY, LAST_DAY = calendar.index.min().date(), calendar.index.max().date()

OPEN, CLOSE = 10, 22        # mall hours covered by the data
LATEST_SUGGESTION = 20      # do not suggest arriving in the last two hours


def busy_level(free):
    share_free = free / CAPACITY
    if share_free >= 0.50:
        return "Quiet"
    if share_free >= 0.15:
        return "Moderate"
    return "Nearly full"


def label(hour):
    return time(int(hour), int(hour % 1 * 60)).strftime("%I:%M %p").lstrip("0")


def predict_day(day: date):
    """Return the prediction for every half hour from 10am to 10pm."""
    if not FIRST_DAY <= day <= LAST_DAY:
        raise ValueError(f"Choose a date from {FIRST_DAY} to {LAST_DAY}.")
    info = calendar.loc[pd.Timestamp(day)]
    hours = [OPEN + i / 2 for i in range((CLOSE - OPEN) * 2 + 1)]
    rows = pd.DataFrame([{**info.to_dict(), "hour": h} for h in hours])
    rows["is_friday_prayer"] = ((rows["day_of_week"] == 4)
                                & rows["hour"].between(12.75, 14.25)).astype(int)
    free = MODEL.predict(rows[FEATURES].astype(float))
    return [{"hour": h, "label": label(h), "free": int(round(f, -1)), "level": busy_level(f)}
            for h, f in zip(hours, free)]


def predict(day: date, hour: float):
    """Return the result for one time, the best time that day, and the whole day."""
    slots = predict_day(day)
    chosen = next((s for s in slots if s["hour"] == hour), None)
    if chosen is None:
        raise ValueError("Choose a time from 10:00 AM to 10:00 PM, on the hour or half hour.")
    best = max((s for s in slots if s["hour"] <= LATEST_SUGGESTION), key=lambda s: s["free"])
    info = calendar.loc[pd.Timestamp(day)]
    return {"date": day.isoformat(), "day_name": info["day_name"], "holiday": info["holiday_name"],
            "chosen": chosen, "best": best, "slots": slots, "capacity": CAPACITY,
            "typical_error": TYPICAL_ERROR}


if __name__ == "__main__":
    for d, h in [(date(2027, 1, 5), 14), (date(2027, 1, 9), 14), (date(2027, 3, 10), 15)]:
        r = predict(d, h)
        print(f"{d} {r['day_name']} {r['chosen']['label']}: {r['chosen']['free']} free "
              f"({r['chosen']['level']}). Best time: {r['best']['label']}, {r['best']['free']} free")
