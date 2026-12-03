import json

from gemini_service import generate_json


PHASE_KEYS = (
    "phase_number",
    "title",
    "objectives",
    "actions",
    "expected_outcomes",
    "priority",
    "timeline",
)
PRIORITIES = {"high": "High", "medium": "Medium", "low": "Low"}


def _string_list(value, field_name):
    if not isinstance(value, list):
        raise ValueError(f"Roadmap {field_name} must be a list.")
    items = [item.strip() for item in value if isinstance(item, str) and item.strip()]
    if not items:
        raise ValueError(f"Roadmap {field_name} must contain at least one item.")
    return items


def _validate_roadmap(payload):
    if not isinstance(payload, dict):
        raise ValueError("Gemini returned an invalid roadmap response.")

    summary = payload.get("roadmap_summary")
    phases = payload.get("phases")
    if not isinstance(summary, str) or not summary.strip():
        raise ValueError("Roadmap summary is missing.")
    if not isinstance(phases, list) or not 3 <= len(phases) <= 5:
        raise ValueError("Roadmap must contain 3 to 5 phases.")

    validated_phases = []
    for index, phase in enumerate(phases, start=1):
        if not isinstance(phase, dict):
            raise ValueError(f"Roadmap phase {index} must be an object.")
        missing = [key for key in PHASE_KEYS if key not in phase]
        if missing:
            raise ValueError(f"Roadmap phase {index} is missing: {', '.join(missing)}.")

        title = phase["title"]
        timeline = phase["timeline"]
        priority = phase["priority"]
        if not isinstance(title, str) or not title.strip():
            raise ValueError(f"Roadmap phase {index} needs a title.")
        if not isinstance(timeline, str) or not timeline.strip():
            raise ValueError(f"Roadmap phase {index} needs a timeline.")
        if not isinstance(priority, str) or priority.strip().lower() not in PRIORITIES:
            raise ValueError(f"Roadmap phase {index} priority must be High, Medium, or Low.")

        validated_phases.append({
            "phase_number": index,
            "title": title.strip(),
            "objectives": _string_list(phase["objectives"], "objectives"),
            "actions": _string_list(phase["actions"], "actions"),
            "expected_outcomes": _string_list(phase["expected_outcomes"], "expected outcomes"),
            "priority": PRIORITIES[priority.strip().lower()],
            "timeline": timeline.strip(),
        })

    return {
        "roadmap_summary": summary.strip(),
        "total_phases": len(validated_phases),
        "phases": validated_phases,
    }


def generate_improvement_roadmap(project, risk_rows, prediction, swot, feasibility, mitigation_rows):
    """Generate ordered project improvement phases from saved M3 analyses."""
    project_data = {
        "project_name": project.project_name,
        "project_type": project.project_type,
        "industry": project.industry,
        "business_model": project.business_model,
        "budget": project.budget,
        "target_market": project.target_market,
        "description": project.description,
        "objectives": project.objectives,
    }
    risk_data = {
        "overall_risk_score": prediction.overall_risk_score,
        "risk_level": prediction.risk_level,
        "success_probability": prediction.success_probability,
        "category_risks": [
            {
                "category": row.risk_category,
                "score": row.risk_score,
                "priority": row.priority_level,
                "evidence": row.risk_description,
            }
            for row in risk_rows
        ],
    }
    swot_data = {
        "strengths": swot.strengths,
        "weaknesses": swot.weaknesses,
        "opportunities": swot.opportunities,
        "threats": swot.threats,
    }
    feasibility_data = {
        "feasibility_score": feasibility.feasibility_score,
        "feasibility_level": feasibility.feasibility_level,
        "explanation": feasibility.explanation,
    }
    mitigation_data = [
        {
            "risk_category": row.risk_category,
            "priority": row.priority_level,
            "risk": row.risk_description,
            "strategy": row.mitigation_strategy,
            "expected_impact": row.expected_impact,
        }
        for row in mitigation_rows
    ]

    prompt = f"""
Create a practical project improvement roadmap with 3 to 5 ordered phases.
Base the phases on the supplied risk assessment, SWOT, feasibility, and mitigation
strategies. Use only the supplied facts. Do not invent statistics, dependencies,
or outcomes. Keep actions specific and suitable for the stated project budget.

Project details:
{json.dumps(project_data, ensure_ascii=False)}

Risk assessment:
{json.dumps(risk_data, ensure_ascii=False)}

SWOT analysis:
{json.dumps(swot_data, ensure_ascii=False)}

Feasibility assessment:
{json.dumps(feasibility_data, ensure_ascii=False)}

Risk mitigation strategies:
{json.dumps(mitigation_data, ensure_ascii=False)}

Return only JSON in this structure:
{{
  "roadmap_summary": "A concise summary",
  "phases": [
    {{
      "phase_number": 1,
      "title": "Phase title",
      "objectives": ["Objective"],
      "actions": ["Action"],
      "expected_outcomes": ["Outcome"],
      "priority": "High",
      "timeline": "Weeks 1-4"
    }}
  ]
}}
"""
    return _validate_roadmap(generate_json(prompt))
