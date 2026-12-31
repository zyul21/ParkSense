import pandas as pd
import matplotlib.pyplot as plt

df = pd.read_csv("klcc_clean.csv", parse_dates=["datetime"])
df["hour"] = df["hour"].astype(int)
df["month"] = df["datetime"].dt.strftime("%Y-%m")

for col in ["hour", "day_of_week", "is_public_holiday", "month"]:
    df.groupby(col)["free_spaces"].mean().plot(kind="bar", title=f"Average free spaces by {col}")
    plt.ylabel("Free spaces")
    plt.tight_layout()
    plt.savefig(f"chart_{col}.png")
    plt.close()