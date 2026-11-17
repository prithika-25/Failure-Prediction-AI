"""Streamlit frontend for the FastAPI Failure Prediction AI backend."""
import json
import os

import pandas as pd
import requests
import streamlit as st


API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")

st.set_page_config(page_title="Failure Prediction AI", page_icon="📡", layout="wide")
st.markdown("""
<style>
  .stApp { background: #f5f7fb; }
  [data-testid="stHeader"] { background: rgba(245,247,251,.92); }
  .block-container { max-width: 1440px; padding-top: 1.6rem; padding-bottom: 3rem; }
  h1, h2, h3 { color: #14213d; letter-spacing: -.025em; }
  [data-testid="stMetric"] { background: #fff; border: 1px solid #e7ebf3; padding: 18px 20px; border-radius: 16px; box-shadow: 0 4px 16px rgba(28,44,78,.045); }
  div.stButton > button, div.stDownloadButton > button { border-radius: 10px; font-weight: 600; }
  [data-testid="stDataFrame"] { border: 1px solid #e7ebf3; border-radius: 12px; overflow: hidden; }
  [data-testid="stForm"] { background: white; border: 1px solid #e7ebf3; border-radius: 16px; padding: 22px; }
</style>
""", unsafe_allow_html=True)


def api(method, path, **kwargs):
    """Call the backend and show a useful message for API/network errors."""
    try:
        response = requests.request(method, f"{API_URL}{path}", timeout=kwargs.pop("timeout", 30), **kwargs)
        if response.status_code >= 400:
            try:
                detail = response.json().get("detail", response.text)
            except (ValueError, AttributeError):
                detail = response.text
            st.error(f"API error {response.status_code}: {detail}")
            return None
        if response.status_code == 204 or not response.content:
            return True
        return response.json()
    except requests.exceptions.RequestException as exc:
        st.error(f"Cannot reach the backend at {API_URL}. Start the FastAPI server and try again. ({exc})")
        return None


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


def show_report(report):
    project = report.get("project") or {}
    market = report.get("market_analysis")
    swot = report.get("swot")
    recommendations = report.get("recommendations") or []

    st.subheader(f"📡 {project.get('project_name', 'Project analysis')}")
    st.caption("Market estimates and AI generated analysis should be checked against their cited sources.")

    if market:
        st.markdown("### Market and competitor analysis")
        left, right = st.columns(2)
        with left:
            st.markdown("**Market overview**")
            st.write(market.get("market_overview") or "Not available")
            st.markdown("**Target customers**")
            st.write(market.get("target_customers") or "Not available")
            st.markdown("**Opportunities**")
            show_items(market.get("market_opportunities"), "opportunities")
            st.markdown("**Challenges**")
            show_items(market.get("market_challenges"), "challenges")
        with right:
            st.markdown("**Competitors**")
            competitors = as_list(market.get("competitors"))
            if competitors:
                for competitor in competitors:
                    if isinstance(competitor, dict):
                        st.markdown(f"#### {competitor.get('name', 'Competitor')}")
                        if competitor.get("website"):
                            st.markdown(f"[Website]({competitor['website']})")
                        st.write(competitor.get("product", ""))
                        fields = {k.replace("_", " ").title(): v for k, v in competitor.items() if k not in {"name", "website", "product"} and v not in (None, "")}
                        st.json(fields, expanded=False)
                    else:
                        st.write(competitor)
            else:
                st.caption("No competitors returned.")
            st.markdown("**Industry trends**")
            show_items(market.get("industry_trends"), "industry trends")
        sources = as_list(market.get("sources"))
        with st.expander("Sources and evidence"):
            show_items(sources, "sources")
    else:
        st.info("Market analysis has not been generated yet.")

    if swot:
        st.markdown("### SWOT analysis")
        cols = st.columns(2)
        for col, title, field in zip(cols * 2, ["Strengths", "Weaknesses", "Opportunities", "Threats"], ["strengths", "weaknesses", "opportunities", "threats"]):
            with col:
                st.markdown(f"**{title}**")
                show_items(swot.get(field), title)
    else:
        st.info("SWOT analysis has not been generated yet.")

    if recommendations:
        st.markdown("### Recommendations")
        for item in recommendations:
            priority = item.get("priority", "")
            st.markdown(f"**{priority}: {item.get('recommendation_text', 'Recommendation')}**")
            if item.get("expected_benefit"):
                st.write(item["expected_benefit"])
    else:
        st.info("Recommendations have not been generated yet.")

    download = json.dumps(report, indent=2, ensure_ascii=False, default=str)
    st.download_button("⬇ Download project report (JSON)", download, f"project_report_{project.get('id', 'analysis')}.json", mime="application/json")


