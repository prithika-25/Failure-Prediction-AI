from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd

MODEL_PATH = Path(__file__).resolve().parent / "ml" / "failure_model.pkl"

FEATURES = [
    "budget_adequacy",
    "market_validation",
    "technical_readiness",
    "team_experience",
    "resource_availability",
    "competition_intensity",
    "regulatory_complexity",
]

LABELS = {
    "budget_adequacy": "Budget adequacy",
    "market_validation": "Market validation",
    "technical_readiness": "Technical readiness",
    "team_experience": "Team experience",
    "resource_availability": "Resource availability",
    "competition_intensity": "Competition intensity",
    "regulatory_complexity": "Regulatory complexity",
}

# The best possible rating for each feature (for the last two, lower is better)
BEST_RATING = {feature: 5.0 for feature in FEATURES}
BEST_RATING["competition_intensity"] = 1.0
BEST_RATING["regulatory_complexity"] = 1.0

# Our risk assessment does not cover regulation, so we start from a neutral rating
DEFAULT_REGULATORY = 3.0

LEVEL_MEANING = {
    "Low": "The project looks healthy.",
    "Moderate": "Some weak areas need attention.",
    "High": "Several weak areas make failure likely without changes.",
    "Critical": "Failure is very likely unless major changes are made.",
}

@lru_cache(maxsize=1)
def load_model():
    if not MODEL_PATH.exists():
        raise RuntimeError(
            "Model file not found. Run: python ml/generate_dataset.py "
            "then python ml/train_model.py"
        )
    return joblib.load(MODEL_PATH)


def classify_risk(score):
    if score <= 25:
        return "Low"
    elif score <= 50:
        return "Moderate"
    elif score <= 75:
        return "High"
    else:
        return "Critical"


def clamp(value):
    return round(min(5.0, max(1.0, value)), 2)


def rating_from_risk(risk_score, higher_is_riskier=False):
    """Turn a 0-100 risk score into a 1-5 rating."""
    if higher_is_riskier:
        return clamp(1 + 4 * risk_score / 100)
    return clamp(5 - 4 * risk_score / 100)


def features_from_risks(risk_rows):
    """Build the 7 model inputs from the saved risk assessment rows."""
    scores = {row.risk_category: row.risk_score for row in risk_rows}

    missing = [c for c in ("Financial", "Market", "Technical", "Operational", "Execution")
               if c not in scores]
    if missing:
        raise ValueError("Risk assessment is incomplete, missing: " + ", ".join(missing))

    return {
        "budget_adequacy": rating_from_risk(scores["Financial"]),
        "market_validation": rating_from_risk(scores["Market"]),
        "technical_readiness": rating_from_risk(scores["Technical"]),
        "team_experience": rating_from_risk(scores["Execution"]),
        "resource_availability": rating_from_risk(scores["Operational"]),
        "competition_intensity": rating_from_risk(scores["Market"], higher_is_riskier=True),
        "regulatory_complexity": DEFAULT_REGULATORY,
    }


def predict_score(features):
    bundle = load_model()
    row = pd.DataFrame([features], columns=bundle["features"])
    score = float(bundle["model"].predict(row)[0])
    return round(min(100.0, max(0.0, score)), 2)


def top_factors(features, score, count=3):
    """Which factors, if improved to their best rating, would cut the risk the most."""
    factors = []
    for feature in FEATURES:
        improved = {**features, feature: BEST_RATING[feature]}
        factors.append({
            "factor": feature,
            "label": LABELS[feature],
            "current_rating": features[feature],
            "possible_reduction": round(score - predict_score(improved), 2),
        })

    factors.sort(key=lambda f: f["possible_reduction"], reverse=True)
    return factors[:count]


def generate_early_warning(risk_rows):
    features = features_from_risks(risk_rows)
    score = predict_score(features)
    level = classify_risk(score)
    factors = top_factors(features, score)

    drivers = ", ".join(
        f"{f['label']} (up to {f['possible_reduction']} points)" for f in factors
    )
    explanation = (
        f"{level} risk (score {score} out of 100). {LEVEL_MEANING[level]} "
        f"Biggest drivers: {drivers}."
    )

    return {
        "risk_score": score,
        "risk_level": level,
        "features": features,
        "top_factors": factors,
        "explanation": explanation,
    }