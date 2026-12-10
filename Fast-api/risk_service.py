import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from dotenv import load_dotenv
from google import genai

load_dotenv()

RISK_CATEGORIES = (
    "Financial",
    "Market",
    "Technical",
    "Operational",
    "Execution",
)

RISK_CATEGORY_WEIGHTS = {
    category: 0.2
    for category in RISK_CATEGORIES
}


class RiskAnalysisError(ValueError):
    """Raised when AI risk analysis cannot produce a valid assessment."""


DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
OPENROUTER_CHAT_COMPLETIONS_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_OPENROUTER_MODEL = "openai/gpt-4o-mini"


def _risk_band(score):
    if score < 40:
        return "Low"
    if score < 70:
        return "Medium"
    return "High"


def summarize_risk_assessment(category_results):
    """Compute consistent scores and factors from validated category results.

    Success probability is a simple demo estimate: 100 minus overall risk.
    It is not a calibrated forecast or a trained prediction model.
    """
    if not isinstance(category_results, list):
        raise RiskAnalysisError("Risk results must be a list.")

    ordered = {}
    for item in category_results:
        if not isinstance(item, dict):
            raise RiskAnalysisError("Each risk entry must be a JSON object.")

        category = item.get("category")
        if category not in RISK_CATEGORIES:
            raise RiskAnalysisError(f"Unexpected risk category: {category!r}.")
        if category in ordered:
            raise RiskAnalysisError(f"Duplicate risk category: {category}.")

        score = item.get("score")
        if isinstance(score, bool) or not isinstance(score, int) or not 0 <= score <= 100:
            raise RiskAnalysisError(f"Score for {category} must be an integer from 0 to 100.")

        description = item.get("description")
        if not isinstance(description, str) or not description.strip():
            raise RiskAnalysisError(f"Description for {category} must be a non-empty string.")

        ordered[category] = {
            "category": category,
            "score": score,
            "description": description.strip(),
        }

    if set(ordered) != set(RISK_CATEGORIES):
        raise RiskAnalysisError("Risk results must contain each of the five required categories exactly once.")

    weight_total = sum(RISK_CATEGORY_WEIGHTS.values())
    overall_score = round(sum(
        ordered[category]["score"] * RISK_CATEGORY_WEIGHTS[category]
        for category in RISK_CATEGORIES
    ) / weight_total)

    risk_categories = []
    for category in RISK_CATEGORIES:
        item = ordered[category]
        risk_categories.append({
            "category": category,
            "score": item["score"],
            "priority_level": _risk_band(item["score"]),
            "description": item["description"],
        })

    category_order = {category: index for index, category in enumerate(RISK_CATEGORIES)}
    key_risk_factors = sorted(
        risk_categories,
        key=lambda item: (-item["score"], category_order[item["category"]]),
    )[:3]
    success_probability = 100 - overall_score

    return {
        "overall_risk_score": overall_score,
        "risk_level": _risk_band(overall_score),
        "success_probability": success_probability,
        "success_label": _risk_band(success_probability),
        "risk_categories": risk_categories,
        "key_risk_factors": key_risk_factors,
        "disclaimer": (
            "Success probability is calculated as 100 minus the heuristic risk score. "
            "It is not a calibrated forecast or a probability from a trained model."
        ),
    }


def _validate_risk_response(response_text):
    try:
        payload = json.loads(response_text)
    except (json.JSONDecodeError, TypeError) as exc:
        raise RiskAnalysisError("Risk analysis returned invalid JSON.") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("risks"), list):
        raise RiskAnalysisError("Risk analysis must return a JSON object with a 'risks' list.")

    results = {}
    for item in payload["risks"]:
        if not isinstance(item, dict):
            raise RiskAnalysisError("Each risk entry must be a JSON object.")

        category = item.get("category")
        if category not in RISK_CATEGORIES:
            raise RiskAnalysisError(f"Unexpected risk category: {category!r}.")
        if category in results:
            raise RiskAnalysisError(f"Duplicate risk category: {category}.")

        score = item.get("score")
        if isinstance(score, float) and score.is_integer():
            score = int(score)
        if isinstance(score, bool) or not isinstance(score, int) or not 0 <= score <= 100:
            raise RiskAnalysisError(f"Score for {category} must be an integer from 0 to 100.")

        description = item.get("description")
        if not isinstance(description, str) or not description.strip():
            raise RiskAnalysisError(f"Description for {category} must be a non-empty string.")

        results[category] = {
            "category": category,
            "score": score,
            "description": description.strip(),
        }

    if set(results) != set(RISK_CATEGORIES):
        missing = sorted(set(RISK_CATEGORIES) - set(results))
        raise RiskAnalysisError(
            "Risk analysis must contain all five required categories. "
            f"Missing: {', '.join(missing)}."
        )

    return [results[category] for category in RISK_CATEGORIES]


