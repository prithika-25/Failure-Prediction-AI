from pathlib import Path

import numpy as np
import pandas as pd

ML_DIR = Path(__file__).resolve().parent

np.random.seed(42)

TOTAL_RECORDS = 5000

# Every feature is a rating from 1 to 5.
# Higher is better for the first five. For the last two, higher means MORE risk.
data = {
    "budget_adequacy": np.random.randint(1, 6, TOTAL_RECORDS),
    "market_validation": np.random.randint(1, 6, TOTAL_RECORDS),
    "technical_readiness": np.random.randint(1, 6, TOTAL_RECORDS),
    "team_experience": np.random.randint(1, 6, TOTAL_RECORDS),
    "resource_availability": np.random.randint(1, 6, TOTAL_RECORDS),
    "competition_intensity": np.random.randint(1, 6, TOTAL_RECORDS),
    "regulatory_complexity": np.random.randint(1, 6, TOTAL_RECORDS),
}

df = pd.DataFrame(data)

risk_components = (
    (5 - df["budget_adequacy"]) / 4 * 0.20 +
    (5 - df["market_validation"]) / 4 * 0.20 +
    (5 - df["technical_readiness"]) / 4 * 0.15 +
    (5 - df["team_experience"]) / 4 * 0.15 +
    (5 - df["resource_availability"]) / 4 * 0.10 +
    (df["competition_intensity"] - 1) / 4 * 0.10 +
    (df["regulatory_complexity"] - 1) / 4 * 0.10
)

df["risk_score"] = (risk_components * 100).round(2)


def classify_risk(score):
    if score <= 25:
        return "Low"
    elif score <= 50:
        return "Moderate"
    elif score <= 75:
        return "High"
    else:
        return "Critical"


df["risk_level"] = df["risk_score"].apply(classify_risk)

df.to_csv(ML_DIR / "dataset.csv", index=False)

print("Total records:", len(df))
print("\nRisk level distribution:")
print(df["risk_level"].value_counts())
print("\nSaved to", ML_DIR / "dataset.csv")
