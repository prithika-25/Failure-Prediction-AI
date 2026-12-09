"""Deterministic scenario adjustments based on the saved risk assessment."""

from risk_service import (
    RISK_CATEGORIES,
    RISK_CATEGORY_WEIGHTS,
    RiskAnalysisError,
    summarize_risk_assessment,
)


class WhatIfAnalysisError(ValueError):
    """Raised when a What-if scenario cannot be scored."""


def _bounded_delta(value):
    return max(-20, min(20, round(value)))


def calculate_what_if(baseline_categories, inputs, baseline_budget):
    """Apply documented sensitivity rules to an existing category assessment."""
    try:
        baseline = summarize_risk_assessment(baseline_categories)
    except RiskAnalysisError as exc:
        raise WhatIfAnalysisError(str(exc)) from exc

    baseline_values = {
        item["category"]: item["score"]
        for item in baseline["risk_categories"]
    }

    budget_delta = (
        _bounded_delta(
            (baseline_budget - inputs["scenario_budget"]) / baseline_budget * 20
        )
        if baseline_budget > 0
        else (-20 if inputs["scenario_budget"] > 0 else 0)
    )
    experience_delta = _bounded_delta(
        (inputs["baseline_team_experience"] - inputs["scenario_team_experience"]) * 0.2
    )
    market_delta = _bounded_delta(
        (
            inputs["baseline_market_validation"] - inputs["scenario_market_validation"]
            + inputs["scenario_competition_pressure"] - inputs["baseline_competition_pressure"]
        )
        * 0.1
    )

    category_deltas = {
        "Financial": budget_delta,
        "Market": market_delta,
        "Technical": 0,
        "Operational": experience_delta,
        "Execution": experience_delta,
    }
    scenario_categories = []
    for category in RISK_CATEGORIES:
        original_score = baseline_values[category]
        delta = category_deltas[category]
        scenario_score = max(0, min(100, original_score + delta))
        scenario_categories.append({
            "category": category,
            "original_score": original_score,
            "change": delta,
            "scenario_score": scenario_score,
            "priority_level": (
                "Low" if scenario_score < 40
                else "Medium" if scenario_score < 70
                else "High"
            ),
        })

    total_weight = sum(RISK_CATEGORY_WEIGHTS.values())
    scenario_score = round(sum(
        item["scenario_score"] * RISK_CATEGORY_WEIGHTS[item["category"]]
        for item in scenario_categories
    ) / total_weight)
    scenario_level = (
        "Low" if scenario_score < 40
        else "Medium" if scenario_score < 70
        else "High"
    )
    overall_change = scenario_score - baseline["overall_risk_score"]

    return {
        "baseline_overall_risk_score": baseline["overall_risk_score"],
        "baseline_risk_level": baseline["risk_level"],
        "scenario_overall_risk_score": scenario_score,
        "scenario_risk_level": scenario_level,
        "overall_score_change": overall_change,
        "impact": (
            "Risk decreased" if overall_change < 0
            else "Risk increased" if overall_change > 0
            else "No overall score change"
        ),
        "category_comparison": scenario_categories,
        "methodology": (
            "Heuristic sensitivity analysis, not a new AI prediction. Budget changes "
            "adjust Financial risk by up to 20 points per 100% relative change; team "
            "experience adjusts Operational and Execution risk by 0.2 points per input "
            "point; market validation and competition pressure jointly adjust Market "
            "risk by 0.1 points per combined input point. Each category adjustment is "
            "capped at 20 points and resulting scores are bounded from 0 to 100. "
            "If the saved project budget is zero, a positive scenario budget reduces "
            "Financial risk by 20 points. Technical risk is unchanged."
        ),
        "disclaimer": (
            "What-if scores are indicative scenario comparisons based on fixed heuristic "
            "adjustments to the saved risk assessment. They are not calibrated forecasts."
        ),
    }
