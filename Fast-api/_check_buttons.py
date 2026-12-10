import json
import requests

BASE = "http://127.0.0.1:8000"
PROJECT = 1


def summarize(name, response):
    text = response.text[:500].replace("\n", " ")
    print(f"\n== {name} {response.status_code} ==")
    try:
        body = response.json()
    except ValueError:
        print(text)
        return None
    if response.status_code >= 400:
        print(body.get("detail", text) if isinstance(body, dict) else text)
        return None
    return body


def main():
    checks = []

    market = summarize("Market analysis", requests.post(f"{BASE}/projects/{PROJECT}/market-analysis", timeout=180))
    checks.append(("Market analysis", bool(market and market.get("analysis", {}).get("market_overview"))))

    swot = summarize("SWOT", requests.post(f"{BASE}/projects/{PROJECT}/swot", timeout=180))
    checks.append(("SWOT", bool(swot and all(swot.get(key) for key in ("strengths", "weaknesses", "opportunities", "threats")))))

    risk = summarize("Risk assessment", requests.post(f"{BASE}/projects/{PROJECT}/risk-assessment", timeout=180))
    checks.append(("Risk assessment", bool(risk and risk.get("overall_risk_score") is not None and risk.get("risk_categories"))))

    feasibility = summarize("Feasibility", requests.post(f"{BASE}/projects/{PROJECT}/feasibility", timeout=60))
    checks.append(("Feasibility", bool(feasibility)))

    recommendations = summarize("Strategic recommendations", requests.post(f"{BASE}/projects/{PROJECT}/recommendations", timeout=180))
    checks.append(("Strategic recommendations", bool(recommendations and recommendations.get("recommendations"))))

    financial = summarize("Financial plan", requests.post(f"{BASE}/projects/{PROJECT}/financial-plan", timeout=180))
    checks.append((
        "Financial plan",
        bool(financial and financial.get("budget_allocation") and financial.get("project_expansion_opportunities") and financial.get("growth_recommendations")),
    ))

    mitigation = summarize("Risk mitigation", requests.post(f"{BASE}/projects/{PROJECT}/mitigation", timeout=180))
    checks.append(("Risk mitigation", isinstance(mitigation, list) and len(mitigation) > 0))

    agents = summarize(
        "LangChain agents",
        requests.post(
            f"{BASE}/projects/{PROJECT}/agent-analysis",
            json={
                "code_sample": (
                    "def missed_visit_rate(booked, missed):\n"
                    "    if booked <= 0:\n"
                    "        return 0\n"
                    "    return missed / booked\n"
                ),
                "calculations": ["50000 / 10", "1000 * 12"],
            },
            timeout=240,
        ),
    )
    math_items = ((agents or {}).get("math") or {}).get("calculations") or []
    checks.append((
        "LangChain agents",
        bool(agents and agents.get("research") and agents.get("code_analysis") and len(math_items) == 2),
    ))

    report = requests.get(f"{BASE}/projects/{PROJECT}/report", timeout=30)
    report_body = report.json() if report.ok else {}
    print("\n== Report", report.status_code, "==")
    print("report swot", bool(report_body.get("swot")))
    print("report recommendations", len(report_body.get("recommendations") or []))
    print("report mitigations", len(report_body.get("mitigations") or []))

    print("\n== CHECKLIST ==")
    for name, ok in checks:
        print(("PASS" if ok else "FAIL"), name)
        if name == "Risk assessment" and risk:
            print("  score", risk.get("overall_risk_score"), risk.get("risk_level"), "success", risk.get("success_probability"))
        if name == "Financial plan" and financial:
            print("  keys", sorted(financial.keys()))
        if name == "LangChain agents" and agents:
            print("  math", math_items)
            print("  research", str(agents.get("research"))[:160].replace("\n", " "))
            print("  code", str(agents.get("code_analysis"))[:160].replace("\n", " "))


if __name__ == "__main__":
    main()
