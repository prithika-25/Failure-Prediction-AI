import json
import os

from gemini_service import get_gemini_client


def generate_mitigations(project, risks):
    """Create practical mitigation strategies for the highest-priority risks."""
    if not risks:
        raise ValueError("No high-priority risks are available for mitigation.")

    risk_context = [
        {
            "category": risk.risk_category,
            "score": risk.risk_score,
            "priority": risk.priority_level,
            "description": risk.risk_description,
        }
        for risk in risks
    ]
    prompt = f"""
Create one practical mitigation strategy for each supplied high-priority startup risk.
Use only the supplied project facts. Each strategy must say what to reduce, a concrete
action, and how the team can tell whether the action helped. Do not invent facts.

Project: {project.project_name}
Industry: {project.industry}
Target market: {project.target_market}
Budget: {project.budget}
Objectives: {project.objectives}
High-priority risks: {json.dumps(risk_context, ensure_ascii=False)}

Return only JSON in this shape:
{{"mitigations":[{{"risk_category":"Market","mitigation_strategy":"...","expected_impact":"..."}}]}}
"""
    response = get_gemini_client().models.generate_content(
        model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        contents=prompt,
        config={"response_mime_type": "application/json"},
    )
    payload = json.loads(response.text)
    items = payload.get("mitigations") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        raise ValueError("Gemini returned an invalid mitigation response.")

    by_category = {risk.risk_category: risk for risk in risks}
    validated = []
    for item in items:
        if not isinstance(item, dict):
            continue
        category = item.get("risk_category")
        strategy = item.get("mitigation_strategy")
        impact = item.get("expected_impact")
        if category not in by_category or not isinstance(strategy, str) or not strategy.strip():
            continue
        if not isinstance(impact, str) or not impact.strip():
            continue
        validated.append({
            "risk": by_category[category],
            "mitigation_strategy": strategy.strip(),
            "expected_impact": impact.strip(),
        })

    if len(validated) != len(by_category):
        raise ValueError("Gemini did not return a mitigation for every high-priority risk.")
    return validated
