"""Train and compare the ParkSense models on real KLCC data from 2016-2017.

Run after clean_klcc_data.py. Needs: pip install pandas scikit-learn
"""
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.tree import DecisionTreeRegressor

FEATURES = ["hour", "day_of_week", "is_weekend", "is_public_holiday", "is_school_holiday",
            "is_ramadan", "days_to_festival", "is_payday_week", "is_friday_prayer"]

df = pd.read_csv("klcc_clean.csv", parse_dates=["datetime"])
capacity = int(df["capacity"].iloc[0])

# Split by date, not at random: earliest 80% of days to train, latest 20% to test
days = df["datetime"].dt.normalize()
split = sorted(days.unique())[int(days.nunique() * 0.8)]
train, test = df[days < split], df[days >= split]
print(f"Train: {len(train)} readings before {split:%d %b %Y}. Test: {len(test)} from then on.\n")


def report(name, guess):
    mae = mean_absolute_error(test["free_spaces"], guess)
    rmse = root_mean_squared_error(test["free_spaces"], guess)
    print(f"{name:26} MAE {mae:4.0f} ({mae / capacity:.1%} of capacity)  RMSE {rmse:4.0f}  "
          f"R2 {r2_score(test['free_spaces'], guess):.3f}")
    return mae


# Simple comparison: the average for the same weekday and time
average = train.groupby(["day_of_week", "hour"])["free_spaces"].mean().rename("average")
report("Weekday/time average", test.join(average, on=["day_of_week", "hour"])["average"])

models = {
    "Linear Regression": LinearRegression(),
    "Decision Tree": DecisionTreeRegressor(min_samples_leaf=20, random_state=0),
    "Random Forest": RandomForestRegressor(n_estimators=200, min_samples_leaf=20,
                                           random_state=0, n_jobs=-1),
}
errors = {}
for name, model in models.items():
    model.fit(train[FEATURES], train["free_spaces"])
    errors[name] = report(name, model.predict(test[FEATURES]))

best = min(errors, key=errors.get)
# The scores above come from unseen test days. The app's model then learns from all the days.
models[best].fit(df[FEATURES], df["free_spaces"])
joblib.dump({"model": models[best], "features": FEATURES, "capacity": capacity,
             "mae": round(errors[best])}, "parksense_klcc.joblib")
print(f"\nBest model: {best}. Saved to parksense_klcc.joblib")
