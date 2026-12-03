"""Financial planning and project expansion recommendation service."""

import json
import os
import re
from typing import Any, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from dotenv import load_dotenv

from gemini_service import get_gemini_client

load_dotenv()

OPENROUTER_CHAT_COMPLETIONS_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_OPENROUTER_MODEL = "openai/gpt-4o-mini"
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"

PLACEHOLDER_KEYS = {
    "your_api_key_here",
    "your_openrouter_api_key_here",
}

GROWTH_SUBKEYS = (
    "user_acquisition",
    "target_market_expansion",
    "feature_improvements",
    "growth_potential_ideas",
)


class FinancialPlanError(ValueError):
    """Raised when financial plan generation or validation fails."""


def _clean_text(value: Any, default: str = "Not specified") -> str:
    """Return a trimmed string or a safe default when missing."""
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default


def _parse_positive_budget(value: Any) -> Optional[float]:
    """Return a positive float budget or None when unavailable or zero."""
    if value is None or isinstance(value, bool):
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    return round(numeric, 2) if numeric > 0 else None


def _is_configured_key(raw_value: Optional[str]) -> bool:
    """Check that an API key is present and not an example placeholder."""
    if not raw_value:
        return False
    cleaned = raw_value.strip()
    return bool(cleaned) and cleaned not in PLACEHOLDER_KEYS


