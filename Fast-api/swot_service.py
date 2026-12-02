import json
import os

from gemini_service import get_gemini_client

SWOT_KEYS = ["strengths", "weaknesses", "opportunities", "threats"]


def generate_swot(project, market):
    """Ask Gemini for a SWOT analysis using the project and its market analysis."""
    client = get_gemini_client()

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

    response = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        contents=prompt,
        config={"response_mime_type": "application/json"}
    )

    swot = json.loads(response.text)

    missing = [key for key in SWOT_KEYS if key not in swot]
    if missing:
        raise ValueError(f"Gemini response missing: {', '.join(missing)}")

    return swot
    