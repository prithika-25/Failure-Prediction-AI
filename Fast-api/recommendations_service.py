import json

from gemini_service import generate_json


def generate_recommendations(project, swot):
    """Generate practical strategic recommendations grounded in saved project data."""
    swot_context = {
        "strengths": swot.strengths,
        "weaknesses": swot.weaknesses,
        "opportunities": swot.opportunities,
        "threats": swot.threats,
    }
    prompt = f"""
You are a startup and project strategy advisor. Give 4 to 6 practical recommendations
for the project below. Each recommendation must address a SWOT weakness or threat,
or use a strength or opportunity. Do not invent statistics or facts.

Project: {project.project_name}
Type: {project.project_type}
Industry: {project.industry}
Business model: {project.business_model}
Target market: {project.target_market}
Budget: {project.budget}
Description: {project.description}
Objectives: {project.objectives}
SWOT: {json.dumps(swot_context, ensure_ascii=False)}

Return only JSON in this shape:
{{"recommendations":[{{"recommendation_text":"What to do","expected_benefit":"What improves","priority":"High|Medium|Low"}}]}}
"""
    recommendations = generate_json(prompt).get("recommendations")
    priorities = {"High", "Medium", "Low"}
    if not isinstance(recommendations, list) or not recommendations:
        raise ValueError("Gemini returned no recommendations")
    for item in recommendations:
        if not isinstance(item, dict) or not all(
            item.get(key) for key in ("recommendation_text", "expected_benefit", "priority")
        ):
            raise ValueError("Gemini returned an incomplete recommendation")
        if item["priority"] not in priorities:
            raise ValueError(f"Invalid recommendation priority: {item['priority']}")
    return recommendations
