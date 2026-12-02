def calculate_feasibility(overall_risk_score, risk_level):
    """Rule-based feasibility: the lower the risk, the higher the feasibility."""

    score = round(100 - overall_risk_score, 2)

    if score >= 70:
        level = "High"
    elif score >= 40:
        level = "Moderate"
    else:
        level = "Low"

    explanation = (
        f"Feasibility score is derived as 100 minus the overall risk score. "
        f"The current risk level is {risk_level}. This is a rule-based screening "
        f"indicator, not a complete technical, financial, legal, or market feasibility study."
    )

    return {
        "feasibility_score": score,
        "feasibility_level": level,
        "explanation": explanation,
    }