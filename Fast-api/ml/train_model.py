from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import accuracy_score, confusion_matrix, mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

ML_DIR = Path(__file__).resolve().parent

FEATURES = [
    "budget_adequacy",
    "market_validation",
    "technical_readiness",
    "team_experience",
    "resource_availability",
    "competition_intensity",
    "regulatory_complexity",
]

TARGET = "risk_score"
LEVELS = ["Low", "Moderate", "High", "Critical"]

# "best" picks the model with the lowest error.
# Or set one of: "linear_regression", "random_forest", "gradient_boosting"
CHOSEN_MODEL = "best"


def classify_risk(score):
    if score <= 25:
        return "Low"
    elif score <= 50:
        return "Moderate"
    elif score <= 75:
        return "High"
    else:
        return "Critical"


df = pd.read_csv(ML_DIR / "dataset.csv")

X = df[FEATURES]
y = df[TARGET]

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

candidates = {
    "linear_regression": LinearRegression(),
    "random_forest": RandomForestRegressor(n_estimators=150, max_depth=10, random_state=42),
    "gradient_boosting": GradientBoostingRegressor(random_state=42),
}

true_levels = y_test.apply(classify_risk)
results = {}

for name, model in candidates.items():
    model.fit(X_train, y_train)
    predicted = pd.Series(model.predict(X_test), index=y_test.index).round(2)
    results[name] = {
        "mae": mean_absolute_error(y_test, predicted),
        "r2": r2_score(y_test, predicted),
        "level_accuracy": accuracy_score(true_levels, predicted.apply(classify_risk)),
    }

print(f"{'model':<20}{'MAE':>8}{'R2':>8}{'level accuracy':>16}")
for name, r in results.items():
    print(f"{name:<20}{r['mae']:>8.3f}{r['r2']:>8.4f}{r['level_accuracy']:>16.3f}")

best = min(results, key=lambda n: results[n]["mae"]) if CHOSEN_MODEL == "best" else CHOSEN_MODEL
model = candidates[best]

predicted_levels = pd.Series(model.predict(X_test), index=y_test.index).round(2).apply(classify_risk)
print("\nChosen model:", best)
print("Confusion matrix (rows = true, columns = predicted), order:", LEVELS)
print(confusion_matrix(true_levels, predicted_levels, labels=LEVELS))

joblib.dump(
    {"model": model, "features": FEATURES, "model_name": best},
    ML_DIR / "failure_model.pkl",
)

print("\nModel saved to", ML_DIR / "failure_model.pkl")