def _strip_json_fences(raw_text: str) -> str:
    """Remove optional Markdown code fences around a JSON payload."""
    cleaned = raw_text.strip()
    fence_match = re.match(r"^```(?:json)?\s*\n?(.*?)\n?```$", cleaned, re.DOTALL | re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


def _require_string_list(container: dict[str, Any], field_name: str) -> list[str]:
    """Validate that a dictionary field contains a non-empty list of strings."""
    items = container.get(field_name)
    if not isinstance(items, list) or not items:
        raise FinancialPlanError(f"'{field_name}' must be a non-empty list of strings.")

    cleaned_items: list[str] = []
    for item in items:
        if not isinstance(item, str) or not item.strip():
            raise FinancialPlanError(f"Each entry in '{field_name}' must be a non-empty string.")
        cleaned_items.append(item.strip())
    return cleaned_items


def _validate_budget_allocation(
    raw_items: Any,
    positive_budget: Optional[float],
) -> list[dict[str, Any]]:
    """Validate activity-level budget allocations and compute dollar amounts."""
    if not isinstance(raw_items, list) or not raw_items:
        raise FinancialPlanError("'budget_allocation' must be a non-empty list.")

    validated: list[dict[str, Any]] = []
    total_percentage = 0.0

    for item in raw_items:
        if not isinstance(item, dict):
            raise FinancialPlanError("Each 'budget_allocation' entry must be a JSON object.")

        category = item.get("category")
        if not isinstance(category, str) or not category.strip():
            raise FinancialPlanError("Each 'budget_allocation' entry needs a non-empty 'category'.")

        percentage = item.get("percentage")
        if (
            isinstance(percentage, bool)
            or not isinstance(percentage, (int, float))
            or not 0.0 <= float(percentage) <= 100.0
        ):
            raise FinancialPlanError(
                f"Budget percentage for '{category.strip()}' must be a number between 0 and 100."
            )

        rationale = item.get("rationale")
        if not isinstance(rationale, str) or not rationale.strip():
            raise FinancialPlanError(
                f"Budget allocation for '{category.strip()}' needs a non-empty 'rationale'."
            )

        pct_value = round(float(percentage), 2)
        total_percentage += pct_value
        estimated_amount = (
            round(positive_budget * (pct_value / 100.0), 2)
            if positive_budget is not None
            else None
        )

        validated.append(
            {
                "category": category.strip(),
                "percentage": pct_value,
                "estimated_amount": estimated_amount,
                "rationale": rationale.strip(),
            }
        )

    if total_percentage <= 0.0 or total_percentage > 100.5:
        raise FinancialPlanError(
            "Total 'budget_allocation' percentages must be greater than 0 and not exceed 100%."
        )

    return validated


def validate_financial_plan_response(
    response_text: str,
    positive_budget: Optional[float] = None,
) -> dict[str, Any]:
    """Parse and validate structured financial plan and expansion JSON output."""
    if not isinstance(response_text, str) or not response_text.strip():
        raise FinancialPlanError("AI provider returned an empty financial plan response.")

    try:
        payload = json.loads(_strip_json_fences(response_text))
    except (json.JSONDecodeError, TypeError) as exc:
        raise FinancialPlanError("Financial plan generation returned invalid JSON.") from exc

    if not isinstance(payload, dict):
        raise FinancialPlanError("Financial plan response must be a JSON object.")

    raw_plan = payload.get("financial_plan")
    if not isinstance(raw_plan, dict):
        raise FinancialPlanError("'financial_plan' must be a JSON object.")

    overview = raw_plan.get("overview")
    if not isinstance(overview, str) or not overview.strip():
        raise FinancialPlanError("'financial_plan.overview' must be a non-empty string.")
    plan_suggestions = _require_string_list(raw_plan, "suggestions")
    business_strategy_plan = _require_string_list(raw_plan, "business_strategy_plan")

    budget_allocation = _validate_budget_allocation(
        payload.get("budget_allocation"),
        positive_budget,
    )

    raw_growth = payload.get("growth_recommendations")
    if not isinstance(raw_growth, dict):
        raise FinancialPlanError("'growth_recommendations' must be a JSON object.")

    growth_recommendations = {
        subkey: _require_string_list(raw_growth, subkey)
        for subkey in GROWTH_SUBKEYS
    }

    return {
        "financial_plan": {
            "overview": overview.strip(),
            "suggestions": plan_suggestions,
            "business_strategy_plan": business_strategy_plan,
        },
        "budget_allocation": budget_allocation,
        "cost_reduction_suggestions": _require_string_list(payload, "cost_reduction_suggestions"),
        "funding_suggestions": _require_string_list(payload, "funding_suggestions"),
        "revenue_generation_ideas": _require_string_list(payload, "revenue_generation_ideas"),
        "project_expansion_opportunities": _require_string_list(
            payload, "project_expansion_opportunities"
        ),
        "growth_recommendations": growth_recommendations,
    }


def _build_prompt(project: Any, market: Any = None) -> str:
    """Construct a grounded prompt using available project and market details."""
    positive_budget = _parse_positive_budget(getattr(project, "budget", None))
    budget_text = (
        f"{positive_budget:,.2f}"
        if positive_budget is not None
        else "Not specified (assume lean/bootstrapped planning and provide percentage allocations)"
    )

    market_context = "No market analysis available."
    if market is not None:
        market_context = json.dumps(
            {
                "market_overview": getattr(market, "market_overview", None),
                "target_customers": getattr(market, "target_customers", None),
                "market_opportunities": getattr(market, "market_opportunities", None),
                "market_challenges": getattr(market, "market_challenges", None),
                "industry_trends": getattr(market, "industry_trends", None),
            },
            ensure_ascii=True,
        )

    return f"""
You are an expert startup financial strategist and growth advisor.
Generate a business strategy plan, financial planning, budget allocation, cost
optimization, funding, revenue, and project expansion recommendations using ONLY the
project details below.
Do not invent fake financial figures, market statistics, or unverified facts. When a
project field is marked "Not specified", acknowledge the gap safely and give realistic,
stage-appropriate recommendations.

Project Details:
- Project Name: {_clean_text(getattr(project, "project_name", None))}
- Project Type: {_clean_text(getattr(project, "project_type", None))}
- Industry: {_clean_text(getattr(project, "industry", None))}
- Business Model: {_clean_text(getattr(project, "business_model", None))}
- Available Budget: {budget_text}
- Target Market: {_clean_text(getattr(project, "target_market", None))}
- Description: {_clean_text(getattr(project, "description", None))}
- Objectives: {_clean_text(getattr(project, "objectives", None))}
- Known Competitors: {_clean_text(getattr(project, "competitors", None))}

Latest Market Context:
{market_context}

Requirements:
1. financial_plan: Provide a concise financial overview, 3 to 5 actionable financial suggestions, and a business_strategy_plan containing 4 to 6 ordered steps. The steps should cover positioning, validation, delivery, and growth where relevant, and should be tailored to the project's objectives.
2. budget_allocation: Provide 4 to 6 key project activity categories (e.g., Product Development, Marketing & User Acquisition, Operations & Infrastructure, Contingency Reserve) whose percentages total 100.
3. cost_reduction_suggestions: Provide 3 to 5 specific cost-saving strategies.
4. funding_suggestions: Provide 3 to 5 suitable funding approaches.
5. revenue_generation_ideas: Provide 3 to 5 monetization or revenue-stream ideas aligned with the business model.
6. project_expansion_opportunities: Provide 3 to 5 strategic expansion opportunities.
7. growth_recommendations:
   - user_acquisition: 3 to 4 ways to reach more users.
   - target_market_expansion: 3 to 4 target market expansion ideas.
   - feature_improvements: 3 to 4 feature improvement opportunities.
   - growth_potential_ideas: 3 to 4 ideas for increasing long-term growth potential.

Return ONLY valid JSON matching this exact structure:
{{
  "financial_plan": {{
    "overview": "Concise financial planning summary",
     "suggestions": ["Suggestion 1", "Suggestion 2", "Suggestion 3"],
     "business_strategy_plan": ["Step 1: ...", "Step 2: ...", "Step 3: ...", "Step 4: ..."]
  }},
  "budget_allocation": [
    {{
      "category": "Product Development",
      "percentage": 40,
      "rationale": "Why this allocation fits the project"
    }}
  ],
  "cost_reduction_suggestions": ["Cost saving 1", "Cost saving 2", "Cost saving 3"],
  "funding_suggestions": ["Funding approach 1", "Funding approach 2", "Funding approach 3"],
  "revenue_generation_ideas": ["Revenue idea 1", "Revenue idea 2", "Revenue idea 3"],
  "project_expansion_opportunities": ["Expansion 1", "Expansion 2", "Expansion 3"],
  "growth_recommendations": {{
    "user_acquisition": ["User growth 1", "User growth 2", "User growth 3"],
    "target_market_expansion": ["Market expansion 1", "Market expansion 2", "Market expansion 3"],
    "feature_improvements": ["Feature idea 1", "Feature idea 2", "Feature idea 3"],
    "growth_potential_ideas": ["Growth potential 1", "Growth potential 2", "Growth potential 3"]
  }}
}}
"""


def _call_openrouter(prompt: str) -> str:
    """Invoke the configured OpenRouter chat completion model."""
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    model = os.getenv("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL).strip()
    if not model:
        raise FinancialPlanError("Set OPENROUTER_MODEL to a valid OpenRouter model ID.")

    request_body = json.dumps(
        {
            "model": model,
            "temperature": 0.2,
            "max_tokens": 1800,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a startup financial advisor. "
                        "Return only the valid JSON object requested by the user."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
        }
    ).encode("utf-8")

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
        raise FinancialPlanError(
            f"OpenRouter financial plan generation failed (HTTP {exc.code}): {error_message}"
        ) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise FinancialPlanError(f"Could not reach OpenRouter: {exc}") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise FinancialPlanError("OpenRouter returned an invalid JSON response.") from exc

    try:
        content = response_payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise FinancialPlanError("OpenRouter response did not contain a completion.") from exc

    if not isinstance(content, str):
        raise FinancialPlanError("OpenRouter returned an unexpected completion format.")
    return content


def _call_gemini(prompt: str) -> str:
    """Invoke the configured Gemini client from gemini_service."""
    try:
        client = get_gemini_client()
        response = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL),
            contents=prompt,
            config={"response_mime_type": "application/json"},
        )
    except Exception as exc:
        raise FinancialPlanError(f"Gemini financial plan generation failed: {exc}") from exc

    text = getattr(response, "text", None)
    if not isinstance(text, str) or not text.strip():
        raise FinancialPlanError("Gemini returned an empty financial plan response.")
    return text


def generate_financial_plan(project: Any, market: Any = None) -> dict[str, Any]:
    """Generate structured financial planning and expansion recommendations."""
    if project is None:
        raise FinancialPlanError("Project information is required to generate a financial plan.")

    prompt = _build_prompt(project, market)
    positive_budget = _parse_positive_budget(getattr(project, "budget", None))

    if _is_configured_key(os.getenv("OPENROUTER_API_KEY")):
        raw_response = _call_openrouter(prompt)
    elif _is_configured_key(os.getenv("GEMINI_API_KEY")):
        raw_response = _call_gemini(prompt)
    else:
        raise FinancialPlanError(
            "No AI provider is configured. Set OPENROUTER_API_KEY or GEMINI_API_KEY in Fast-api/.env."
        )

    return validate_financial_plan_response(raw_response, positive_budget=positive_budget)