def open_project(project_id):
    report = api("GET", f"/projects/{project_id}/report")
    if report:
        st.session_state["selected_report"] = report
        st.session_state["selected_project_id"] = project_id


st.markdown("# 📡 Failure Prediction AI")
st.markdown("### Startup & Project Risk Analyzer")
st.caption("PROJECT SUBMISSION  /  MARKET INTELLIGENCE  /  SWOT  /  RECOMMENDATIONS")

rows = api("GET", "/projects") or []
dashboard, submission, history = st.tabs(["📊 Dashboard", "📝 New submission", "🗂️ Project history"])

with dashboard:
    st.subheader("Workspace overview")
    st.caption("Projects saved by the FastAPI backend.")
    total_budget = sum(float(project.get("budget") or 0) for project in rows)
    industries = {project.get("industry") for project in rows if project.get("industry")}
    a, b, c = st.columns(3)
    a.metric("Projects submitted", len(rows))
    b.metric("Industries explored", len(industries))
    c.metric("Combined budgets", f"${total_budget:,.0f}")
    if rows:
        st.markdown("#### Recent projects")
        frame = pd.DataFrame(rows)
        columns = [col for col in ["id", "project_name", "project_type", "industry", "target_market", "budget"] if col in frame.columns]
        st.dataframe(frame[columns].rename(columns={"id": "ID", "project_name": "Project", "project_type": "Type", "industry": "Industry", "target_market": "Target market", "budget": "Budget (USD)"}), use_container_width=True, hide_index=True)
    else:
        st.info("No projects yet. Open **New submission** to analyze your first idea.")

with submission:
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
        submitted = st.form_submit_button("Save project", type="primary")

    if submitted:
        missing = [label for label, value in [("project name", project_name), ("industry", industry), ("description", description), ("objectives", objectives)] if not value.strip()]
        if missing:
            st.warning("Please fill in: " + ", ".join(missing))
        else:
            result = api("POST", "/projects", json={
                "project_name": project_name.strip(),
                "project_type": project_type,
                "industry": industry.strip(),
                "business_model": None if business_model == "Not specified" else business_model,
                "target_market": target_market.strip() or None,
                "budget": budget,
                "description": description.strip(),
                "objectives": objectives.strip(),
                "competitors": competitors.strip() or None,
            })
            if result and result.get("project_id"):
                project_id = result["project_id"]
                st.session_state["selected_project_id"] = project_id
                st.success(f"Project saved with ID {project_id}.")
                st.rerun()

with history:
    if not rows:
        st.info("Nothing submitted yet.")
    else:
        choices = {project.get("id"): project for project in rows if project.get("id") is not None}
        project_id = st.selectbox("Choose a project", list(choices), format_func=lambda pid: f"#{pid} · {choices[pid].get('project_name', 'Project')}")
        col1, col2, col3, col4 = st.columns(4)
        if col1.button("Open report", use_container_width=True):
            open_project(project_id)
        if col2.button("Generate market analysis", use_container_width=True):
            result = api("POST", f"/projects/{project_id}/market-analysis", timeout=120)
            if result:
                st.success("Market and competitor analysis generated.")
                open_project(project_id)
        if col3.button("Generate SWOT", use_container_width=True):
            result = api("POST", f"/projects/{project_id}/swot", timeout=120)
            if result:
                st.success("SWOT analysis generated.")
                open_project(project_id)
        if col4.button("Generate recommendations", use_container_width=True):
            result = api("POST", f"/projects/{project_id}/recommendations", timeout=120)
            if result:
                st.success("Recommendations generated.")
                open_project(project_id)

selected_id = st.session_state.get("selected_project_id")
if selected_id:
    report = api("GET", f"/projects/{selected_id}/report")
    if report:
        st.markdown("---")
        st.markdown("### Selected project report")
        show_report(report)
