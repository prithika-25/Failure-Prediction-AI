import json
import os

from dotenv import load_dotenv
from google import genai

load_dotenv()

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
FALLBACK_GEMINI_MODELS = ("gemini-3.5-flash-lite", "gemini-3.8-flash")


def get_gemini_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not configured.")
    return genai.Client(api_key=api_key)


def _model_candidates():
    configured = os.getenv("GEMINI_MODEL", "").strip()
    names = []
    for name in (configured, DEFAULT_GEMINI_MODEL, *FALLBACK_GEMINI_MODELS):
        if name and name not in names:
            names.append(name)
    return names


def _retryable_model_error(exc):
    message = str(exc).upper()
    return any(
        token in message
        for token in ("503", "429", "404", "UNAVAILABLE", "NOT_FOUND", "HIGH DEMAND", "RESOURCE_EXHAUSTED")
    )


def _strip_json_fences(text):
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        if "```" in cleaned:
            cleaned = cleaned[: cleaned.rfind("```")]
    return cleaned.strip()


def generate_json(prompt):
    """Call Gemini and return a JSON object, trying a fallback model when the first is unavailable."""
    client = get_gemini_client()
    errors = []
    for model in _model_candidates():
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config={"response_mime_type": "application/json"},
            )
            payload = json.loads(_strip_json_fences(getattr(response, "text", "")))
            if not isinstance(payload, dict):
                raise ValueError("Gemini response was not a JSON object")
            return payload
        except Exception as exc:
            errors.append(f"{model}: {exc}")
            if _retryable_model_error(exc):
                continue
            break
    raise RuntimeError("Gemini request failed. " + " | ".join(errors))


def generate_market_analysis(project):
    prompt = f"""
    You are an expert market research analyst.

    Analyse the following startup/project idea.

    Project Name: {project.project_name}

    Industry: {project.industry}

    Business Model: {project.business_model}

    Target Market: {project.target_market}

    Budget: {project.budget}

    Description: {project.description}

    Objectives: {project.objectives}

    Existing Competitors: {project.competitors}

    Generate a detailed market analysis.

    Return ONLY valid JSON using this structure:

    {{
        "market_overview": "Market overview",
        "target_customers": "Target customers",
        "market_opportunities": [
            "Opportunity 1",
            "Opportunity 2"
        ],
        "market_challenges": [
            "Challenge 1",
            "Challenge 2"
        ],
        "competitors": [
            {{
                "name": "Competitor name",
                "product": "Product description",
                "comparison": "Comparison with our project"
            }}
        ],
        "industry_trends": [
            "Trend 1",
            "Trend 2"
        ]
    }}

    Do not invent market statistics or competitor facts.
    If information is unavailable, clearly mention that.
    """

    return generate_json(prompt)