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


REQUIRED_ANALYSIS_KEYS = {
    "market_overview",
    "target_customers",
    "market_opportunities",
    "market_challenges",
    "competitors",
    "industry_trends",
    "sources",
}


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


def generate_json(prompt, system_instruction=None, temperature=None, client=None):
    """Call Gemini and return a JSON object, trying a fallback model when the first is unavailable."""
    client = client or get_gemini_client()
    config = {"response_mime_type": "application/json"}
    if system_instruction:
        config["system_instruction"] = system_instruction
    if temperature is not None:
        config["temperature"] = temperature

    errors = []
    for model in _model_candidates():
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=config,
            )
            raw_text = getattr(response, "text", "")
            if not isinstance(raw_text, str) or not raw_text.strip():
                raise ValueError("Gemini returned an empty or unexpected response.")
            payload = json.loads(_strip_json_fences(raw_text))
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

    Generate a detailed market and competitor analysis.

    Return ONLY valid JSON using this structure:

    {{
        "market_overview": "Market overview",
        "target_customers": "Target customers",
        "market_opportunities": [
            {{
                "opportunity": "Opportunity description",
                "evidence_type": "verified|estimate|assumption",
                "source_urls": ["https://example.com/source"]
            }}
        ],
        "market_challenges": [
            {{
                "challenge": "Challenge description",
                "evidence_type": "verified|estimate|assumption",
                "source_urls": ["https://example.com/source"]
            }}
        ],
        "competitors": [
            {{
                "name": "Competitor name",
                "website": "https://example.com",
                "product": "Product description",
                "target_segments": ["Target segment"],
                "pricing": "Pricing or 'Not publicly available'",
                "strengths": ["Relevant strength"],
                "weaknesses": ["Relevant weakness"],
                "differentiators": ["Differentiator against our project"],
                "evidence_type": "verified|estimate|assumption",
                "source_urls": ["https://example.com/source"]
            }}
        ],
        "industry_trends": [
            {{
                "trend": "Trend description",
                "evidence_type": "verified|estimate|assumption",
                "source_urls": ["https://example.com/source"]
            }}
        ],
        "sources": [
            {{
                "name": "Source name",
                "url": "https://example.com/source",
                "supports": "Market size, competitor pricing, or trend claim",
                "evidence_type": "verified|estimate|assumption"
            }}
        ]
    }}

    Do not invent market statistics, competitor facts, URLs, or pricing.
    Only mark information as verified when it is supported by a source URL.
    If information is unavailable, use "Not publicly available" and explain that
    in the relevant field. Keep estimates and assumptions clearly labeled.
    """

    analysis = generate_json(prompt)

    if not isinstance(analysis, dict):
        raise ValueError("Market analysis must be a JSON object")

    missing_keys = REQUIRED_ANALYSIS_KEYS - analysis.keys()
    if missing_keys:
        missing = ", ".join(sorted(missing_keys))
        raise ValueError(f"Market analysis is missing required fields: {missing}")

    for field in (
        "market_opportunities",
        "market_challenges",
        "competitors",
        "industry_trends",
        "sources",
    ):
        if not isinstance(analysis[field], list):
            raise ValueError(f"Market analysis field '{field}' must be a list")

    return analysis