def _build_prompt(project, market):
    market_context = "No market analysis is available."
    if market is not None:
        market_context = json.dumps({
            "market_overview": market.market_overview,
            "target_customers": market.target_customers,
            "market_opportunities": market.market_opportunities,
            "market_challenges": market.market_challenges,
            "competitors": market.competitors,
            "industry_trends": market.industry_trends,
        }, ensure_ascii=True)

    return f"""
You are a consistent project risk assessor. Evaluate risk, not project quality.
Use only the project information and market analysis supplied below. Do not invent
facts. Missing or unvalidated evidence should be considered when scoring, and
explained briefly in the category description.

Use this fixed 0-100 rubric for every category:
- 0-19: Low risk; evidence indicates the risk is controlled.
- 20-39: Manageable risk; limited gaps or uncertainty.
- 40-69: Moderate risk; material uncertainty or incomplete mitigation.
- 70-89: High risk; major unresolved exposure.
- 90-100: Critical risk; severe exposure or no credible mitigation described.
Higher scores always mean higher risk. Apply the same rubric consistently.

Assess exactly these five categories:
- Financial: budget adequacy, cost/revenue assumptions, funding and financial runway.
- Market: customer-demand evidence, target-market clarity, competition and market fit.
- Technical: implementation complexity, technology, data, security and integration risks.
- Operational: resources, processes, suppliers and ability to operate the solution.
- Execution: scope, timeline, milestones, team capability and delivery assumptions.

Project:
Name: {project.project_name}
Type: {project.project_type}
Industry: {project.industry}
Business model: {project.business_model}
Target market: {project.target_market}
Budget: {project.budget}
Description: {project.description}
Objectives: {project.objectives}
Known competitors: {project.competitors}

Latest market analysis:
{market_context}

Return only JSON in this exact structure. Include each category once, with an
integer score from 0 to 100 and one concise evidence-based description:
{{
  "risks": [
    {{"category": "Financial", "score": 0, "description": "Reason for score"}},
    {{"category": "Market", "score": 0, "description": "Reason for score"}},
    {{"category": "Technical", "score": 0, "description": "Reason for score"}},
    {{"category": "Operational", "score": 0, "description": "Reason for score"}},
    {{"category": "Execution", "score": 0, "description": "Reason for score"}}
  ]
}}
"""


def _configured_key(name):
    value = os.getenv(name, "").strip()
    placeholders = {"", "your_api_key_here", "your_openrouter_api_key_here"}
    return value not in placeholders


def _call_gemini(prompt):
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip()
    if not model:
        raise RiskAnalysisError("Set GEMINI_MODEL to a valid Gemini model name.")

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config={
                "system_instruction": (
                    "Assess project risks consistently using the supplied rubric. "
                    "Return only the JSON object requested by the user."
                ),
                "temperature": 0.1,
                "response_mime_type": "application/json",
            },
        )
        content = response.text
    except Exception as exc:
        raise RiskAnalysisError(f"Gemini risk assessment failed: {exc}") from exc

    if not isinstance(content, str) or not content.strip():
        raise RiskAnalysisError("Gemini returned an empty or unexpected response.")
    return content


def _call_openrouter(prompt):
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    model = os.getenv("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL).strip()
    if not model:
        raise RiskAnalysisError("Set OPENROUTER_MODEL to a valid OpenRouter model ID.")

    request_body = json.dumps({
        "model": model,
        "temperature": 0.1,
        "max_tokens": 1200,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Assess project risks consistently using the supplied rubric. "
                    "Return only the JSON object requested by the user."
                ),
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
    }).encode("utf-8")
    request = Request(
        OPENROUTER_CHAT_COMPLETIONS_URL,
        data=request_body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/vangapallysaiushasri/Machine-Learning-System",
            "X-Title": "Failure Prediction AI",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=60) as response:
            response_payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        try:
            error_payload = json.loads(exc.read().decode("utf-8"))
            error_message = error_payload.get("error", {}).get("message", str(exc))
        except (json.JSONDecodeError, AttributeError, UnicodeDecodeError):
            error_message = str(exc)
        raise RiskAnalysisError(
            f"OpenRouter risk assessment failed (HTTP {exc.code}): {error_message}"
        ) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise RiskAnalysisError(f"Could not reach OpenRouter: {exc}") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise RiskAnalysisError("OpenRouter returned an invalid JSON response.") from exc

    try:
        content = response_payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RiskAnalysisError("OpenRouter response did not contain a completion.") from exc
    if not isinstance(content, str):
        raise RiskAnalysisError("OpenRouter returned an unexpected completion format.")
    return content


def generate_risk_assessment(project, market=None):
    """Generate validated category scores and summarize them."""
    use_openrouter = _configured_key("OPENROUTER_API_KEY")
    use_gemini = _configured_key("GEMINI_API_KEY")
    if not use_openrouter and not use_gemini:
        raise RiskAnalysisError(
            "Set OPENROUTER_API_KEY or GEMINI_API_KEY in Fast-api/.env to generate a risk assessment."
        )

    prompt = _build_prompt(project, market)
    content = _call_openrouter(prompt) if use_openrouter else _call_gemini(prompt)

    categories = _validate_risk_response(content)
    return summarize_risk_assessment(categories)
