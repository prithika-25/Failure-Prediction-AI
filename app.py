"""Streamlit frontend for the FastAPI Failure Prediction AI backend."""
import csv
import io
import json
import os
import re
from datetime import date
from html import escape

import pandas as pd
import requests
import streamlit as st

import charts


API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")

# Member 2 (Early Warning System) and Member 3 (What-if Analysis & Comprehensive Report) endpoints.
# The frontend auto-detects whether these routes are mounted via /openapi.json.
OPTIONAL_MODULE_ENDPOINTS = {
    "early_warning": {
        "get": "/projects/{project_id}/early-warning",
        "post": "/projects/{project_id}/early-warning",
    },
    "what_if": {
        "get": "/projects/{project_id}/what-if",
        "post": "/projects/{project_id}/what-if",
    },
    "comprehensive_report": {
        "get": "/projects/{project_id}/comprehensive-report",
        "post": "/projects/{project_id}/comprehensive-report",
    },
}

st.set_page_config(page_title="Failure Prediction AI", page_icon="📡", layout="wide", initial_sidebar_state="expanded")
st.markdown(f"<style>{charts.GLOBAL_CSS}</style>", unsafe_allow_html=True)


# --------------------------------------------------------------------------- #
# API helpers
# --------------------------------------------------------------------------- #
def api(method, path, **kwargs):
    """Call the backend and show a useful message for API/network errors."""
    show_errors = kwargs.pop("show_errors", True)
    allow_404 = kwargs.pop("allow_404", False)
    try:
        response = requests.request(method, f"{API_URL}{path}", timeout=kwargs.pop("timeout", 30), **kwargs)
        st.session_state["last_api_status"] = response.status_code
        st.session_state["last_api_detail"] = None
        if response.status_code >= 400:
            try:
                detail = response.json().get("detail", response.text)
            except (ValueError, AttributeError):
                detail = response.text
            st.session_state["last_api_detail"] = detail
            if response.status_code == 404 and allow_404:
                return None
            if show_errors:
                st.error(f"API error {response.status_code}: {detail}")
            return None
        if response.status_code == 204 or not response.content:
            return True
        return response.json()
    except requests.exceptions.RequestException as exc:
        st.session_state["last_api_status"] = None
        st.session_state["last_api_detail"] = str(exc)
        if show_errors:
            st.error(f"Cannot reach the backend at {API_URL}. Start the FastAPI server and try again. ({exc})")
        return None


def show_visual(visual):
    """Draw an SVG chart built in charts.py (st.iframe on current Streamlit, components.html on older ones)."""
    if hasattr(st, "iframe"):
        st.iframe(visual.html, height=visual.height)
    else:
        import streamlit.components.v1 as components
        components.html(visual.html, height=visual.height)


def show_html(markup):
    """Render card markup built in charts.py."""
    if not markup:
        return
    if hasattr(st, "html"):
        st.html(markup)
    else:
        st.markdown(markup, unsafe_allow_html=True)


def finish_analysis_action(project_id, message):
    """Clear cached report data, store a success notice, and rerun."""
    cached_project_report.clear()
    cached_risk_detail.clear()
    cached_backend_paths.clear()
    st.session_state[f"analysis_notice_{project_id}"] = message
    st.rerun()


def show_project_notice(project_id):
    notice = st.session_state.pop(f"analysis_notice_{project_id}", None)
    if notice:
        st.success(notice)


@st.cache_data(ttl=30, show_spinner=False)
def cached_project_report(api_url, project_id):
    """Fetch report data for dashboard filters without repeating requests per rerun."""
    try:
        response = requests.get(f"{api_url}/projects/{project_id}/report", timeout=8)
        return response.json() if response.ok else {}
    except requests.RequestException:
        return {}


@st.cache_data(ttl=30, show_spinner=False)
def cached_risk_detail(api_url, project_id):
    """Per-category risk scores for the dashboard heatmap."""
    try:
        response = requests.get(f"{api_url}/projects/{project_id}/risk-assessment", timeout=8)
        return response.json() if response.ok else {}
    except requests.RequestException:
        return {}


def get_saved_market(project_id):
    """Return the latest saved market analysis dict, if any."""
    results = api("GET", f"/projects/{project_id}/market-analysis", allow_404=True, show_errors=False)
    if isinstance(results, list) and results:
        return results[-1]
    if isinstance(results, dict):
        return results
    return None


def get_saved_risk(project_id):
    """Risk is optional until the user generates the first assessment."""
    return api("GET", f"/projects/{project_id}/risk-assessment", allow_404=True, show_errors=False)


def get_saved_swot(project_id):
    return api("GET", f"/projects/{project_id}/swot", allow_404=True, show_errors=False)


def get_saved_feasibility(project_id):
    """Feasibility is optional until a risk assessment has been generated."""
    return api("GET", f"/projects/{project_id}/feasibility", allow_404=True, show_errors=False)


def get_saved_recommendations(project_id):
    return api("GET", f"/projects/{project_id}/recommendations", allow_404=True, show_errors=False)


def get_saved_financial_plan(project_id):
    return api("GET", f"/projects/{project_id}/financial-plan", allow_404=True, show_errors=False)


def get_saved_mitigations(project_id):
    return api("GET", f"/projects/{project_id}/mitigation", allow_404=True, show_errors=False)


def get_saved_roadmap(project_id):
    return api("GET", f"/projects/{project_id}/roadmap", allow_404=True, show_errors=False)


def get_saved_agent_analysis(project_id):
    return api("GET", f"/projects/{project_id}/agent-analysis", allow_404=True, show_errors=False)


def get_saved_report(project_id):
    return api("GET", f"/projects/{project_id}/report", allow_404=True, show_errors=False) or {}


@st.cache_data(ttl=30, show_spinner=False)
def cached_backend_paths(api_url):
    """Discover mounted FastAPI route paths via /openapi.json so optional M2/M3 routes fail gracefully."""
    try:
        response = requests.get(f"{api_url}/openapi.json", timeout=5)
        if response.ok:
            paths = response.json().get("paths") or {}
            return sorted({re.sub(r"\{[^}]+\}", "{project_id}", p) for p in paths.keys()})
    except requests.RequestException:
        pass
    return []


def backend_has_route(path_template):
    return path_template in cached_backend_paths(API_URL)


def get_optional_module_data(module_key, project_id, report=None):
    """Return (data, is_connected) for Member 2 / Member 3 modules based on live backend routes."""
    report = report or {}
    report_keys = {
        "early_warning": ("early_warning", "early_warning_system"),
        "what_if": ("what_if_analysis", "what_if"),
    }.get(module_key, ())

    for key in report_keys:
        if report.get(key) is not None:
            return report.get(key), True

    cfg = OPTIONAL_MODULE_ENDPOINTS.get(module_key)
    if isinstance(cfg, dict) and cfg.get("get") and backend_has_route(cfg["get"]):
        data = api("GET", cfg["get"].format(project_id=project_id), allow_404=True, show_errors=False)
        return data, True

    return None, False


def go(page, project_id=None):
    """Menu navigation. Used as an on_click callback so the page changes before the rerun."""
    st.session_state["nav_page"] = page
    if project_id is not None:
        st.session_state["selected_project_id"] = project_id


def require_active_project(choices, active_project_id):
    """Ensure a valid project is selected; otherwise guide the user cleanly."""
    if not choices:
        st.info("No projects are available yet. Create a project first to run analyses and view reports.")
        st.button("Create New Project", type="primary", on_click=go, args=("New Project",), key="empty_to_new_project")
        return None
    if active_project_id not in choices:
        st.warning("Please select an active project from the left sidebar or create a new project.")
        return None
    return active_project_id


# --------------------------------------------------------------------------- #
# Report export helpers
# --------------------------------------------------------------------------- #
def render_report_value(value):
    if value is None or value == "":
        return "<p>Not available</p>"
    if isinstance(value, dict):
        if not value:
            return "<p>Not available</p>"
        rows = "".join(
            f"<div class='field'><dt>{escape(str(key).replace('_', ' ').title())}</dt>"
            f"<dd>{render_report_value(item)}</dd></div>"
            for key, item in value.items()
            if item not in (None, "", [], {})
        )
        return f"<dl>{rows}</dl>" if rows else "<p>Not available</p>"
    if isinstance(value, list):
        if not value:
            return "<p>Not available</p>"
        return "<ul>" + "".join(f"<li>{render_report_value(item)}</li>" for item in value) + "</ul>"
    return f"<p>{escape(str(value))}</p>"


