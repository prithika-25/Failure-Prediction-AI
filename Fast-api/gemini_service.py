import json
import os

from dotenv import load_dotenv
from google import genai

load_dotenv()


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


def generate_market_analysis(project):
    client = get_gemini_client()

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

    response = client.models.generate_content(
        model=os.getenv(
            "GEMINI_MODEL",
            "gemini-3.5-flash-lite"
        ),
        contents=prompt,
        config={
            "response_mime_type": "application/json"
        }
    )

    try:
        analysis = json.loads(response.text)
    except json.JSONDecodeError as exc:
        raise ValueError("Market analysis returned invalid JSON") from exc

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