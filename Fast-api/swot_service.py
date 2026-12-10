import json
from gemini_service import generate_json

SWOT_KEYS = ["strengths", "weaknesses", "opportunities", "threats"]


def _points(value, key):
    """Turn a Gemini quadrant into a short list of strings the dashboard can render."""
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.startswith("["):
            try:
                decoded = json.loads(stripped)
            except json.JSONDecodeError:
                decoded = None
            value = decoded if isinstance(decoded, list) else ([stripped] if stripped else [])
        else:
            value = [stripped] if stripped else []
    if not isinstance(value, list):
        raise ValueError(f"Gemini SWOT '{key}' must be a list")
    points = []
    for item in value:
        if isinstance(item, str) and item.strip():
            points.append(item.strip())
        elif isinstance(item, dict):
            text = item.get("text") or item.get("point") or item.get("description") or item.get("item")
            if isinstance(text, str) and text.strip():
                points.append(text.strip())
    if not points:
        raise ValueError(f"Gemini SWOT '{key}' was empty")
    return points[:5]


def generate_swot(project, market):
    """Ask Gemini for a SWOT analysis using the project and its market analysis."""
    if market:
        market_context = json.dumps({
            "market_overview": market.market_overview,
            "target_customers": market.target_customers,
            "market_opportunities": market.market_opportunities,
            "market_challenges": market.market_challenges,
            "competitors": market.competitors,
            "industry_trends": market.industry_trends,
        })
    else:
        market_context = "Market analysis not available yet."

    prompt = f"""
    You are a startup and project strategy analyst.

    Create a SWOT analysis using ONLY the information below.

    Project Name: {project.project_name}
    Project Type: {project.project_type}
    Industry: {project.industry}
    Business Model: {project.business_model}
    Target Market: {project.target_market}
    Budget: {project.budget}
    Description: {project.description}
    Objectives: {project.objectives}
    Known Competitors: {project.competitors}

    Market Analysis:
    {market_context}

    Give 3 to 5 short, specific points for each category.
    Do not invent statistics or facts that are not in the information above.

    Return ONLY valid JSON in this structure:

    {{
        "strengths": ["..."],
        "weaknesses": ["..."],
        "opportunities": ["..."],
        "threats": ["..."]
    }}
    """

    swot = generate_json(prompt)

    missing = [key for key in SWOT_KEYS if key not in swot]
    if missing:
        raise ValueError(f"Gemini response missing: {', '.join(missing)}")

    return {key: _points(swot[key], key) for key in SWOT_KEYS}