def printable_report_html(report):
    project = report.get("project") or {}
    project_name = project.get("project_name", "Project report")
    sections = [
        ("1. Project details", project),
        ("2. Market analysis", report.get("market_analysis")),
        ("3. Risk assessment", report.get("risk_assessment")),
        ("4. Early warning results", report.get("early_warning") or report.get("early_warning_system")),
        ("5. SWOT analysis", report.get("swot")),
        ("6. Feasibility", report.get("feasibility")),
        ("7. AI recommendations", report.get("recommendations")),
        ("8. Risk mitigation", report.get("mitigations")),
        ("9. Financial planning", report.get("financial_plan")),
        ("10. Improvement roadmap", report.get("roadmap")),
        ("11. Research, math and code agents", report.get("agent_analysis")),
        ("12. What-if analysis results", report.get("what_if_analysis") or report.get("what_if")),
    ]
    rendered_sections = "".join(
        f"<section><h2>{escape(title)}</h2>{render_report_value(value)}</section>"
        for title, value in sections
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(str(project_name))} report</title>
<style>
body{{font:16px/1.55 Arial,sans-serif;color:#1d2a3a;background:#f1f4fb;max-width:900px;margin:2rem auto;padding:0 1rem}}
h1,h2{{color:#16345a}} section{{background:#fff;border:1px solid #d8e0eb;border-radius:10px;padding:1rem 1.25rem;margin:1rem 0;break-inside:avoid}}
dt{{font-weight:700;margin-top:.6rem}} dd{{margin-left:0}} p{{margin:.35rem 0}} li{{margin:.25rem 0}}
.print{{padding:.65rem 1rem;border:0;border-radius:7px;background:#1d4ed8;color:white;font-size:1rem;cursor:pointer}}
@media print{{body{{background:#fff;max-width:none;margin:0;padding:0}}.print{{display:none}}section{{border-color:#aaa;box-shadow:none}}}}
</style></head><body>
<button class="print" onclick="window.print()">Print or save as PDF</button>
<h1>{escape(str(project_name))}</h1><p>Comprehensive Project Assessment Report</p>{rendered_sections}
</body></html>"""


def report_csv(report):
    """Flatten every report section into CSV rows in canonical order without dropping nested values."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["Section", "Field", "Value"])

    def write_value(section, value, field=""):
        if isinstance(value, dict):
            if not value:
                writer.writerow([section, field, "{}"])
                return
            for key, item in value.items():
                child_field = f"{field}.{key}" if field else str(key)
                write_value(section, item, child_field)
        elif isinstance(value, list):
            if not value:
                writer.writerow([section, field, "[]"])
                return
            for index, item in enumerate(value):
                child_field = f"{field}[{index}]"
                write_value(section, item, child_field)
        else:
            if value is None:
                cell_value = "Not generated yet"
            elif isinstance(value, str):
                cell_value = value
            else:
                cell_value = json.dumps(value, ensure_ascii=False, default=str)
            writer.writerow([section, field or "value", cell_value])

    preferred_order = [
        "project",
        "market_analysis",
        "risk_assessment",
        "early_warning",
        "swot",
        "feasibility",
        "recommendations",
        "mitigations",
        "financial_plan",
        "roadmap",
        "agent_analysis",
        "what_if_analysis",
        "analysis_status",
        "sources",
    ]
    ordered_keys = [k for k in preferred_order if k in report] + [k for k in report if k not in preferred_order]
    for section in ordered_keys:
        write_value(section.replace("_", " ").title(), report.get(section))
    return output.getvalue().encode("utf-8-sig")


def portfolio_analyses_csv(projects, api_url):
    """Export all saved analyses across all projects into a single CSV file."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["Project ID", "Project Name", "Section", "Field", "Value"])

    def write_value(pid, pname, section, value, field=""):
        if isinstance(value, dict):
            if not value:
                writer.writerow([pid, pname, section, field, "{}"])
                return
            for key, item in value.items():
                child_field = f"{field}.{key}" if field else str(key)
                write_value(pid, pname, section, item, child_field)
        elif isinstance(value, list):
            if not value:
                writer.writerow([pid, pname, section, field, "[]"])
                return
            for index, item in enumerate(value):
                child_field = f"{field}[{index}]"
                write_value(pid, pname, section, item, child_field)
        else:
            cell_value = "Not generated yet" if value is None else (
                value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
            )
            writer.writerow([pid, pname, section, field or "value", cell_value])

    sections_order = [
        "project",
        "market_analysis",
        "risk_assessment",
        "early_warning",
        "swot",
        "feasibility",
        "recommendations",
        "mitigations",
        "financial_plan",
        "roadmap",
        "agent_analysis",
        "what_if_analysis",
    ]
    for proj in projects:
        pid = proj.get("id")
        pname = proj.get("project_name", f"Project {pid}")
        rep = dict(cached_project_report(api_url, pid) or {})
        rep.setdefault("project", proj)
        detail = cached_risk_detail(api_url, pid)
        if detail:
            rep["risk_assessment"] = detail
        ew_data, ew_ok = get_optional_module_data("early_warning", pid, rep)
        wi_data, wi_ok = get_optional_module_data("what_if", pid, rep)
        rep["early_warning"] = ew_data if ew_ok else "Backend module not connected yet"
        rep["what_if_analysis"] = wi_data if wi_ok else "Backend module not connected yet"
        for key in sections_order:
            write_value(pid, pname, key.replace("_", " ").title(), rep.get(key))

    return output.getvalue().encode("utf-8-sig")


# --------------------------------------------------------------------------- #
# Formatting & display helpers
# --------------------------------------------------------------------------- #
def as_list(value):
    """Normalize JSON fields that may arrive as either lists or JSON strings."""
    if value is None or value == "":
        return []
    if isinstance(value, str):
        try:
            decoded = json.loads(value)
            return decoded if isinstance(decoded, list) else [decoded]
        except json.JSONDecodeError:
            return [value]
    return value if isinstance(value, list) else [value]


def show_items(items, label):
    items = as_list(items)
    if not items:
        st.caption(f"No {label.lower()} available.")
        return
    for item in items:
        if isinstance(item, dict):
            heading = item.get("name") or item.get("trend") or item.get("opportunity") or item.get("challenge") or item.get("recommendation_text")
            if heading:
                st.markdown(f"**{heading}**")
            details = {k.replace("_", " ").title(): v for k, v in item.items() if k not in {"name", "trend", "opportunity", "challenge", "recommendation_text"} and v not in (None, "")}
            for key, value in details.items():
                if key == "Source Urls" and isinstance(value, list):
                    value = ", ".join(str(url) for url in value)
                st.markdown(f"- **{key}:** {value}")
        else:
            st.markdown(f"- {item}")


def show_project_details(project):
    """Display saved project metadata cards."""
    if not project:
        st.info("Project details are not available.")
        return
    budget = project.get("budget")
    show_html(charts.kpi_html([
        ("Project type", project.get("project_type") or "Not specified", "category", charts.INDIGO),
        ("Industry", project.get("industry") or "Not specified", "sector", charts.TEAL),
        ("Business model", project.get("business_model") or "Not specified", "revenue model", charts.SKY),
        ("Budget", charts.money(budget) if budget is not None else "Not specified", "planned capital", charts.VIOLET),
    ]))
    left, right = st.columns(2)
    with left:
        show_html(charts.text_card_html("Description", project.get("description") or "Not provided", charts.INDIGO))
        show_html(charts.text_card_html("Target market", project.get("target_market") or "Not specified", charts.TEAL))
    with right:
        show_html(charts.text_card_html("Objectives", project.get("objectives") or "Not provided", charts.SKY))
        show_html(charts.text_card_html("Known competitors", project.get("competitors") or "None listed", charts.MED))


def show_market_analysis(market):
    st.markdown("### Market and competitor analysis")
    if not market:
        st.info("Market analysis has not been generated yet.")
        return

    opportunities = as_list(market.get("market_opportunities"))
    challenges = as_list(market.get("market_challenges"))
    competitors = [item for item in as_list(market.get("competitors")) if item not in (None, "")]
    trends = as_list(market.get("industry_trends"))
    show_html(charts.kpi_html([
        ("Opportunities", len(opportunities), "openings the analysis found", charts.LOW),
        ("Challenges", len(challenges), "barriers to plan for", charts.HIGH),
        ("Competitors", len(competitors), "alternatives customers have", charts.INDIGO),
        ("Industry trends", len(trends), "shifts in the market", charts.SKY),
    ]))
    left, right = st.columns(2)
    with left:
        show_html(charts.text_card_html("Market overview", market.get("market_overview") or "Not available", charts.INDIGO))
    with right:
        show_html(charts.text_card_html("Target customers", market.get("target_customers") or "Not available", charts.TEAL))
    show_visual(charts.balance_visual(
        "Opportunities versus challenges",
        ("Opportunities", len(opportunities), charts.LOW),
        ("Challenges", len(challenges), charts.HIGH),
        "Number of items found in each group. This is a count, not a score.",
    ))
    left, right = st.columns(2)
    with left:
        st.markdown("#### Opportunities")
        show_html(charts.point_cards_html(opportunities, charts.LOW, "No opportunities available."))
    with right:
        st.markdown("#### Challenges")
        show_html(charts.point_cards_html(challenges, charts.HIGH, "No challenges available."))
    st.markdown("#### Competitors")
    show_html(charts.competitor_cards_html(competitors))
    st.markdown("#### Industry trends")
    show_html(charts.chips_html(trends, "No industry trends available."))
    with st.expander("Sources and evidence"):
        show_items(market.get("sources"), "sources")


def show_risk_assessment(risk, project_name="This project"):
    """Display overall risk score, classification, factors, category scores, and explanation."""
    if risk is None:
        st.info("Risk assessment has not been generated yet.")
        return

    score = risk.get("overall_risk_score")
    level = risk.get("risk_level") or (charts.risk_band(score) if score is not None else "Not classified")
    prob = risk.get("success_probability")
    categories = risk.get("risk_categories") or []

    show_html(charts.kpi_html([
        ("Overall risk score", f"{score}/100" if score is not None else "N/A", "composite score", charts.band_color(level)),
        ("Risk classification", str(level), "backend classification", charts.band_color(level)),
        ("Success estimate", f"{prob}%" if prob is not None else "N/A", risk.get("success_label") or "100 minus risk score", charts.band_color(level, success=True)),
        ("Risk categories", len(categories), "dimensions evaluated", charts.INDIGO),
    ]))

    explanation = risk.get("explanation") or risk.get("risk_explanation")
    if explanation:
        show_html(charts.text_card_html("Risk level explanation", explanation, charts.band_color(level)))
    else:
        show_html(charts.verdict_html(risk))

    top_left, top_right = st.columns(2)
    with top_left:
        show_visual(charts.risk_summary_visual(risk))
    with top_right:
        show_visual(charts.radar_visual([(project_name, [(c.get("category"), c.get("score")) for c in categories], charts.BRAND)]))

    if categories:
        show_visual(charts.category_bars_visual(categories))

    st.markdown("#### Key risk factors")
    show_html(charts.risk_factor_cards_html(risk.get("key_risk_factors")))

    if categories:
        st.markdown("#### Risk category scores")
        show_html(charts.heat_tiles_html(categories))
        with st.expander("Category descriptions", expanded=True):
            for category in categories:
                st.markdown(
                    f"**{category.get('category', 'Risk')} · {category.get('score', '—')}/100 "
                    f"({category.get('priority_level', charts.risk_band(category.get('score')))} priority)**"
                )
                st.write(category.get("description", ""))

    if risk.get("disclaimer"):
        st.caption(risk["disclaimer"])


def show_swot_analysis(swot):
    if not swot:
        st.info("SWOT analysis has not been generated yet.")
        return
    matrix, balance = st.columns([2, 1])
    with matrix:
        show_html(charts.swot_matrix_html(swot))
    with balance:
        show_visual(charts.swot_balance_visual(swot))


def show_feasibility_analysis(feasibility):
    if not feasibility:
        st.info("Feasibility analysis has not been generated yet.")
        return
    score = feasibility.get("feasibility_score")
    level = feasibility.get("feasibility_level") or feasibility.get("feasibility_label") or "Not classified"
    metrics = feasibility.get("metrics") if isinstance(feasibility.get("metrics"), dict) else feasibility

    kpi_items = [
        (
            "Overall feasibility",
            f"{score}%" if score is not None else "N/A",
            f"{level} feasibility",
            charts.band_color(level, success=True) if str(level).lower() in {"high", "moderate", "medium", "low"} else charts.SLATE,
        ),
    ]
    dimension_specs = [
        ("Team capability", "team_capability", charts.INDIGO),
        ("Competitive advantage", "competitive_advantage", charts.TEAL),
        ("Resource availability", "resource_availability", charts.SKY),
        ("Financial sustainability", "financial_sustainability", charts.LOW),
    ]
    has_dimensions = False
    for label, key, col in dimension_specs:
        val = metrics.get(key)
        if val is not None:
            has_dimensions = True
            kpi_items.append((label, f"{val}%" if isinstance(val, (int, float)) else str(val), "dimension score", col))

    show_html(charts.kpi_html(kpi_items))
    show_visual(charts.feasibility_visual(feasibility))
    if feasibility.get("explanation"):
        show_html(charts.text_card_html("Feasibility explanation", feasibility["explanation"], charts.TEAL))
    if not has_dimensions:
        st.caption(
            "Dimension scores (Team capability, Competitive advantage, Resource availability, Financial sustainability) "
            "are not returned separately by the current feasibility endpoint; overall feasibility is derived from the saved risk score."
        )


def show_risk_and_feasibility(risk, feasibility, project_name="This project"):
    """Gauge, radar, ranked bars, feasibility ring and key risk factor cards."""
    if risk is None:
        st.info("Risk assessment: not generated yet.")
    else:
        categories = risk.get("risk_categories") or []
        top_left, top_right = st.columns(2)
        with top_left:
            show_visual(charts.risk_summary_visual(risk))
        with top_right:
            show_visual(charts.radar_visual([(project_name, [(c.get("category"), c.get("score")) for c in categories], charts.BRAND)]))
        bottom_left, bottom_right = st.columns(2)
        with bottom_left:
            show_visual(charts.category_bars_visual(categories))
        with bottom_right:
            if feasibility is None:
                st.info("Feasibility: not generated yet.")
            else:
                show_visual(charts.feasibility_visual(feasibility))
        if feasibility is not None and feasibility.get("explanation"):
            st.caption(feasibility["explanation"])
        st.markdown("#### Key risk factors")
        show_html(charts.risk_factor_cards_html(risk.get("key_risk_factors")))
        if categories:
            with st.expander("All risk categories"):
                show_html(charts.heat_tiles_html(categories))
                for category in categories:
                    st.markdown(f"**{category.get('category', 'Risk')} · {category.get('score', '—')}/100**")
                    st.write(category.get("description", ""))
        if risk.get("disclaimer"):
            st.caption(risk["disclaimer"])
        return
    if feasibility is None:
        st.info("Feasibility: not generated yet.")
    else:
        show_visual(charts.feasibility_visual(feasibility))
        if feasibility.get("explanation"):
            st.caption(feasibility["explanation"])


def show_recommendations(recommendations):
    if recommendations is None:
        st.info("Recommendations have not been generated yet.")
        return
    st.markdown("### Recommendations")
    if not recommendations:
        st.info("Recommendations have not been generated yet.")
        return
    counts = {
        level: sum(1 for item in recommendations if str(item.get("priority", "")).title() == level)
        for level in ("High", "Medium", "Low")
    }
    left, right = st.columns([1, 2])
    with left:
        show_visual(charts.donut_visual(
            "Recommendations by priority",
            [("High", counts["High"], charts.HIGH), ("Medium", counts["Medium"], charts.MED), ("Low", counts["Low"], charts.LOW)],
            center_value=str(len(recommendations)), center_label="actions",
            caption="Start with the high-priority actions.",
        ))
    with right:
        show_html(charts.recommendation_board_html(recommendations))


def show_planning_results(result):
    """Render planning data while tolerating backend response schema changes."""
    if not result:
        st.info("No planning results are available yet. Generate them after the backend module is integrated.")
        return
    if isinstance(result, dict):
        for key, value in result.items():
            if key in {"message", "project_id"} or value in (None, "", []):
                continue
            title = key.replace("_", " ").title()
            st.markdown(f"#### {title}")
            if isinstance(value, (dict, list)):
                show_items(value, title)
            else:
                st.write(value)
    else:
        show_items(result, "planning suggestions")


def show_financial_plan(plan, project):
    """Budget donut, allocation rows, ordered strategy and idea cards."""
    plan = plan or {}
    if not plan:
        st.info("The financial plan has not been generated yet.")
        return
    allocation = plan.get("budget_allocation") or []
    if allocation:
        left, right = st.columns([1, 1.4])
        with left:
            show_visual(charts.budget_donut_visual(allocation, (project or {}).get("budget")))
        with right:
            show_html(charts.budget_rows_html(allocation))
    financial_summary = dict(plan.get("financial_plan") or {})
    strategy_steps = financial_summary.pop("business_strategy_plan", [])
    overview = financial_summary.pop("overview", None)
    suggestions = financial_summary.pop("suggestions", None)
    show_html(charts.text_card_html("Financial overview", overview, charts.INDIGO))
    if strategy_steps:
        st.markdown("#### Business strategy plan")
        show_html(charts.numbered_steps_html(strategy_steps))
    show_html(charts.idea_cards_html([
        ("Financial suggestions", suggestions, charts.INDIGO),
        ("Cost reduction", plan.get("cost_reduction_suggestions"), charts.LOW),
        ("Funding options", plan.get("funding_suggestions"), charts.SKY),
        ("Revenue ideas", plan.get("revenue_generation_ideas"), charts.TEAL),
    ]))
    if financial_summary:
        show_planning_results({"financial_plan": financial_summary})
    expansion = plan.get("project_expansion_opportunities")
    growth = plan.get("growth_recommendations")
    if expansion not in (None, "", []) or growth not in (None, "", []):
        st.markdown("#### Expansion and growth")
        sections = [("Expansion opportunities", expansion, charts.VIOLET)]
        if isinstance(growth, dict):
            palette = [charts.TEAL, charts.SKY, charts.INDIGO, charts.MED]
            sections += [
                (str(key).replace("_", " ").title(), value, palette[index % len(palette)])
                for index, (key, value) in enumerate(growth.items())
            ]
        else:
            sections.append(("Growth recommendations", growth, charts.TEAL))
        show_html(charts.idea_cards_html(sections))


def show_mitigation(mitigations, risk=None, empty_message="No risk mitigation strategies have been generated yet."):
    mitigations = mitigations or []
    if not mitigations:
        st.info(empty_message)
        return
    categories = (risk or {}).get("risk_categories") or []
    if categories:
        st.markdown("**Which risks already have a plan**")
        show_html(charts.coverage_html(categories, mitigations))
    show_html(charts.mitigation_cards_html(mitigations))


def show_roadmap(roadmap, empty_message, project_id=None, editable=False):
    if not roadmap:
        st.info(empty_message)
        return
    phases = roadmap.get("phases") or []
    show_html(charts.text_card_html("Roadmap summary", roadmap.get("roadmap_summary"), charts.INDIGO))
    high_count = sum(1 for phase in phases if str(phase.get("priority", "")).title() == "High")
    done_count = sum(1 for phase in phases if phase.get("status") == "Complete")
    show_html(charts.kpi_html([
        ("Phases", len(phases), "in the plan", charts.INDIGO),
        ("High priority", high_count, "phases to start with", charts.HIGH if high_count else charts.LOW),
        ("Complete", f"{done_count} of {len(phases)}", "phases finished", charts.LOW),
    ]))
    left, right = st.columns([2, 1])
    with left:
        show_visual(charts.timeline_visual(phases))
    with right:
        show_visual(charts.roadmap_status_visual(phases))
    status_options = ["Not started", "In progress", "Complete"]
    for index, phase in enumerate(phases):
        phase_number = phase.get("phase_number", index + 1)
        with st.expander(
            f"Phase {phase_number}: {phase.get('title', 'Roadmap phase')} · {phase.get('priority', 'Priority not set')}",
            expanded=index == 0,
        ):
            details = f"Timeline: {phase.get('timeline', 'Not specified')}"
            if phase.get("status"):
                details += f" · Status: {phase['status']}"
            if phase.get("owner"):
                details += f" · Owner: {phase['owner']}"
            if phase.get("due_date"):
                details += f" · Due: {phase['due_date']}"
            st.caption(details)
            for label in ("objectives", "actions", "expected_outcomes"):
                values = phase.get(label) or []
                if values:
                    st.markdown(f"**{label.replace('_', ' ').title()}**")
                    show_items(values, label)

            if editable and project_id is not None:
                st.markdown("**Update phase progress**")
                current_status = phase.get("status") if phase.get("status") in status_options else "Not started"
                parsed_due = None
                if phase.get("due_date"):
                    try:
                        parsed_due = date.fromisoformat(str(phase.get("due_date"))[:10])
                    except ValueError:
                        parsed_due = None
                with st.form(f"roadmap_progress_{project_id}_{phase_number}"):
                    p_col1, p_col2, p_col3 = st.columns(3)
                    new_status = p_col1.selectbox(
                        "Status",
                        status_options,
                        index=status_options.index(current_status),
                        key=f"rm_status_{project_id}_{phase_number}",
                    )
                    new_owner = p_col2.text_input(
                        "Owner",
                        value=phase.get("owner") or "",
                        max_chars=120,
                        placeholder="e.g. Product lead",
                        key=f"rm_owner_{project_id}_{phase_number}",
                    )
                    new_due = p_col3.date_input(
                        "Due date (optional)",
                        value=parsed_due,
                        key=f"rm_due_{project_id}_{phase_number}",
                    )
                    save_progress = st.form_submit_button("Save phase progress", type="secondary")
                if save_progress:
                    payload = {
                        "status": new_status,
                        "owner": new_owner.strip(),
                        "due_date": new_due.isoformat() if new_due else None,
                    }
                    with st.spinner(f"Updating phase {phase_number} progress..."):
                        updated = api(
                            "PUT",
                            f"/projects/{project_id}/roadmap/phases/{phase_number}/progress",
                            json=payload,
                            timeout=30,
                        )
                    if updated:
                        finish_analysis_action(project_id, f"Phase {phase_number} progress updated.")


def show_agent_results(agent_result):
    show_html(charts.agent_flow_html(agent_result))
    st.markdown("**Research agent**")
    st.write(agent_result.get("research", "No research result returned."))
    st.markdown("**Math agent**")
    math_result = agent_result.get("math") or {}
    for item in math_result.get("calculations", []):
        st.markdown(f"- `{item.get('expression')}` = **{item.get('result')}**")
    st.write(math_result.get("analysis", "No quantitative analysis returned."))
    st.markdown("**Code agent**")
    st.write(agent_result.get("code_analysis", "No code review returned."))


def show_early_warning_results(data, project_name="This project"):
    """Display Member 2 Early Warning System & ML Prediction response when connected."""
    if not data:
        st.info("No early warning results returned yet for this project. Run an early warning check to generate ML failure risk predictions.")
        return

    prediction = data.get("failure_prediction") or data.get("prediction") or data.get("status")
    classification = data.get("risk_classification") or data.get("risk_level") or data.get("classification") or "Not classified"
    risk_score = data.get("risk_score") if data.get("risk_score") is not None else data.get("overall_risk_score")
    failure_prob = data.get("failure_probability")
    explanation = data.get("risk_explanation") or data.get("explanation") or data.get("summary")

    kpis = [
        ("Classification", str(classification), "ML early warning level", charts.band_color(str(classification))),
    ]
    if risk_score is not None:
        kpis.append(("Early warning score", f"{risk_score}/100", "ML failure risk score", charts.band_color(str(classification))))
    if failure_prob is not None:
        kpis.append(("Failure probability", f"{failure_prob}%", "model estimate", charts.band_color(str(classification))))
    if prediction is not None:
        kpis.append(("Failure prediction", str(prediction), "predicted outcome", charts.INDIGO))
    show_html(charts.kpi_html(kpis))

    if explanation:
        show_html(charts.text_card_html("Early warning explanation", explanation, charts.band_color(str(classification))))

    if risk_score is not None:
        gauge_payload = {
            "overall_risk_score": risk_score,
            "risk_level": classification,
        }
        show_visual(charts.risk_summary_visual(gauge_payload))

    # Member 2 returns `features` (1-5 ratings) and `top_factors` (biggest risk drivers)
    features = data.get("features")
    if isinstance(features, dict) and features:
        higher_riskier = {"competition_intensity", "regulatory_complexity"}
        items = []
        for feat_key, val in features.items():
            num_val = charts.num(val)
            if num_val is None:
                continue
            label = feat_key.replace("_", " ").title()
            if feat_key in higher_riskier:
                col = charts.HIGH if num_val >= 3.5 else charts.MED if num_val >= 2.5 else charts.LOW
            else:
                col = charts.LOW if num_val >= 3.5 else charts.MED if num_val >= 2.5 else charts.HIGH
            items.append((label, num_val, col))
        if items:
            show_visual(charts.hbar_visual(
                "ML model feature ratings (1 to 5 scale)",
                items,
                caption="Higher ratings indicate stronger readiness except competition intensity and regulatory complexity (where lower is better).",
                fmt=lambda v: f"{v:.2f} / 5",
            ))

    top_factors = data.get("top_factors")
    if isinstance(top_factors, list) and top_factors:
        st.markdown("#### Top early warning drivers")
        factor_cards = [
            {
                "category": f.get("label") or f.get("factor", "Factor"),
                "score": min(100, max(0, round(float(f.get("possible_reduction") or 0) * 4))),
                "priority_level": "High" if float(f.get("possible_reduction") or 0) >= 8 else "Medium" if float(f.get("possible_reduction") or 0) >= 4 else "Low",
                "description": (
                    f"Current rating: {f.get('current_rating', 'N/A')}/5. "
                    f"Improving this factor to its target rating could reduce the ML risk score by up to {f.get('possible_reduction', 0)} points."
                ),
            }
            for f in top_factors if isinstance(f, dict)
        ]
        show_html(charts.risk_factor_cards_html(factor_cards))

    categories = data.get("risk_categories") or data.get("feature_scores") or data.get("risk_scores")
    if isinstance(categories, list) and categories:
        show_visual(charts.category_bars_visual(categories, title="Early warning risk scores"))
    elif isinstance(categories, dict) and categories:
        items = [(k.replace("_", " ").title(), v, charts.band_color(v)) for k, v in categories.items() if charts.num(v) is not None]
        if items:
            show_visual(charts.hbar_visual("Early warning risk scores", items))

    signals = data.get("warnings") or data.get("signals") or data.get("risk_factors")
    if signals:
        st.markdown("#### Early warning signals")
        show_items(signals, "early warning signals")


def show_what_if_results(data, project=None, risk=None):
    """Display Member 3 What-if Analysis response when connected."""
    if not data:
        st.info("No What-if analysis results have been generated yet. Adjust scenario assumptions above and run a comparison.")
        return

    orig_score = data.get("baseline_overall_risk_score")
    if orig_score is None:
        orig_score = data.get("original_risk_score")
    if orig_score is None and risk:
        orig_score = risk.get("overall_risk_score")
    mod_score = data.get("scenario_overall_risk_score")
    if mod_score is None:
        mod_score = data.get("modified_risk_score")

    orig_level = data.get("baseline_risk_level") or (charts.risk_band(orig_score) if orig_score is not None else "N/A")
    mod_level = data.get("scenario_risk_level") or (charts.risk_band(mod_score) if mod_score is not None else "N/A")
    score_change = data.get("overall_score_change")
    if score_change is None and orig_score is not None and mod_score is not None:
        score_change = round(float(mod_score) - float(orig_score), 2)
    impact_text = data.get("impact") or ("Risk decreased" if (score_change or 0) < 0 else "Risk increased" if (score_change or 0) > 0 else "No overall score change")

    kpis = []
    if orig_score is not None:
        kpis.append(("Original risk score", f"{orig_score}/100", orig_level, charts.band_color(orig_level)))
    if mod_score is not None:
        kpis.append(("Modified risk score", f"{mod_score}/100", mod_level, charts.band_color(mod_level)))
    if score_change is not None:
        kpis.append(("Risk score change", f"{score_change:+g}", impact_text, charts.LOW if score_change < 0 else charts.HIGH if score_change > 0 else charts.SLATE))
    if data.get("scenario_name"):
        kpis.append(("Scenario", str(data["scenario_name"]), "latest saved simulation", charts.INDIGO))
    if kpis:
        show_html(charts.kpi_html(kpis))

    inputs = data.get("inputs") or {}
    if inputs:
        left, right = st.columns(2)
        with left:
            orig_cond = {
                "budget": inputs.get("baseline_budget", (project or {}).get("budget")),
                "team_experience": inputs.get("baseline_team_experience"),
                "market_validation": inputs.get("baseline_market_validation"),
                "competition_pressure": inputs.get("baseline_competition_pressure"),
            }
            show_planning_results({"original_conditions": {k: v for k, v in orig_cond.items() if v is not None}})
        with right:
            mod_cond = {
                "scenario_budget": inputs.get("scenario_budget"),
                "scenario_team_experience": inputs.get("scenario_team_experience"),
                "scenario_market_validation": inputs.get("scenario_market_validation"),
                "scenario_competition_pressure": inputs.get("scenario_competition_pressure"),
            }
            show_planning_results({"modified_conditions": {k: v for k, v in mod_cond.items() if v is not None}})

    category_cmp = data.get("category_comparison") or []
    if category_cmp:
        st.markdown("#### Category impact breakdown")
        cmp_frame = pd.DataFrame([
            {
                "Category": item.get("category"),
                "Original score": item.get("original_score"),
                "Change": item.get("change"),
                "Modified score": item.get("scenario_score"),
                "Priority": item.get("priority_level"),
            }
            for item in category_cmp if isinstance(item, dict)
        ])
        st.dataframe(cmp_frame, use_container_width=True, hide_index=True)

        radar_series = [
            ("Original", [(item.get("category"), item.get("original_score")) for item in category_cmp], charts.SLATE),
            (data.get("scenario_name") or "Scenario", [(item.get("category"), item.get("scenario_score")) for item in category_cmp], charts.BRAND),
        ]
        show_visual(charts.radar_visual(
            radar_series,
            "Original vs modified risk profile",
            "Compare baseline category scores against your modified scenario assumptions.",
        ))

    impacts = data.get("impacts") or data.get("impact_of_changes")
    if impacts:
        st.markdown("#### Impact of each change")
        show_items(impacts, "impacts")
    if data.get("methodology"):
        st.caption(data["methodology"])
    if data.get("disclaimer"):
        st.caption(data["disclaimer"])


# --------------------------------------------------------------------------- #
# Load projects & state
# --------------------------------------------------------------------------- #
all_rows = api("GET", "/projects") or []
rows = all_rows
backend_online = st.session_state.get("last_api_status") is not None


def project_fingerprint(project):
    return json.dumps(
        {key: value for key, value in project.items() if key not in {"id", "created_at"}},
        sort_keys=True,
        default=str,
    )


unique_rows = []
seen_projects = set()
for project in rows:
    # Backend records have different IDs/timestamps even when a double submit
    # created the same project twice. Group those identical submissions in UI.
    fingerprint = project_fingerprint(project)
    if fingerprint not in seen_projects:
        seen_projects.add(fingerprint)
        unique_rows.append(project)
rows = unique_rows

dashboard_rows = []
for project in rows:
    saved_report = cached_project_report(API_URL, project.get("id"))
    risk_data = saved_report.get("risk_assessment") or {}
    section_flags = {key: bool(saved_report.get(key)) for _, key in charts.SECTIONS}
    category_scores = {}
    if risk_data.get("overall_risk_score") is not None:
        detail = cached_risk_detail(API_URL, project.get("id"))
        category_scores = {item.get("category"): item.get("score") for item in detail.get("risk_categories", [])}
    dashboard_rows.append({
        **project,
        "risk_level": risk_data.get("risk_level") or "Not generated",
        "risk_score": risk_data.get("overall_risk_score"),
        "sections": section_flags,
        "completed": sum(section_flags.values()),
        "category_scores": category_scores,
    })

scored_rows = [project for project in dashboard_rows if project.get("risk_score") is not None]
average_risk = sum(float(project["risk_score"]) for project in scored_rows) / len(scored_rows) if scored_rows else None
choices = {project.get("id"): project for project in rows if project.get("id") is not None}

# Sidebar navigation structure (no emojis — Material Symbols icons only)
NAV_GROUPS = [
    ("MAIN", [
        ("Command Center", ":material/dashboard:", "Every project at a glance: risk, budget and progress"),
        ("Project Cockpit", ":material/analytics:", "One project on one screen"),
        ("New Project", ":material/add_circle:", "Describe a startup or project to analyze"),
        ("Project History", ":material/history:", "Everything submitted so far"),
        ("Compare Projects", ":material/compare_arrows:", "Put several projects side by side"),
    ]),
    ("PROJECT ANALYSIS", [
        ("Market Analysis", ":material/monitoring:", "Target customers, competitors, opportunities, challenges and trends"),
        ("Risk Assessment", ":material/warning:", "Overall risk score, classification, factors and category breakdown"),
        ("Early Warning System", ":material/notifications_active:", "ML failure prediction and early warning indicators"),
        ("SWOT Analysis", ":material/grid_view:", "Strengths, weaknesses, opportunities and threats"),
        ("Feasibility Analysis", ":material/fact_check:", "Overall feasibility and dimension evaluation"),
        ("AI Recommendations", ":material/lightbulb:", "Strategic improvements, expected benefits and priority"),
        ("Financial Planning", ":material/account_balance_wallet:", "Budget allocation, strategy, cost reduction, funding and growth"),
        ("Risk Mitigation", ":material/security:", "Targeted mitigation strategies for high-priority risks"),
        ("Improvement Roadmap", ":material/route:", "Phased action plan and phase progress tracking"),
        ("What-if Analysis", ":material/tune:", "Scenario testing for budget, team, market and competition changes"),
        ("Agent Analysis", ":material/smart_toy:", "LangGraph research, math and static code review agents"),
    ]),
    ("REPORTS", [
        ("Comprehensive Project Report", ":material/description:", "All available project analyses and downloadable exports"),
    ]),
]

ALL_PAGES = [item for _, items in NAV_GROUPS for item in items]
PAGE_SUBTITLES = {name: subtitle for name, _, subtitle in ALL_PAGES}
PROJECT_CONTEXT_PAGES = {
    name
    for group_name, items in NAV_GROUPS
    if group_name in {"PROJECT ANALYSIS", "REPORTS"}
    for name, _, _ in items
} | {"Project Cockpit"}

st.session_state.setdefault("nav_page", "Command Center")
if st.session_state["nav_page"] not in PAGE_SUBTITLES:
    st.session_state["nav_page"] = "Command Center"
if st.session_state.get("selected_project_id") not in choices:
    st.session_state["selected_project_id"] = next(iter(choices), None)

active_project_id = st.session_state["selected_project_id"]
page = st.session_state["nav_page"]
active_row = next((item for item in dashboard_rows if item.get("id") == active_project_id), None)


def _pick_project():
    st.session_state["selected_project_id"] = st.session_state["project_picker"]


# --------------------------------------------------------------------------- #
# Left sidebar navigation
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.markdown(charts.sidebar_brand_html(), unsafe_allow_html=True)
    for group_title, group_items in NAV_GROUPS:
        show_html(charts.sidebar_label_html(group_title))
        for page_name, page_icon, _ in group_items:
            st.button(
                page_name,
                icon=page_icon,
                key=f"nav_{page_name}",
                use_container_width=True,
                type="primary" if page == page_name else "secondary",
                on_click=go,
                args=(page_name,),
            )

    show_html(charts.sidebar_label_html("Active project"))
    if choices:
        st.session_state["project_picker"] = active_project_id
        st.selectbox(
            "Active project",
            list(choices),
            key="project_picker",
            format_func=lambda pid: f"#{pid} · {choices[pid].get('project_name', 'Project')}",
            on_change=_pick_project,
            label_visibility="collapsed",
        )
        show_html(charts.sidebar_project_html(
            choices.get(active_project_id),
            (active_row or {}).get("risk_score"),
            (active_row or {}).get("completed", 0),
        ))
    else:
        st.caption("No projects yet. Open New Project to add one.")
    show_html(charts.status_html(backend_online, API_URL))


# --------------------------------------------------------------------------- #
# Top bar header
# --------------------------------------------------------------------------- #
show_html(charts.topbar_html(
    page,
    PAGE_SUBTITLES.get(page, ""),
    (choices.get(active_project_id) or {}).get("project_name") if page in PROJECT_CONTEXT_PAGES else None,
    backend_online,
))


# --------------------------------------------------------------------------- #
# MAIN pages
# --------------------------------------------------------------------------- #
st.markdown(f"<style>{charts.PAGE_SURFACE_CSS}</style>", unsafe_allow_html=True)

if page == "Command Center":
    dashboard_css = charts._flat(
        """
        <style>
        [data-testid="stMain"] {
            align-items: flex-start !important;
            overflow-x: hidden !important;
        }
        [data-testid="stAppViewBlockContainer"],
        [data-testid="stMainBlockContainer"],
        .block-container {
            align-self: stretch !important;
            width: 100% !important;
            max-width: 100% !important;
            margin-left: 0 !important;
            margin-right: 0 !important;
            padding-left: 1.5rem !important;
            padding-right: 1.5rem !important;
            box-sizing: border-box !important;
            text-align: left !important;
        }
        [data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"],
        [data-testid="stMainBlockContainer"] [data-testid="stElementContainer"],
        [data-testid="stMainBlockContainer"] [data-testid="stHtml"],
        [data-testid="stMainBlockContainer"] [data-testid="stMarkdownContainer"],
        [data-testid="stMainBlockContainer"] [data-testid="stCaptionContainer"],
        [data-testid="stMainBlockContainer"] [data-testid="stAlert"],
        [data-testid="stMainBlockContainer"] [data-testid="stIFrame"],
        [data-testid="stMainBlockContainer"] iframe {
            max-width: 100% !important;
            min-width: 0 !important;
            box-sizing: border-box !important;
        }
        [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] {
            justify-content: flex-start !important;
            align-items: stretch;
            flex-wrap: wrap !important;
            max-width: 100% !important;
            box-sizing: border-box !important;
        }
        [data-testid="stMainBlockContainer"] [data-testid="stColumn"],
        [data-testid="stMainBlockContainer"] [data-testid="column"] {
            min-width: 0 !important;
            max-width: 100% !important;
            box-sizing: border-box !important;
        }
        [data-testid="stMainBlockContainer"] [data-testid="stMarkdownContainer"],
        [data-testid="stMainBlockContainer"] [data-testid="stCaptionContainer"],
        [data-testid="stMainBlockContainer"] [data-testid="stAlert"],
        [data-testid="stMainBlockContainer"] h1,
        [data-testid="stMainBlockContainer"] h2,
        [data-testid="stMainBlockContainer"] h3,
        [data-testid="stMainBlockContainer"] h4,
        [data-testid="stMainBlockContainer"] p,
        [data-testid="stMainBlockContainer"] .fp-topbar,
        [data-testid="stMainBlockContainer"] .fp-section,
        [data-testid="stMainBlockContainer"] .fp-section-sub,
        [data-testid="stMainBlockContainer"] .fp-kpis,
        [data-testid="stMainBlockContainer"] .fp-kpi,
        [data-testid="stMainBlockContainer"] .fp-tile,
        [data-testid="stMainBlockContainer"] .fp-card,
        [data-testid="stMainBlockContainer"] .fp-empty {
            text-align: left !important;
            max-width: 100% !important;
            box-sizing: border-box !important;
        }
        [data-testid="stMainBlockContainer"] .fp-kpis {
            justify-content: start !important;
        }
        [data-testid="stMainBlockContainer"] .fp-kpi {
            min-width: 0 !important;
        }
        [data-testid="stMainBlockContainer"] .fp-tile-top,
        [data-testid="stMainBlockContainer"] .fp-tile-body {
            flex-wrap: wrap;
            min-width: 0;
        }
        [data-testid="stMainBlockContainer"] .fp-tile .nm,
        [data-testid="stMainBlockContainer"] .fp-tile .mt,
        [data-testid="stMainBlockContainer"] .fp-tb-title,
        [data-testid="stMainBlockContainer"] .fp-tb-sub {
            overflow-wrap: anywhere;
        }
        @media (max-width: 1100px) {
            [data-testid="stMainBlockContainer"] [data-testid="stColumn"],
            [data-testid="stMainBlockContainer"] [data-testid="column"] {
                flex: 1 1 240px !important;
                min-width: min(100%, 240px) !important;
            }
        }
        @media (max-width: 700px) {
            [data-testid="stAppViewBlockContainer"],
            [data-testid="stMainBlockContainer"],
            .block-container {
                padding-left: 1rem !important;
                padding-right: 1rem !important;
            }
            [data-testid="stMainBlockContainer"] [data-testid="stColumn"],
            [data-testid="stMainBlockContainer"] [data-testid="column"] {
                flex: 1 1 100% !important;
                min-width: 100% !important;
            }
        }
        </style>
        """
    )
    if hasattr(st, "html"):
        st.html(dashboard_css)
    else:
        st.markdown(dashboard_css, unsafe_allow_html=True)
    total_budget = sum(float(project.get("budget") or 0) for project in rows)
    industries = {project.get("industry") for project in rows if project.get("industry")}
    high_risk_count = sum(
        1 for project in scored_rows
        if str(project.get("risk_level") or charts.risk_band(project["risk_score"])).strip().lower() in {"high", "critical"}
    )
    show_html(charts.kpi_html([
        ("Projects submitted", len(rows), "saved in the backend", charts.INDIGO),
        ("Assessed", f"{len(scored_rows)} of {len(rows)}", "have a risk score", charts.TEAL),
        (
            "Average risk",
            f"{average_risk:.0f}/100" if average_risk is not None else "Not yet",
            f"{charts.risk_band(average_risk)} on average" if average_risk is not None else "generate a risk assessment",
            charts.band_color(average_risk) if average_risk is not None else charts.SLATE,
        ),
        ("High-risk projects", high_risk_count, "high or critical risk", charts.HIGH if high_risk_count else charts.LOW),
        ("Combined budgets", f"${total_budget:,.0f}", f"{len(industries)} industries explored", charts.SKY),
    ]))
    if rows:
        filter_cols = st.columns([2, 1, 1, 1, 1])
        search_text = filter_cols[0].text_input("Search name or market", key="dashboard_search")
        industry_options = sorted({project.get("industry") for project in rows if project.get("industry")})
        type_options = sorted({project.get("project_type") for project in rows if project.get("project_type")})
        base_risk_options = ["Not generated", "Low", "Medium", "High"]
        extra_levels = sorted({
            str(project.get("risk_level"))
            for project in dashboard_rows
            if project.get("risk_level") and project.get("risk_level") not in base_risk_options
        })
        risk_filter_options = ["All"] + base_risk_options + extra_levels
        selected_industry = filter_cols[1].selectbox("Industry", ["All"] + industry_options, key="dashboard_industry")
        selected_type = filter_cols[2].selectbox("Project type", ["All"] + type_options, key="dashboard_type")
        selected_risk = filter_cols[3].selectbox("Risk level", risk_filter_options, key="dashboard_risk_level")
        sort_option = filter_cols[4].selectbox(
            "Sort results",
            ["Newest first", "Name A-Z", "Highest risk", "Largest budget"],
            key="dashboard_sort",
        )
        search_lower = search_text.strip().lower()
        filtered_rows = [
            project for project in dashboard_rows
            if (not search_lower or search_lower in " ".join(str(project.get(key) or "") for key in ("project_name", "industry", "target_market")).lower())
            and (selected_industry == "All" or project.get("industry") == selected_industry)
            and (selected_type == "All" or project.get("project_type") == selected_type)
            and (selected_risk == "All" or project.get("risk_level") == selected_risk)
        ]
        if sort_option == "Name A-Z":
            filtered_rows.sort(key=lambda project: str(project.get("project_name") or "").lower())
        elif sort_option == "Highest risk":
            filtered_rows.sort(key=lambda project: project.get("risk_score") if project.get("risk_score") is not None else -1, reverse=True)
        elif sort_option == "Largest budget":
            filtered_rows.sort(key=lambda project: float(project.get("budget") or 0), reverse=True)
        else:
            filtered_rows.sort(key=lambda project: project.get("id") or 0, reverse=True)

        show_html(charts.section_html(f"Projects ({len(filtered_rows)} shown)", "Open a project to see its full cockpit."))
        if filtered_rows:
            tile_rows = filtered_rows[:9]
            for start in range(0, len(tile_rows), 3):
                for tile_col, project in zip(st.columns(3), tile_rows[start:start + 3]):
                    with tile_col:
                        show_html(charts.project_tile_html(project, project.get("risk_score"), project.get("completed", 0)))
                        st.button(
                            "Open cockpit",
                            key=f"tile_open_{project.get('id')}",
                            on_click=go,
                            args=("Project Cockpit", project.get("id")),
                            use_container_width=True,
                        )
            if len(filtered_rows) > len(tile_rows):
                st.caption(f"Showing the first {len(tile_rows)} projects. The table below lists all {len(filtered_rows)}.")

            show_html(charts.section_html("Portfolio analytics", "How the projects in the current filter compare."))
            level_order = ["Low", "Medium", "High", "Not generated"] + extra_levels
            level_colors = {
                "Low": charts.LOW,
                "Low Risk": charts.LOW,
                "Safe": charts.LOW,
                "Medium": charts.MED,
                "Moderate": charts.MED,
                "High": charts.HIGH,
                "Critical": charts.HIGH,
                "Not generated": charts.SLATE,
            }
            level_segments = [
                (
                    level,
                    sum(1 for project in filtered_rows if project.get("risk_level") == level),
                    level_colors.get(level, charts.SLATE),
                )
                for level in level_order
            ]
            mix_col, scatter_col = st.columns([1, 1.5])
            with mix_col:
                show_visual(charts.donut_visual(
                    "Risk level mix",
                    level_segments,
                    center_value=str(len(filtered_rows)), center_label="projects",
                    caption="Projects in the current filter, grouped by risk level.",
                ))
            with scatter_col:
                show_visual(charts.scatter_visual([
                    (project.get("project_name") or f"Project {project.get('id')}", project.get("budget"), project.get("risk_score"))
                    for project in filtered_rows
                ]))
            ranking_col, budget_col = st.columns(2)
            with ranking_col:
                show_visual(charts.hbar_visual(
                    "Risk score by project",
                    [(project.get("project_name") or f"Project {project.get('id')}", project["risk_score"], charts.band_color(project.get("risk_level") or project["risk_score"]))
                     for project in filtered_rows if project.get("risk_score") is not None],
                    caption="Highest risk first. Green is under 40, amber is 40 to 69, red is 70 or more.",
                    fmt=lambda value: f"{value:.0f}/100",
                    empty="No project in this filter has a risk score yet.",
                ))
            with budget_col:
                budget_by_industry = {}
                for project in filtered_rows:
                    key = project.get("industry") or "Not specified"
                    budget_by_industry[key] = budget_by_industry.get(key, 0) + float(project.get("budget") or 0)
                show_visual(charts.treemap_visual(
                    "Budget by industry",
                    list(budget_by_industry.items()),
                    caption="Box size follows the combined budget of each industry.",
                    fmt=charts.money,
                ))
            show_visual(charts.risk_heatmap_visual([
                (project.get("project_name") or f"Project {project.get('id')}", project.get("category_scores"))
                for project in filtered_rows
            ]))
            show_visual(charts.coverage_matrix_visual([
                (project.get("project_name") or f"Project {project.get('id')}", project.get("sections") or {})
                for project in filtered_rows
            ]))
        frame = pd.DataFrame(filtered_rows)
        if not frame.empty:
            if "risk_score" in frame.columns:
                frame["risk_score"] = pd.to_numeric(frame["risk_score"], errors="coerce")
            columns = [col for col in ["id", "project_name", "project_type", "industry", "target_market", "budget", "risk_level", "risk_score"] if col in frame.columns]
            st.dataframe(
                frame[columns].rename(columns={"id": "ID", "project_name": "Project", "project_type": "Type", "industry": "Industry", "target_market": "Target market", "budget": "Budget (USD)", "risk_level": "Risk level", "risk_score": "Risk score"}),
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Risk score": st.column_config.ProgressColumn("Risk score", min_value=0, max_value=100, format="%d"),
                    "Budget (USD)": st.column_config.NumberColumn("Budget (USD)", format="$%d"),
                },
            )
            st.download_button(
                "Download all projects & analyses (CSV)",
                data=portfolio_analyses_csv(filtered_rows, API_URL),
                file_name="all_projects_analyses_report.csv",
                mime="text/csv",
                key="dashboard_portfolio_csv_download",
            )
        else:
            st.info("No projects match these filters.")
    else:
        st.info("No projects yet. Open **New Project** in the sidebar to analyze your first idea.")


elif page == "Project Cockpit":
    cockpit_id = require_active_project(choices, active_project_id)
    if cockpit_id is not None:
        cockpit_project = choices[cockpit_id]
        cockpit_report = get_saved_report(cockpit_id)
        cockpit_risk = get_saved_risk(cockpit_id)
        cockpit_feasibility = get_saved_feasibility(cockpit_id)
        cockpit_flags = {key: bool(cockpit_report.get(key)) for _, key in charts.SECTIONS}
        cockpit_flags["risk_assessment"] = cockpit_risk is not None
        cockpit_flags["feasibility"] = cockpit_feasibility is not None
        show_visual(charts.cockpit_hero_visual(
            cockpit_project, cockpit_risk, cockpit_feasibility, sum(cockpit_flags.values()),
        ))

        next_analysis_map = [
            ("market_analysis", "Market Analysis"),
            ("risk_assessment", "Risk Assessment"),
            ("swot", "SWOT Analysis"),
            ("feasibility", "Feasibility Analysis"),
            ("recommendations", "AI Recommendations"),
            ("financial_plan", "Financial Planning"),
            ("mitigations", "Risk Mitigation"),
            ("roadmap", "Improvement Roadmap"),
        ]
        next_page = next((target for key, target in next_analysis_map if not cockpit_flags.get(key)), "Market Analysis")

        action_left, action_right = st.columns([2, 1])
        with action_left:
            show_html(charts.next_step_html({**cockpit_report, **cockpit_flags}))
        with action_right:
            st.button(f"Open {next_page}", type="primary", on_click=go, args=(next_page,), use_container_width=True, key="cockpit_to_next_analysis")
            st.button("Open full report", on_click=go, args=("Comprehensive Project Report",), use_container_width=True, key="cockpit_to_reports")
            st.button("Compare with others", on_click=go, args=("Compare Projects",), use_container_width=True, key="cockpit_to_compare")

        show_html(charts.pipeline_html([("Project", True)] + [(label, cockpit_flags[key]) for label, key in charts.SECTIONS], "Analysis progress"))

        if cockpit_risk is not None:
            categories = cockpit_risk.get("risk_categories") or []
            radar_col, bars_col = st.columns(2)
            with radar_col:
                show_visual(charts.radar_visual([(cockpit_project.get("project_name", "Project"), [(c.get("category"), c.get("score")) for c in categories], charts.BRAND)]))
            with bars_col:
                show_visual(charts.category_bars_visual(categories))
            show_html(charts.section_html("Key risk factors", "The highest-scoring risk areas."))
            show_html(charts.risk_factor_cards_html(cockpit_risk.get("key_risk_factors")))
        else:
            st.info("No risk assessment yet. Open Risk Assessment in the sidebar to generate one and unlock the risk charts.")

        cockpit_swot = cockpit_report.get("swot")
        cockpit_recs = cockpit_report.get("recommendations") or []
        if cockpit_swot or cockpit_recs:
            swot_col, rec_col = st.columns(2)
            with swot_col:
                if cockpit_swot:
                    show_visual(charts.swot_balance_visual(cockpit_swot))
            with rec_col:
                if cockpit_recs:
                    show_visual(charts.donut_visual(
                        "Recommendations by priority",
                        [(level, sum(1 for item in cockpit_recs if str(item.get("priority", "")).title() == level), color)
                         for level, color in (("High", charts.HIGH), ("Medium", charts.MED), ("Low", charts.LOW))],
                        center_value=str(len(cockpit_recs)), center_label="actions",
                        caption="Do the high-priority actions first.",
                    ))
        cockpit_roadmap = cockpit_report.get("roadmap")
        if cockpit_roadmap and cockpit_roadmap.get("phases"):
            show_visual(charts.timeline_visual(cockpit_roadmap["phases"]))
        cockpit_plan = cockpit_report.get("financial_plan") or {}
        cockpit_allocation = [item for item in (cockpit_plan.get("budget_allocation") or []) if isinstance(item, dict)]
        if cockpit_allocation:
            budget_label = f"{charts.money(cockpit_project.get('budget'))} budget" if cockpit_project.get("budget") else "Budget"
            show_visual(charts.sankey_visual(
                "Where the budget goes",
                budget_label,
                [(item.get("category", "Category"), item.get("estimated_amount") if item.get("estimated_amount") is not None else item.get("percentage")) for item in cockpit_allocation],
                caption="Width of each flow follows the planned amount.",
                fmt=charts.money if all(item.get("estimated_amount") is not None for item in cockpit_allocation) else (lambda value: f"{value:g}%"),
            ))


elif page == "New Project":
    with st.form("project_submission"):
        st.markdown("#### Project details")
        a, b = st.columns(2)
        project_name = a.text_input("Startup / project name *")
        project_type = b.selectbox("Project type *", ["Startup", "New product", "Existing business", "Research project", "Other"])
        c, d = st.columns(2)
        industry = c.text_input("Industry / sector *", placeholder="e.g. Healthcare, FinTech")
        business_model = d.selectbox("Business model", ["Not specified", "SaaS", "Marketplace", "Freemium", "Subscription", "Service", "Hardware", "Advertising", "Other"])
        target_market = st.text_input("Target market", placeholder="e.g. SMBs in India")
        budget = st.number_input("Budget (USD)", min_value=0.0, value=50000.0, step=5000.0)
        description = st.text_area("Project description *", height=120)
        objectives = st.text_area("Objectives *", height=90)
        competitors = st.text_area("Known competitors (optional)", height=80)
        project_payload = {
            "project_name": project_name.strip(),
            "project_type": project_type,
            "industry": industry.strip(),
            "business_model": None if business_model == "Not specified" else business_model,
            "target_market": target_market.strip() or None,
            "budget": budget,
            "description": description.strip(),
            "objectives": objectives.strip(),
            "competitors": competitors.strip() or None,
        }
        submission_fingerprint = json.dumps(project_payload, sort_keys=True)
        already_submitted = st.session_state.get("last_project_submission") == submission_fingerprint
        submitted = st.form_submit_button("Project already saved" if already_submitted else "Save project", type="primary", disabled=already_submitted)

    if submitted:
        missing = [label for label, value in [("project name", project_name), ("industry", industry), ("description", description), ("objectives", objectives)] if not value.strip()]
        if missing:
            st.warning("Please fill in: " + ", ".join(missing))
        else:
            existing = next((
                item for item in rows
                if all(item.get(key) == value for key, value in project_payload.items())
            ), None)
            if existing:
                project_id = existing.get("id")
                st.session_state["last_project_submission"] = submission_fingerprint
                st.session_state["selected_project_id"] = project_id
                st.session_state["nav_page"] = "Market Analysis"
                st.session_state[f"analysis_notice_{project_id}"] = (
                    f"This exact project already exists as ID {project_id}; opened it instead of creating a duplicate."
                )
                st.rerun()
            else:
                with st.spinner("Saving project..."):
                    result = api("POST", "/projects", json=project_payload)
                if result and result.get("project_id"):
                    project_id = result["project_id"]
                    cached_project_report.clear()
                    cached_risk_detail.clear()
                    st.session_state["last_project_submission"] = submission_fingerprint
                    st.session_state["selected_project_id"] = project_id
                    st.session_state["nav_page"] = "Market Analysis"
                    if result.get("already_exists"):
                        st.session_state[f"analysis_notice_{project_id}"] = (
                            f"This exact submission already exists as project {project_id}; opened it instead of creating a duplicate."
                        )
                    else:
                        st.session_state[f"analysis_notice_{project_id}"] = (
                            f"Project saved with ID {project_id}. You can now run Market Analysis or any other module from the sidebar."
                        )
                    st.rerun()


elif page == "Project History":
    if not all_rows:
        st.info("Nothing submitted yet.")
    else:
        history_rows = []
        seen_history = set()
        for project in sorted(all_rows, key=lambda item: item.get("id") or 0):
            fingerprint = project_fingerprint(project)
            if fingerprint not in seen_history:
                seen_history.add(fingerprint)
                history_rows.append(project)
        frame = pd.DataFrame(history_rows)
        frame.insert(0, "row_number", range(1, len(frame) + 1))
        st.caption("Duplicate submissions are grouped. Number is the visible order; Project ID is the original database ID.")
        columns = [col for col in ["row_number", "id", "project_name", "project_type", "industry", "target_market", "budget"] if col in frame.columns]
        st.dataframe(
            frame[columns].rename(columns={
                "row_number": "No.",
                "id": "Project ID",
                "project_name": "Project",
                "project_type": "Type",
                "industry": "Industry",
                "target_market": "Target market",
                "budget": "Budget (USD)",
            }),
            use_container_width=True,
            hide_index=True,
        )
        if choices:
            st.markdown("#### Quick open")
            col_pick, col_btn = st.columns([3, 1])
            history_ids = list(choices)
            default_idx = history_ids.index(active_project_id) if active_project_id in history_ids else 0
            chosen_id = col_pick.selectbox(
                "Select a project from history",
                history_ids,
                index=default_idx,
                format_func=lambda pid: f"#{pid} · {choices[pid].get('project_name', 'Project')}",
                key="history_open_select",
                label_visibility="collapsed",
            )
            col_btn.button(
                "Open in Cockpit",
                type="primary",
                on_click=go,
                args=("Project Cockpit", chosen_id),
                use_container_width=True,
                key="history_open_btn",
            )


elif page == "Compare Projects":
    project_ids = list(choices)
    if len(project_ids) < 2:
        st.info("Add at least two projects to compare them.")
    else:
        st.markdown("### Compare project readiness")
        selected_ids = st.multiselect(
            "Select at least two projects",
            project_ids,
            default=project_ids[:2],
            format_func=lambda pid: f"#{pid} · {choices[pid].get('project_name', 'Project')}",
            key="compare_analysis_projects",
        )
        if len(selected_ids) < 2:
            st.info("Select two or more projects to compare risk, feasibility, and budget.")
        else:
            comparison = []
            risk_profiles = []
            with st.spinner("Loading saved project assessments..."):
                for compare_index, compare_id in enumerate(selected_ids):
                    compare_report = api("GET", f"/projects/{compare_id}/report", show_errors=False) or {}
                    project_data = choices[compare_id]
                    compare_risk = compare_report.get("risk_assessment") or {}
                    compare_feasibility = compare_report.get("feasibility") or {}
                    comparison.append({
                        "Project": f"#{compare_id} {project_data.get('project_name', 'Project')}",
                        "Budget (USD)": project_data.get("budget"),
                        "Risk score": compare_risk.get("overall_risk_score"),
                        "Risk level": compare_risk.get("risk_level", "Not generated"),
                        "Feasibility score": compare_feasibility.get("feasibility_score"),
                        "Roadmap phases": (compare_report.get("roadmap") or {}).get("total_phases"),
                    })
                    compare_detail = api("GET", f"/projects/{compare_id}/risk-assessment", allow_404=True, show_errors=False)
                    if compare_detail and compare_detail.get("risk_categories"):
                        risk_profiles.append((
                            f"#{compare_id} {project_data.get('project_name', 'Project')}",
                            [(item.get("category"), item.get("score")) for item in compare_detail["risk_categories"]],
                            charts.SERIES[compare_index % len(charts.SERIES)],
                        ))
            comparison_frame = pd.DataFrame(comparison)
            st.dataframe(comparison_frame, use_container_width=True, hide_index=True)
            st.download_button(
                "Download comparison (CSV)",
                data=comparison_frame.to_csv(index=False).encode("utf-8-sig"),
                file_name="projects_comparison.csv",
                mime="text/csv",
                key="compare_csv_download",
            )
            score_columns = comparison_frame.set_index("Project")[["Risk score", "Feasibility score"]]
            radar_col, bars_col = st.columns(2)
            with radar_col:
                show_visual(charts.radar_visual(
                    risk_profiles,
                    "Risk profile comparison",
                    "Each shape is one project. A smaller shape means lower risk.",
                ))
            with bars_col:
                if score_columns.notna().any().any():
                    st.markdown("**Risk and feasibility scores**")
                    st.bar_chart(score_columns, color=[charts.BRAND, charts.TEAL])


# --------------------------------------------------------------------------- #
# PROJECT ANALYSIS pages (one section at a time in the central content area)
# --------------------------------------------------------------------------- #
elif page == "Market Analysis":
    project_id = require_active_project(choices, active_project_id)
    if project_id is not None:
        show_project_notice(project_id)
        project = choices[project_id]
        with st.container(border=True):
            col_info, col_btn = st.columns([2.5, 1])
            col_info.markdown("#### Generate Market & Competitor Intelligence")
            col_info.caption("Analyzes market overview, target customers, opportunities, challenges, competitors, and industry trends.")
            if col_btn.button("Generate Market Analysis", type="primary", use_container_width=True, key=f"market_{project_id}"):
                with st.spinner("Generating market analysis..."):
                    result = api("POST", f"/projects/{project_id}/market-analysis", timeout=120)
                if result:
                    finish_analysis_action(project_id, "Market and competitor analysis generated.")

        market = get_saved_market(project_id)
        show_market_analysis(market)
        with st.expander("Submitted project details"):
            show_project_details(project)


elif page == "Risk Assessment":
    project_id = require_active_project(choices, active_project_id)
    if project_id is not None:
        show_project_notice(project_id)
        project_name = choices[project_id].get("project_name", "This project")
        with st.container(border=True):
            col_info, col_btn = st.columns([2.5, 1])
            col_info.markdown("#### Generate Risk Assessment")
            col_info.caption("Evaluates overall risk score, risk classification, key risk factors, and five category scores.")
            if col_btn.button("Generate Risk Assessment", type="primary", use_container_width=True, key=f"risk_{project_id}"):
                with st.spinner("Evaluating project risks..."):
                    result = api("POST", f"/projects/{project_id}/risk-assessment", timeout=120)
                if result:
                    finish_analysis_action(project_id, "Risk assessment generated.")

        risk = get_saved_risk(project_id)
        show_risk_assessment(risk, project_name)


elif page == "Early Warning System":
    project_id = require_active_project(choices, active_project_id)
    if project_id is not None:
        show_project_notice(project_id)
        project_name = choices[project_id].get("project_name", "This project")
        report = get_saved_report(project_id)
        ew_data, is_connected = get_optional_module_data("early_warning", project_id, report)
        existing_risk = get_saved_risk(project_id)

        if not is_connected:
            st.warning("Backend module not connected yet")
            show_html(charts.empty_html(
                "Early Warning System (Member 2) backend route is not mounted on the running FastAPI server yet. "
                "Merge Member 2's router (POST/GET /projects/{project_id}/early-warning) to enable ML failure predictions."
            ))
            with st.container(border=True):
                col_info, col_btn = st.columns([2.5, 1])
                col_info.markdown("#### Early Warning & Failure Prediction")
                col_info.caption("Waiting for Member 2's Early Warning System backend endpoint.")
                col_btn.button(
                    "Run Early Warning Check",
                    type="primary",
                    disabled=True,
                    use_container_width=True,
                    key=f"ew_disabled_{project_id}",
                )
            if existing_risk:
                with st.expander("Current saved Milestone 2 risk assessment (reference only)"):
                    show_risk_assessment(existing_risk, project_name)
        else:
            cfg = OPTIONAL_MODULE_ENDPOINTS.get("early_warning") or {}
            post_path = cfg.get("post") if isinstance(cfg, dict) else None
            if post_path and backend_has_route(post_path):
                with st.container(border=True):
                    col_info, col_btn = st.columns([2.5, 1])
                    col_info.markdown("#### Run Early Warning & Failure Prediction")
                    col_info.caption("Runs Member 2's trained ML failure prediction model on the latest risk assessment.")
                    if col_btn.button(
                        "Run Early Warning Check",
                        type="primary",
                        disabled=existing_risk is None,
                        use_container_width=True,
                        key=f"ew_run_{project_id}",
                    ):
                        with st.spinner("Running ML early warning model..."):
                            res = api("POST", post_path.format(project_id=project_id), timeout=120)
                        if res:
                            finish_analysis_action(project_id, "Early warning analysis completed.")
                if existing_risk is None:
                    st.info("Generate a Risk Assessment first before running Early Warning.")
            show_early_warning_results(ew_data, project_name)


elif page == "SWOT Analysis":
    project_id = require_active_project(choices, active_project_id)
    if project_id is not None:
        show_project_notice(project_id)
        with st.container(border=True):
            col_info, col_btn = st.columns([2.5, 1])
            col_info.markdown("#### Generate SWOT Analysis")
            col_info.caption("Identifies project strengths, weaknesses, opportunities, and threats.")
            if col_btn.button("Generate SWOT Analysis", type="primary", use_container_width=True, key=f"swot_{project_id}"):
                with st.spinner("Generating SWOT analysis..."):
                    result = api("POST", f"/projects/{project_id}/swot", timeout=120)
                if result:
                    finish_analysis_action(project_id, "SWOT analysis generated.")

        swot = get_saved_swot(project_id)
        show_swot_analysis(swot)


elif page == "Feasibility Analysis":
    project_id = require_active_project(choices, active_project_id)
    if project_id is not None:
        show_project_notice(project_id)
        risk = get_saved_risk(project_id)
        with st.container(border=True):
            col_info, col_btn = st.columns([2.5, 1])
            col_info.markdown("#### Generate Feasibility Assessment")
            col_info.caption("Calculated from the latest saved risk assessment.")
            if col_btn.button(
                "Generate Feasibility",
                type="primary",
                disabled=risk is None,
                use_container_width=True,
                key=f"feasibility_{project_id}",
            ):
                with st.spinner("Calculating feasibility assessment..."):
                    result = api("POST", f"/projects/{project_id}/feasibility", timeout=120)
                if result:
                    finish_analysis_action(project_id, "Feasibility assessment generated.")
        if risk is None:
            st.info("Generate a Risk Assessment first. The backend derives feasibility from the saved risk score.")

        feasibility = get_saved_feasibility(project_id)
        show_feasibility_analysis(feasibility)


elif page == "AI Recommendations":
    project_id = require_active_project(choices, active_project_id)
    if project_id is not None:
        show_project_notice(project_id)
        swot = get_saved_swot(project_id)
        with st.container(border=True):
            col_info, col_btn = st.columns([2.5, 1])
            col_info.markdown("#### Generate Strategic AI Recommendations")
            col_info.caption("Turns SWOT findings into prioritized improvements and expected benefits.")
            if col_btn.button(
                "Generate AI Recommendations",
                type="primary",
                disabled=swot is None,
                use_container_width=True,
                key=f"recommendations_{project_id}",
            ):
                with st.spinner("Generating AI recommendations..."):
                    result = api("POST", f"/projects/{project_id}/recommendations", timeout=120)
                if result:
                    finish_analysis_action(project_id, "Strategic recommendations generated.")
        if swot is None:
            st.info("Generate a SWOT Analysis first to unlock AI Recommendations.")

        recommendations = get_saved_recommendations(project_id)
        show_recommendations(recommendations)


elif page == "Financial Planning":
    project_id = require_active_project(choices, active_project_id)
    if project_id is not None:
        show_project_notice(project_id)
        with st.container(border=True):
            col_info, col_btn = st.columns([2.5, 1])
            col_info.markdown("#### Generate Financial Plan")
            col_info.caption("Produces budget allocation, business strategy, cost reduction, funding, revenue, and growth suggestions.")
            if col_btn.button(
                "Generate Financial Plan",
                type="primary",
                use_container_width=True,
                key=f"generate_financial_plan_button_{project_id}",
            ):
                with st.spinner("Generating financial plan..."):
                    result = api("POST", f"/projects/{project_id}/financial-plan", timeout=120)
                if result:
                    st.session_state[f"financial_plan_{project_id}"] = result
                    finish_analysis_action(project_id, "Financial plan generated.")

        plan = get_saved_financial_plan(project_id) or st.session_state.get(f"financial_plan_{project_id}")
        show_financial_plan(plan, choices[project_id])


elif page == "Risk Mitigation":
    project_id = require_active_project(choices, active_project_id)
    if project_id is not None:
        show_project_notice(project_id)
        risk = get_saved_risk(project_id)
        high_risks = [
            item for item in (risk or {}).get("risk_categories", [])
            if str(item.get("priority_level", "")).strip().lower() in {"high", "critical"}
        ]
        can_generate_mitigation = risk is not None and len(high_risks) > 0

        with st.container(border=True):
            col_info, col_btn = st.columns([2.5, 1])
            col_info.markdown("#### Generate Risk Mitigation Strategies")
            col_info.caption("Creates concrete risk reduction actions and expected impact for high-priority risks.")
            if col_btn.button(
                "Generate Risk Mitigation",
                type="primary",
                disabled=not can_generate_mitigation,
                use_container_width=True,
                key=f"mitigation_{project_id}",
            ):
                with st.spinner("Generating risk mitigation strategies..."):
                    result = api("POST", f"/projects/{project_id}/mitigation", timeout=120)
                if result:
                    finish_analysis_action(project_id, "Mitigation strategies generated and saved.")

        if risk is None:
            st.info("Generate a Risk Assessment first before creating mitigation strategies.")
        elif not high_risks:
            st.info("No high-priority risk categories were found in the latest risk assessment; mitigation generation targets high-priority risks.")

        mitigations = get_saved_mitigations(project_id)
        show_mitigation(mitigations, risk)


elif page == "Improvement Roadmap":
    project_id = require_active_project(choices, active_project_id)
    if project_id is not None:
        show_project_notice(project_id)
        roadmap_state = get_saved_report(project_id)
        risk_detail = get_saved_risk(project_id)
        has_high_risks = any(
            str(item.get("priority_level", "")).strip().lower() == "high"
            for item in (risk_detail or {}).get("risk_categories", [])
        )
        mitigation_ready = bool(roadmap_state.get("mitigations")) or (bool(risk_detail) and not has_high_risks)
        roadmap_checks = [
            ("Risk assessment", bool(roadmap_state.get("risk_assessment"))),
            ("SWOT", bool(roadmap_state.get("swot"))),
            ("Feasibility", bool(roadmap_state.get("feasibility"))),
            ("Mitigation" + ("" if has_high_risks else " (if high risk)"), mitigation_ready),
        ]
        roadmap_ready = all(ready for _, ready in roadmap_checks)

        with st.container(border=True):
            st.markdown("#### Generate Improvement Roadmap")
            st.caption("Build a phased action plan from the saved risk, SWOT, feasibility, and mitigation results.")
            roadmap_cols = st.columns(4)
            for col, (label, ready) in zip(roadmap_cols, roadmap_checks):
                col.markdown(f"{'✅' if ready else '⬜'} **{label}**")
                col.caption("Ready" if ready else "Generate this first")
            if st.button(
                "Generate Improvement Roadmap",
                type="primary",
                use_container_width=True,
                disabled=not roadmap_ready,
                key=f"roadmap_{project_id}",
            ):
                with st.spinner("Building phased improvement roadmap..."):
                    result = api("POST", f"/projects/{project_id}/roadmap", timeout=180)
                if result:
                    finish_analysis_action(project_id, "Improvement roadmap generated and saved.")

        roadmap = get_saved_roadmap(project_id)
        show_roadmap(
            roadmap,
            "No roadmap is available yet. Complete the required analyses above, then click Generate Improvement Roadmap.",
            project_id=project_id,
            editable=True,
        )


elif page == "What-if Analysis":
    project_id = require_active_project(choices, active_project_id)
    if project_id is not None:
        show_project_notice(project_id)
        project = choices[project_id]
        risk = get_saved_risk(project_id)
        report = get_saved_report(project_id)
        what_if_data, is_connected = get_optional_module_data("what_if", project_id, report)

        st.markdown("### Original project conditions")
        orig_score = (risk or {}).get("overall_risk_score")
        orig_level = (risk or {}).get("risk_level") or "Not assessed"
        show_html(charts.kpi_html([
            ("Original budget", charts.money(project.get("budget")), "current budget", charts.INDIGO),
            ("Industry", project.get("industry") or "Not specified", project.get("business_model") or "business model", charts.TEAL),
            ("Original risk score", f"{orig_score}/100" if orig_score is not None else "Not assessed", orig_level, charts.band_color(orig_level) if orig_score is not None else charts.SLATE),
        ]))
        left, right = st.columns(2)
        with left:
            show_html(charts.text_card_html("Target market", project.get("target_market") or "Not specified", charts.SKY))
        with right:
            show_html(charts.text_card_html("Known competitors", project.get("competitors") or "None listed", charts.MED))

        if not is_connected:
            st.warning("Backend module not connected yet")
            show_html(charts.empty_html(
                "What-if Analysis (Member 3) backend route is not mounted on the running FastAPI server yet. "
                "Merge Member 3's router (POST/GET /projects/{project_id}/what-if) to enable interactive scenario testing."
            ))
            with st.container(border=True):
                col_info, col_btn = st.columns([2.5, 1])
                col_info.markdown("#### Simulate Scenario Changes")
                col_info.caption("Waiting for Member 3's What-if Analysis backend endpoint.")
                col_btn.button(
                    "Run What-if Analysis",
                    type="primary",
                    disabled=True,
                    use_container_width=True,
                    key=f"what_if_disabled_{project_id}",
                )
        else:
            if risk is None:
                st.info("Generate a Risk Assessment first before running What-if Analysis.")
            else:
                project_budget = max(0.0, float(project.get("budget") or 0))
                with st.form(f"what_if_form_{project_id}"):
                    st.markdown("#### Scenario assumptions")
                    st.caption("Adjust budget, team experience, market validation, and competition pressure to test their impact on risk.")
                    scenario_name = st.text_input(
                        "Scenario name",
                        value="What-if scenario",
                        max_chars=100,
                        key=f"what_if_name_{project_id}",
                    )
                    b_col, s_col = st.columns(2)
                    with b_col:
                        st.markdown("**Baseline assumptions**")
                        st.metric("Original project budget", f"${project_budget:,.2f}")
                        baseline_experience = st.slider("Baseline team experience (0-100)", 0, 100, 50, key=f"wi_base_exp_{project_id}")
                        baseline_validation = st.slider("Baseline market validation (0-100)", 0, 100, 50, key=f"wi_base_val_{project_id}")
                        baseline_competition = st.slider("Baseline competition pressure (0-100)", 0, 100, 50, key=f"wi_base_comp_{project_id}")
                    with s_col:
                        st.markdown("**Modified conditions**")
                        scenario_budget = st.number_input("Modified budget (USD)", min_value=0.0, value=project_budget, step=1000.0, key=f"wi_scen_budget_{project_id}")
                        scenario_experience = st.slider("Modified team experience (0-100)", 0, 100, 50, key=f"wi_scen_exp_{project_id}")
                        scenario_validation = st.slider("Modified market validation (0-100)", 0, 100, 50, key=f"wi_scen_val_{project_id}")
                        scenario_competition = st.slider("Modified competition pressure (0-100)", 0, 100, 50, key=f"wi_scen_comp_{project_id}")
                    run_what_if = st.form_submit_button("Run What-if Analysis", type="primary")
                if run_what_if:
                    if not scenario_name.strip():
                        st.warning("Enter a scenario name.")
                    else:
                        with st.spinner("Running What-if scenario analysis..."):
                            res = api(
                                "POST",
                                f"/projects/{project_id}/what-if",
                                json={
                                    "scenario_name": scenario_name.strip(),
                                    "scenario_budget": scenario_budget,
                                    "baseline_team_experience": baseline_experience,
                                    "scenario_team_experience": scenario_experience,
                                    "baseline_market_validation": baseline_validation,
                                    "scenario_market_validation": scenario_validation,
                                    "baseline_competition_pressure": baseline_competition,
                                    "scenario_competition_pressure": scenario_competition,
                                },
                                timeout=30,
                            )
                        if res:
                            finish_analysis_action(project_id, "What-if scenario calculated and saved.")
            show_what_if_results(what_if_data, project, risk)


elif page == "Agent Analysis":
    project_id = require_active_project(choices, active_project_id)
    if project_id is not None:
        show_project_notice(project_id)
        st.markdown("### Research, math and code agents")
        st.caption("Chat with each agent separately, or run all three together. Code is never executed.")

        AGENT_CHATS = {
            "research": {
                "label": "Research agent",
                "hint": "Ask about the market, competitors or trends. The agent searches public sources.",
                "placeholder": "e.g. Who are the main competitors in this market?",
                "height": 100,
                "max_chars": 1600,
            },
            "math": {
                "label": "Math agent",
                "hint": "Enter arithmetic expressions, one per line (up to 10). The agent calculates them exactly and explains what they mean for the project. You can also ask a follow-up question.",
                "placeholder": "10000 * 12\n50000 / 1000",
                "height": 100,
                "max_chars": 1600,
            },
            "code": {
                "label": "Code review agent",
                "hint": "Paste code for a static review, then ask follow-up questions about it. Code is never executed.",
                "placeholder": "Paste a source snippet for static review.",
                "height": 180,
                "max_chars": 20000,
            },
        }

        def agent_chat(agent):
            config = AGENT_CHATS[agent]
            history_key = f"agent_chat_{agent}_{project_id}"
            history = st.session_state.setdefault(history_key, [])
            st.caption(config["hint"])
            history_box = st.container()

            with st.form(f"agent_chat_form_{agent}_{project_id}", clear_on_submit=True):
                message = st.text_area(
                    f"Message to the {config['label'].lower()}",
                    height=config["height"],
                    max_chars=config["max_chars"],
                    placeholder=config["placeholder"],
                )
                send_col, clear_col = st.columns(2)
                sent = send_col.form_submit_button("Send", type="primary")
                cleared = clear_col.form_submit_button("Clear chat")

            if cleared:
                history.clear()
            elif sent:
                text = message.strip()
                lines = [line for line in text.splitlines() if line.strip()]
                if not text:
                    st.warning("Type a message first.")
                elif agent == "math" and len(lines) > 10:
                    st.warning("Enter no more than 10 lines.")
                else:
                    with st.spinner(f"{config['label']} is working..."):
                        result = api(
                            "POST",
                            f"/projects/{project_id}/agents/{agent}",
                            json={"message": text, "history": history[-10:]},
                            timeout=240,
                        )
                    if result:
                        history.append({"role": "user", "content": text})
                        history.append({"role": "assistant", "content": result.get("reply", "")})

            with history_box:
                if not history:
                    st.info(f"No messages yet. Start a chat with the {config['label'].lower()} below.")
                for turn in history:
                    with st.chat_message(turn["role"]):
                        if turn["role"] == "user" and agent in ("math", "code"):
                            st.code(turn["content"], language=None)
                        else:
                            st.markdown(turn["content"])

        tab_research, tab_math, tab_code, tab_all = st.tabs(
            ["Research agent", "Math agent", "Code review agent", "Run all agents"]
        )
        with tab_research:
            agent_chat("research")
        with tab_math:
            agent_chat("math")
        with tab_code:
            agent_chat("code")

        with tab_all:
            st.caption("Runs research, math and code review together. This is the analysis saved to the project report.")
            with st.form(f"agent_analysis_form_{project_id}"):
                code_sample = st.text_area(
                    "Code sample to review *",
                    height=160,
                    max_chars=20000,
                    placeholder="Paste a source snippet for static review.",
                )
                calculations_text = st.text_area(
                    "Arithmetic calculations (one expression per line) *",
                    height=90,
                    max_chars=1600,
                    placeholder="10000 * 12\n50000 / 1000",
                )
                run_agents = st.form_submit_button("Run project agents", type="primary")

            if run_agents:
                calculations = [line.strip() for line in calculations_text.splitlines() if line.strip()]
                if not code_sample.strip():
                    st.warning("Add a code sample for the code analysis agent.")
                elif not calculations:
                    st.warning("Add at least one arithmetic expression for the math agent.")
                elif len(calculations) > 10:
                    st.warning("Enter no more than 10 arithmetic expressions.")
                else:
                    with st.spinner("Running research, math, and code agents..."):
                        result = api(
                            "POST",
                            f"/projects/{project_id}/agent-analysis",
                            json={"code_sample": code_sample, "calculations": calculations},
                            timeout=240,
                        )
                    if result:
                        st.session_state[f"agent_analysis_{project_id}"] = result
                        finish_analysis_action(project_id, "Project agents completed their analysis.")

            agent_result = st.session_state.get(f"agent_analysis_{project_id}") or get_saved_agent_analysis(project_id)
            if agent_result:
                show_agent_results(agent_result)
            else:
                st.info("No agent analysis has been saved yet. Submit a code sample and calculations above to run the agents.")

# --------------------------------------------------------------------------- #
# REPORTS page
# --------------------------------------------------------------------------- #
elif page == "Comprehensive Project Report":
    project_id = require_active_project(choices, active_project_id)
    if project_id is not None:
        project = choices[project_id]
        report = dict(get_saved_report(project_id))
        detailed_risk = get_saved_risk(project_id)

        # Ensure every saved analysis is populated even if /report omits or lags on any section
        if not report.get("market_analysis"):
            report["market_analysis"] = get_saved_market(project_id)
        if not report.get("swot"):
            report["swot"] = get_saved_swot(project_id)
        if not report.get("feasibility"):
            report["feasibility"] = get_saved_feasibility(project_id)
        if not report.get("recommendations"):
            report["recommendations"] = get_saved_recommendations(project_id) or []
        if not report.get("financial_plan"):
            report["financial_plan"] = get_saved_financial_plan(project_id)
        if not report.get("mitigations"):
            report["mitigations"] = get_saved_mitigations(project_id) or []
        if not report.get("roadmap"):
            report["roadmap"] = get_saved_roadmap(project_id)
        if not report.get("agent_analysis"):
            report["agent_analysis"] = get_saved_agent_analysis(project_id)

        early_warning_data, early_warning_connected = get_optional_module_data("early_warning", project_id, report)
        what_if_data, what_if_connected = get_optional_module_data("what_if", project_id, report)

        risk_data = detailed_risk or report.get("risk_assessment") or {}
        feasibility_data = report.get("feasibility") or {}
        core_sections = {
            "Market": report.get("market_analysis"),
            "Risk": report.get("risk_assessment") or detailed_risk,
            "SWOT": report.get("swot"),
            "Feasibility": report.get("feasibility"),
            "Recommendations": report.get("recommendations"),
            "Financial plan": report.get("financial_plan"),
            "Mitigation": report.get("mitigations"),
            "Roadmap": report.get("roadmap"),
            "Agents": report.get("agent_analysis"),
        }
        completed = sum(bool(value) for value in core_sections.values())
        risk_score = risk_data.get("overall_risk_score")
        risk_level = risk_data.get("risk_level")
        success_probability = risk_data.get("success_probability")
        feasibility_score = feasibility_data.get("feasibility_score")

        st.markdown(f"### {project.get('project_name', 'Project')} — Comprehensive Report")
        show_html(charts.kpi_html([
            (
                "Risk score",
                f"{risk_score}/100" if risk_score is not None else "Not generated",
                risk_level or "Generate it on the Risk Assessment page",
                charts.band_color(risk_level or risk_score) if risk_score is not None else charts.SLATE,
            ),
            (
                "Success estimate",
                f"{success_probability}%" if success_probability is not None else "Not generated",
                "100 minus the risk score",
                charts.band_color(charts.risk_band(success_probability), success=True) if success_probability is not None else charts.SLATE,
            ),
            (
                "Feasibility",
                f"{feasibility_score}%" if feasibility_score is not None else "Not generated",
                feasibility_data.get("feasibility_level") or "Calculated from the risk score",
                charts.band_color(feasibility_data.get("feasibility_level") or "", success=True) if feasibility_score is not None else charts.SLATE,
            ),
            ("Sections ready", f"{completed} of {len(core_sections)}", "core analyses saved", charts.TEAL),
        ]))

        pipeline_steps = [("Project", True)] + [(label, bool(val)) for label, val in core_sections.items()]
        if early_warning_connected:
            pipeline_steps.append(("Early Warning", bool(early_warning_data)))
        if what_if_connected:
            pipeline_steps.append(("What-if", bool(what_if_data)))
        show_html(charts.pipeline_html(pipeline_steps, "Analysis progress"))

        gauge_col, completion_col = st.columns(2)
        with gauge_col:
            if risk_data:
                show_visual(charts.risk_summary_visual(risk_data))
            else:
                st.info("Generate a risk assessment to see the risk gauge.")
        with completion_col:
            show_visual(charts.donut_visual(
                "Analysis completion",
                [("Ready", completed, charts.LOW), ("Not generated", len(core_sections) - completed, "#C5CEE0")],
                center_value=f"{completed}/{len(core_sections)}", center_label="sections",
                caption="Core report sections that have been generated and saved.",
            ))

        export_report = dict(report)
        export_report.setdefault("project", project)
        if detailed_risk:
            export_report["risk_assessment"] = detailed_risk
        export_report["early_warning"] = (
            early_warning_data if early_warning_connected else "Backend module not connected yet"
        )
        export_report["what_if_analysis"] = (
            what_if_data if what_if_connected else "Backend module not connected yet"
        )

        if backend_has_route("/projects/{project_id}/comprehensive-report"):
            show_project_notice(project_id)
            if st.button("Save Comprehensive Report Snapshot", key=f"save_comp_report_{project_id}"):
                with st.spinner("Saving comprehensive report snapshot..."):
                    saved_snap = api("POST", f"/projects/{project_id}/comprehensive-report", timeout=30)
                if saved_snap:
                    finish_analysis_action(project_id, "Comprehensive assessment report saved.")
            comp_snap = api("GET", f"/projects/{project_id}/comprehensive-report", allow_404=True, show_errors=False)
            if comp_snap and comp_snap.get("executive_summary"):
                show_html(charts.text_card_html(
                    "Saved executive summary",
                    " ".join(comp_snap.get("executive_summary") or []),
                    charts.INDIGO,
                ))

        dl1, dl2, dl3 = st.columns(3)
        dl1.download_button(
            "Download project report (JSON)",
            data=json.dumps(export_report, indent=2, ensure_ascii=False, default=str),
            file_name=f"project_{project_id}_report.json",
            mime="application/json",
            use_container_width=True,
            key=f"analysis_report_download_{project_id}",
        )
        dl2.download_button(
            "Download all analyses (CSV)",
            data=report_csv(export_report),
            file_name=f"project_{project_id}_report.csv",
            mime="text/csv",
            use_container_width=True,
            key=f"analysis_report_csv_download_{project_id}",
        )
        dl3.download_button(
            "Download printable report (HTML)",
            data=printable_report_html(export_report),
            file_name=f"project_{project_id}_report.html",
            mime="text/html",
            use_container_width=True,
            key=f"analysis_report_html_download_{project_id}",
        )

        st.markdown("---")
        st.markdown("### 1. Project details")
        show_project_details(export_report.get("project") or project)

        st.markdown("---")
        st.markdown("### 2. Market analysis")
        show_market_analysis(report.get("market_analysis"))

        st.markdown("---")
        st.markdown("### 3. Risk assessment")
        show_risk_assessment(detailed_risk or report.get("risk_assessment"), project.get("project_name", "This project"))

        st.markdown("---")
        st.markdown("### 4. Early warning results")
        if early_warning_connected:
            show_early_warning_results(early_warning_data, project.get("project_name", "This project"))
        else:
            st.info("Backend module not connected yet. Early warning results will appear here once Member 2 connects the module.")

        st.markdown("---")
        st.markdown("### 5. SWOT analysis")
        show_swot_analysis(report.get("swot"))

        st.markdown("---")
        st.markdown("### 6. Feasibility")
        show_feasibility_analysis(report.get("feasibility"))

        st.markdown("---")
        st.markdown("### 7. AI recommendations")
        show_recommendations(report.get("recommendations"))

        st.markdown("---")
        st.markdown("### 8. Risk mitigation")
        show_mitigation(
            report.get("mitigations"),
            detailed_risk,
            "Risk mitigation strategies have not been generated yet.",
        )

        st.markdown("---")
        st.markdown("### 9. Financial planning")
        show_financial_plan(report.get("financial_plan"), project)

        st.markdown("---")
        st.markdown("### 10. Improvement roadmap")
        show_roadmap(
            report.get("roadmap"),
            "The improvement roadmap has not been generated yet.",
            project_id=project_id,
            editable=False,
        )

        st.markdown("---")
        st.markdown("### 11. Agent analysis")
        agent_result = report.get("agent_analysis")
        if agent_result:
            show_agent_results(agent_result)
        else:
            st.info("Agent analysis results have not been generated yet.")

        st.markdown("---")
        st.markdown("### 12. What-if analysis results")
        if what_if_connected:
            show_what_if_results(what_if_data, project, detailed_risk)
        else:
            st.info("Backend module not connected yet. What-if analysis results will appear here once Member 3 connects the module.")
