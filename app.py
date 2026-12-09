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
        if show_errors:
            st.error(f"Cannot reach the backend at {API_URL}. Start the FastAPI server and try again. ({exc})")
        return None


def finish_analysis_action(project_id, message):
    """Show a success notice after the saved result has been reloaded."""
    st.session_state[f"analysis_notice_{project_id}"] = message
    st.rerun()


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


def get_saved_risk(project_id):
    """Risk is optional until the user generates the first assessment."""
    return api("GET", f"/projects/{project_id}/risk-assessment", allow_404=True)


def get_saved_feasibility(project_id):
    """Feasibility is optional until a risk assessment has been generated."""
    return api("GET", f"/projects/{project_id}/feasibility", allow_404=True)


def show_market_analysis(market):
    st.markdown("### Market and competitor analysis")
    if not market:
        st.info("Market analysis has not been generated yet.")
        return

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
        if not competitors:
            st.caption("No competitor information available.")
        for competitor in competitors:
            if not isinstance(competitor, dict):
                st.write(competitor)
                continue
            st.markdown(f"#### {competitor.get('name', 'Competitor')}")
            website = competitor.get("website")
            if website and str(website).lower().startswith(("https://", "http://")):
                st.markdown(f"[Website]({website})")
            elif website:
                st.caption(f"Website: {website}")
            if competitor.get("product"):
                st.write(competitor["product"])
            for key, value in competitor.items():
                if key in {"name", "website", "product"} or value in (None, "", []):
                    continue
                label = key.replace("_", " ").title()
                if isinstance(value, list):
                    st.markdown(f"**{label}:**")
                    show_items(value, label)
                else:
                    st.markdown(f"- **{label}:** {value}")
        st.markdown("**Industry trends**")
        show_items(market.get("industry_trends"), "industry trends")
    with st.expander("Sources and evidence"):
        show_items(market.get("sources"), "sources")


def show_recommendations(recommendations):
    if recommendations is None:
        return
    st.markdown("### Recommendations")
    if not recommendations:
        st.info("Recommendations have not been generated yet.")
        return
    for item in recommendations:
        st.markdown(f"**{item.get('priority', 'Priority not set')}: {item.get('recommendation_text', 'Recommendation')}**")
        if item.get("expected_benefit"):
            st.write(item["expected_benefit"])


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


def show_assessment(risk, swot, feasibility, report):
    project = (report or {}).get("project") or {}
    st.subheader(f"📡 {project.get('project_name', 'Project assessment')}")
    risk_col, swot_col, feasibility_col = st.columns(3)

    with risk_col:
        st.markdown("### Risk Score")
        if risk is None:
            st.info("Not generated yet")
        else:
            score = risk.get("overall_risk_score")
            if score is not None:
                st.metric(f"Overall risk · {risk.get('risk_level', 'Unrated')}", f"{score}/100")
                st.progress(max(0, min(100, score)) / 100)
            probability = risk.get("success_probability")
            if probability is not None:
                st.markdown(f"**Success estimate · {risk.get('success_label', '')}**")
                st.progress(max(0, min(100, probability)) / 100)
                st.caption(f"{probability}%")
                st.caption("This estimate is a linear mapping from the risk score, not a calibrated failure-prediction probability.")
            st.markdown("**Key risk factors**")
            factors = risk.get("key_risk_factors") or []
            if not factors:
                st.caption("No key risk factors returned.")
            for factor in factors:
                st.markdown(f"**{factor.get('category', 'Risk')} · {factor.get('score', '—')}/100 · {factor.get('priority_level', '')}**")
                st.write(factor.get("description", ""))
            if risk.get("risk_categories"):
                with st.expander("All risk categories"):
                    for category in risk["risk_categories"]:
                        st.markdown(f"**{category.get('category', 'Risk')} · {category.get('score', '—')}/100**")
                        st.write(category.get("description", ""))
            if risk.get("disclaimer"):
                st.caption(risk["disclaimer"])

    with swot_col:
        st.markdown("### SWOT Analysis")
        if swot is None:
            st.info("Not generated yet")
        else:
            quadrants = [
                ("Strengths", "strengths", "#e9f7ef"), ("Weaknesses", "weaknesses", "#fdecec"),
                ("Opportunities", "opportunities", "#eaf3ff"), ("Threats", "threats", "#fff2e5"),
            ]
            for title, key, color in quadrants:
                st.markdown(f"<div style='background:{color};padding:10px 12px;border-radius:10px;margin:8px 0'><b>{title}</b></div>", unsafe_allow_html=True)
                items = as_list(swot.get(key) if isinstance(swot, dict) else None)
                if items:
                    for item in items:
                        if isinstance(item, dict):
                            item = item.get("text") or item.get("point") or item.get("description") or item.get("item") or item
                        st.markdown(f"- {item}")
                else:
                    st.caption("No items returned.")

    with feasibility_col:
        st.markdown("### Project Feasibility")
        if feasibility is None:
            st.info("Not generated yet")
        else:
            score = feasibility.get("feasibility_score")
            if score is not None:
                label = feasibility.get("feasibility_level", feasibility.get("feasibility_label", "Unrated"))
                st.metric(f"Feasibility · {label}", f"{score}%")
                st.progress(max(0, min(100, score)) / 100)
            if feasibility.get("explanation"):
                st.write(feasibility["explanation"])
            for label, key in [
                ("Team capability", "team_capability"),
                ("Competitive advantage", "competitive_advantage"),
                ("Resource availability", "resource_availability"),
                ("Financial sustainability", "financial_sustainability"),
            ]:
                value = (feasibility.get("metrics") or {}).get(key)
                if value is not None:
                    st.caption(f"{label}: {value}%")
                    st.progress(max(0, min(100, value)) / 100)

    st.markdown("---")
    show_market_analysis((report or {}).get("market_analysis"))
    show_recommendations((report or {}).get("recommendations"))
    combined_report = {
        "project": project,
        "market_analysis": (report or {}).get("market_analysis"),
        "recommendations": (report or {}).get("recommendations"),
        "swot": swot,
        "risk_assessment": risk,
        "feasibility": feasibility,
        "mitigations": (report or {}).get("mitigations", []),
        "financial_plan": (report or {}).get("financial_plan"),
        "agent_analysis": (report or {}).get("agent_analysis"),
    }
    download = json.dumps(combined_report, indent=2, ensure_ascii=False, default=str)
    st.download_button("⬇ Download project report (JSON)", download, f"project_report_{project.get('id', 'assessment')}.json", mime="application/json")


def open_project(project_id):
    st.session_state["selected_project_id"] = project_id


st.markdown("# 📡 Failure Prediction AI")
st.markdown("### Startup & Project Risk Analyzer")
st.caption("PROJECT SUBMISSION  /  MARKET INTELLIGENCE  /  SWOT  /  RISK  /  FEASIBILITY")

rows = api("GET", "/projects") or []
unique_rows = []
seen_projects = set()
for project in rows:
    # Backend records have different IDs/timestamps even when a double submit
    # created the same project twice. Group those identical submissions in UI.
    fingerprint = json.dumps(
        {key: value for key, value in project.items() if key not in {"id", "created_at"}},
        sort_keys=True,
        default=str,
    )
    if fingerprint not in seen_projects:
        seen_projects.add(fingerprint)
        unique_rows.append(project)
rows = unique_rows
dashboard, submission, history, risk_assessment, analysis_pages = st.tabs([
    "📊 Dashboard",
    "📝 New submission",
    "🗂️ Project history",
    "🧭 Risk Assessment",
    "📑 Analysis Pages",
])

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
                st.info(f"This exact project already exists as ID {project_id}; opening it instead of creating a duplicate.")
                st.rerun()
            else:
                result = api("POST", "/projects", json=project_payload)
                if result and result.get("project_id"):
                    project_id = result["project_id"]
                    st.session_state["last_project_submission"] = submission_fingerprint
                    st.session_state["selected_project_id"] = project_id
                    if result.get("already_exists"):
                        st.info(f"This exact submission already exists as project {project_id}; opening it instead of creating a duplicate.")
                    else:
                        st.success(f"Project saved with ID {project_id}.")
                    st.rerun()

with history:
    if not rows:
        st.info("Nothing submitted yet.")
    else:
        frame = pd.DataFrame(rows)
        columns = [col for col in ["id", "project_name", "project_type", "industry", "target_market", "budget"] if col in frame.columns]
        st.dataframe(frame[columns].rename(columns={"id": "ID", "project_name": "Project", "project_type": "Type", "industry": "Industry", "target_market": "Target market", "budget": "Budget (USD)"}), use_container_width=True, hide_index=True)

with risk_assessment:
    st.subheader("Risk Assessment")
    st.caption("Market analysis, SWOT, recommendations, risk scoring, financial planning, mitigation, and the LangChain agents use GEMINI_API_KEY. When OPENROUTER_API_KEY is set, risk scoring, financial planning, and the agents use OpenRouter instead. Feasibility is calculated from the saved risk assessment.")
    choices = {project.get("id"): project for project in rows if project.get("id") is not None}
    if not choices:
        st.info("Submit a project first to assess its risk and feasibility.")
    else:
        project_ids = list(choices)
        current_id = st.session_state.get("selected_project_id")
        default_index = project_ids.index(current_id) if current_id in choices else 0
        project_id = st.selectbox("Choose a project", project_ids, index=default_index, format_func=lambda pid: f"#{pid} · {choices[pid].get('project_name', 'Project')}")
        open_project(project_id)
        notice = st.session_state.pop(f"analysis_notice_{project_id}", None)
        if notice:
            st.success(notice)
        risk = get_saved_risk(project_id)
        st.markdown("### Project analyses")
        st.caption("Run each analysis separately. Generated results are saved to the selected project.")
        analysis_cols = st.columns(2)
        with analysis_cols[0]:
            st.markdown("**Market analysis**")
            st.caption("Review customers, competitors, opportunities, and challenges.")
            if st.button("Generate Market Analysis", use_container_width=True, key=f"market_{project_id}"):
                result = api("POST", f"/projects/{project_id}/market-analysis", timeout=120)
                if result:
                    finish_analysis_action(project_id, "Market and competitor analysis generated.")
        with analysis_cols[1]:
            st.markdown("**Risk assessment**")
            st.caption("Score the main project risks and estimate success.")
            if st.button("Generate Risk Assessment", use_container_width=True, key=f"risk_{project_id}"):
                result = api("POST", f"/projects/{project_id}/risk-assessment", timeout=120)
                if result:
                    finish_analysis_action(project_id, "Risk assessment generated.")
        analysis_cols = st.columns(2)
        with analysis_cols[0]:
            st.markdown("**SWOT analysis**")
            st.caption("Summarize strengths, weaknesses, opportunities, and threats.")
            if st.button("Generate SWOT", use_container_width=True, key=f"swot_{project_id}"):
                result = api("POST", f"/projects/{project_id}/swot", timeout=120)
                if result:
                    finish_analysis_action(project_id, "SWOT analysis generated.")
        with analysis_cols[1]:
            st.markdown("**Feasibility**")
            st.caption("Calculated from the latest saved risk assessment.")
            if st.button("Generate Feasibility", use_container_width=True, disabled=risk is None, key=f"feasibility_{project_id}"):
                result = api("POST", f"/projects/{project_id}/feasibility", timeout=120)
                if result:
                    finish_analysis_action(project_id, "Feasibility assessment generated.")

        st.markdown("### Planning and risk actions")
        planning_cols = st.columns(3)
        with planning_cols[0]:
            st.markdown("**Strategic recommendations**")
            st.caption("Turn SWOT findings into suggested next steps.")
            if st.button("Generate Strategic Recommendations", use_container_width=True, key=f"recommendations_{project_id}"):
                result = api("POST", f"/projects/{project_id}/recommendations", timeout=120, show_errors=False)
                if result:
                    finish_analysis_action(project_id, "Strategic recommendations generated.")
                else:
                    st.warning("Could not generate recommendations. Check that SWOT is available and the AI provider is responding.")
        with planning_cols[1]:
            st.markdown("**Financial plan**")
            st.caption("Includes budget, strategy, expansion, and growth suggestions.")
            if st.button("Generate Financial Plan", use_container_width=True, key=f"financial_plan_{project_id}"):
                result = api("POST", f"/projects/{project_id}/financial-plan", timeout=120, show_errors=False)
                if result:
                    st.session_state[f"financial_plan_{project_id}"] = result
                    finish_analysis_action(project_id, "Financial plan generated.")
                else:
                    st.warning("Could not generate the financial plan. Check the AI provider and try again.")
        with planning_cols[2]:
            st.markdown("**Risk mitigation**")
            st.caption("Create actions for high-priority risks.")
            if st.button("Generate Risk Mitigation", use_container_width=True, key=f"mitigation_{project_id}"):
                result = api("POST", f"/projects/{project_id}/mitigation", timeout=120)
                if result:
                    finish_analysis_action(project_id, "Mitigation strategies generated and saved.")

        roadmap_state = api("GET", f"/projects/{project_id}/report", show_errors=False) or {}
        roadmap_checks = [
            ("Risk assessment", bool(roadmap_state.get("risk_assessment"))),
            ("SWOT", bool(roadmap_state.get("swot"))),
            ("Feasibility", bool(roadmap_state.get("feasibility"))),
            ("Mitigation", bool(roadmap_state.get("mitigations"))),
        ]
        roadmap_ready = all(ready for _, ready in roadmap_checks)
        with st.container(border=True):
            st.markdown("### Improvement roadmap")
            st.caption("Build a phased action plan from the saved risk, SWOT, feasibility, and mitigation results.")
            roadmap_cols = st.columns(4)
            for col, (label, ready) in zip(roadmap_cols, roadmap_checks):
                col.markdown(f"{'✅' if ready else '⬜'} **{label}**")
                col.caption("Ready" if ready else "Generate this first")
            if st.button(
                "Generate Improvement Roadmap",
                use_container_width=True,
                disabled=not roadmap_ready,
                key=f"roadmap_{project_id}",
            ):
                result = api("POST", f"/projects/{project_id}/roadmap", timeout=180)
                if result:
                    finish_analysis_action(project_id, "Improvement roadmap generated and saved.")
        with st.expander("Research, math and code agents"):
            st.caption("The agents research public sources, check the calculations, and statically review the code sample. Code is not executed.")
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
                    result = api(
                        "POST",
                        f"/projects/{project_id}/agent-analysis",
                        json={"code_sample": code_sample, "calculations": calculations},
                        timeout=240,
                    )
                    if result:
                        st.session_state[f"agent_analysis_{project_id}"] = result
                        st.success("Project agents completed their analysis.")
            agent_result = st.session_state.get(f"agent_analysis_{project_id}") or api(
                "GET", f"/projects/{project_id}/agent-analysis", allow_404=True, show_errors=False
            )
            if agent_result:
                st.markdown("**Research agent**")
                st.write(agent_result.get("research", "No research result returned."))
                st.markdown("**Math agent**")
                math_result = agent_result.get("math") or {}
                for item in math_result.get("calculations", []):
                    st.markdown(f"- `{item.get('expression')}` = **{item.get('result')}**")
                st.write(math_result.get("analysis", "No quantitative analysis returned."))
                st.markdown("**Code agent**")
                st.write(agent_result.get("code_analysis", "No code review returned."))
                with st.expander("Agent coordination details"):
                    st.json(agent_result.get("coordination_context", {}))
        st.markdown("---")
        with st.container(border=True):
            st.markdown("### What-if analysis")
            st.caption(
                "Change project assumptions to compare risk against the latest saved assessment. "
                "Experience, market validation, and competition are 0-100 estimates; the baseline "
                "values are assumptions you can adjust."
            )
            if risk is None:
                st.info("Generate a risk assessment before running What-if analysis.")
            else:
                project_budget = max(0.0, float(choices[project_id].get("budget") or 0))
                with st.form(f"what_if_form_{project_id}"):
                    scenario_name = st.text_input(
                        "Scenario name",
                        value="What-if scenario",
                        max_chars=100,
                    )
                    baseline_col, scenario_col = st.columns(2)
                    with baseline_col:
                        st.markdown("**Current / baseline assumptions**")
                        st.metric("Current project budget", f"${project_budget:,.2f}")
                        baseline_experience = st.slider(
                            "Current team experience (0=limited, 100=strong)",
                            0,
                            100,
                            50,
                            key=f"what_if_baseline_experience_{project_id}",
                        )
                        baseline_validation = st.slider(
                            "Current market validation (0=none, 100=strong evidence)",
                            0,
                            100,
                            50,
                            key=f"what_if_baseline_validation_{project_id}",
                        )
                        baseline_competition = st.slider(
                            "Current competition pressure (0=low, 100=high)",
                            0,
                            100,
                            50,
                            key=f"what_if_baseline_competition_{project_id}",
                        )
                    with scenario_col:
                        st.markdown("**What-if assumptions**")
                        scenario_budget = st.number_input(
                            "Scenario budget",
                            min_value=0.0,
                            value=project_budget,
                            step=1000.0,
                            key=f"what_if_scenario_budget_{project_id}",
                        )
                        scenario_experience = st.slider(
                            "Scenario team experience",
                            0,
                            100,
                            50,
                            key=f"what_if_scenario_experience_{project_id}",
                        )
                        scenario_validation = st.slider(
                            "Scenario market validation",
                            0,
                            100,
                            50,
                            key=f"what_if_scenario_validation_{project_id}",
                        )
                        scenario_competition = st.slider(
                            "Scenario competition pressure",
                            0,
                            100,
                            50,
                            key=f"what_if_scenario_competition_{project_id}",
                        )
                    run_what_if = st.form_submit_button(
                        "Compare risk scenario",
                        type="primary",
                    )
                if run_what_if:
                    if not scenario_name.strip():
                        st.warning("Enter a name for this scenario.")
                    else:
                        result = api(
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
                        if result:
                            st.session_state[f"what_if_{project_id}"] = result
                            st.success("What-if scenario calculated and saved.")
                what_if_result = st.session_state.get(f"what_if_{project_id}") or api(
                    "GET",
                    f"/projects/{project_id}/what-if",
                    allow_404=True,
                    show_errors=False,
                )
                if what_if_result:
                    result_cols = st.columns(3)
                    result_cols[0].metric(
                        "Original risk",
                        f"{what_if_result['baseline_overall_risk_score']}/100",
                        what_if_result["baseline_risk_level"],
                    )
                    result_cols[1].metric(
                        "Scenario risk",
                        f"{what_if_result['scenario_overall_risk_score']}/100",
                        what_if_result["scenario_risk_level"],
                    )
                    result_cols[2].metric(
                        "Risk score change",
                        f"{what_if_result['overall_score_change']:+d} points",
                        what_if_result["impact"],
                        delta_color="inverse",
                    )
                    category_frame = pd.DataFrame([
                        {
                            "Category": item["category"],
                            "Original score": item["original_score"],
                            "Scenario score": item["scenario_score"],
                        }
                        for item in what_if_result.get("category_comparison", [])
                    ])
                    if not category_frame.empty:
                        st.dataframe(category_frame, use_container_width=True, hide_index=True)
                    st.caption(what_if_result.get("methodology", ""))
                    st.caption(what_if_result.get("disclaimer", ""))

        st.markdown("---")
        with st.container(border=True):
            st.markdown("### Comprehensive assessment report")
            st.caption(
                "Create a saved report that combines submitted project information and "
                "available saved analyses from Milestones 1-4."
            )
            if st.button(
                "Generate comprehensive report",
                key=f"comprehensive_report_{project_id}",
                use_container_width=True,
            ):
                result = api(
                    "POST",
                    f"/projects/{project_id}/comprehensive-report",
                    timeout=30,
                )
                if result:
                    st.session_state[f"comprehensive_report_{project_id}"] = result
                    st.success("Comprehensive report generated and saved.")
            comprehensive_report = (
                st.session_state.get(f"comprehensive_report_{project_id}")
                or api(
                    "GET",
                    f"/projects/{project_id}/comprehensive-report",
                    allow_404=True,
                    show_errors=False,
                )
            )
            if comprehensive_report:
                for summary_line in comprehensive_report.get("executive_summary", []):
                    st.write(summary_line)
                st.markdown("**Included report sections**")
                availability = comprehensive_report.get("data_availability", {})
                availability_cols = st.columns(4)
                for index, (section, ready) in enumerate(availability.items()):
                    availability_cols[index % len(availability_cols)].markdown(
                        f"{'✅' if ready else '⬜'} {section.replace('_', ' ').title()}"
                    )
                report_json = json.dumps(
                    comprehensive_report,
                    indent=2,
                    ensure_ascii=False,
                    default=str,
                )
                st.download_button(
                    "Download comprehensive report (JSON)",
                    data=report_json,
                    file_name=f"comprehensive_project_report_{project_id}.json",
                    mime="application/json",
                    key=f"comprehensive_report_download_{project_id}",
                )
                st.caption(comprehensive_report.get("disclaimer", ""))
        risk = get_saved_risk(project_id)
        if risk is None:
            st.caption("Generate a risk assessment before feasibility; the backend derives feasibility from its saved risk score.")
        risk = get_saved_risk(project_id)
        feasibility = get_saved_feasibility(project_id)
        report = api("GET", f"/projects/{project_id}/report")
        if report:
            report["agent_analysis"] = (
                st.session_state.get(f"agent_analysis_{project_id}")
                or api("GET", f"/projects/{project_id}/agent-analysis", allow_404=True, show_errors=False)
            )
            saved_recommendations = api("GET", f"/projects/{project_id}/recommendations", allow_404=True)
            report["recommendations"] = report.get("recommendations") or saved_recommendations or []
            report["financial_plan"] = (
                report.get("financial_plan")
                or st.session_state.get(f"financial_plan_{project_id}")
                or api("GET", f"/projects/{project_id}/financial-plan", allow_404=True, show_errors=False)
            )
            report["mitigations"] = api(
                "GET", f"/projects/{project_id}/mitigation", allow_404=True, show_errors=False
            ) or []
            swot = report.get("swot")
            if not swot:
                swot = api("GET", f"/projects/{project_id}/swot", allow_404=True, show_errors=False)
            show_assessment(risk, swot, feasibility, report)
            st.markdown("---")
            st.markdown("### Financial planning")
            plan = report.get("financial_plan") or {}
            financial_summary = dict(plan.get("financial_plan") or {})
            strategy_steps = financial_summary.pop("business_strategy_plan", [])
            st.markdown("#### Business Strategy Plan")
            show_items(strategy_steps, "business strategy steps")
            show_planning_results({key: plan.get(key) for key in [
                "budget_allocation", "cost_reduction_suggestions",
                "funding_suggestions", "revenue_generation_ideas",
            ] if plan.get(key) not in (None, "", [])} | ({"financial_plan": financial_summary} if financial_summary else {}))
            st.markdown("### Project expansion and growth")
            show_planning_results({key: plan.get(key) for key in [
                "project_expansion_opportunities", "growth_recommendations",
            ] if plan.get(key) not in (None, "", [])})
            st.markdown("### Risk mitigation strategies")
            mitigations = report.get("mitigations") or []
            if mitigations:
                for item in mitigations:
                    st.markdown(
                        f"**{item.get('risk_category')} · {item.get('priority_level')} · {item.get('risk_score')}/100**"
                    )
                    st.write(item.get("risk_description"))
                    st.write(item.get("mitigation_strategy"))
                    st.caption(f"Expected impact: {item.get('expected_impact')}")
            else:
                st.info("No risk mitigation strategies have been generated yet.")
            st.markdown("### Project improvement roadmap")
            roadmap = report.get("roadmap")
            if roadmap:
                st.write(roadmap.get("roadmap_summary", ""))
                for phase in roadmap.get("phases", []):
                    st.markdown(
                        f"#### Phase {phase.get('phase_number')}: {phase.get('title', 'Roadmap phase')}"
                    )
                    st.caption(
                        f"Priority: {phase.get('priority', 'Not specified')} · "
                        f"Timeline: {phase.get('timeline', 'Not specified')}"
                    )
                    for label in ("objectives", "actions", "expected_outcomes"):
                        values = phase.get(label) or []
                        if values:
                            st.markdown(f"**{label.replace('_', ' ').title()}**")
                            show_items(values, label)
            else:
                st.info(
                    "No roadmap is available yet. Generate risk, SWOT, feasibility, "
                    "and mitigation results first, then generate the roadmap."
                )


with analysis_pages:
    st.subheader("Saved Analysis Pages")
    st.caption("Choose a page to focus on one part of the selected project's report.")
    choices = {project.get("id"): project for project in rows if project.get("id") is not None}
    if not choices:
        st.info("Submit a project first to view its analysis pages.")
    else:
        project_ids = list(choices)
        default_id = st.session_state.get("selected_project_id")
        default_index = project_ids.index(default_id) if default_id in choices else 0
        project_id = st.selectbox(
            "Choose a project",
            project_ids,
            index=default_index,
            format_func=lambda pid: f"#{pid} · {choices[pid].get('project_name', 'Project')}",
            key="analysis_pages_project_id",
        )
        page_names = [
            "Overview",
            "Market",
            "Risk & feasibility",
            "SWOT",
            "Recommendations",
            "Financial plan",
            "Mitigation",
            "Roadmap",
            "Agents",
            "Compare projects",
        ]
        page_key = f"analysis_page_{project_id}"
        selected_page = st.session_state.get(page_key, "Overview")
        for start in range(0, len(page_names), 5):
            page_row = page_names[start:start + 5]
            nav_cols = st.columns(len(page_row))
            for col, page_name in zip(nav_cols, page_row):
                if col.button(
                    page_name,
                    key=f"analysis_nav_{project_id}_{page_name}",
                    type="primary" if selected_page == page_name else "secondary",
                    use_container_width=True,
                ):
                    st.session_state[page_key] = page_name
                    st.rerun()

        report = api("GET", f"/projects/{project_id}/report", show_errors=False)
        report = report or {}
        selected_page = st.session_state.get(page_key, "Overview")
        if selected_page == "Overview":
            st.markdown(f"### {choices[project_id].get('project_name', 'Project')}")
            risk_data = report.get("risk_assessment") or {}
            summary_cols = st.columns(4)
            summary_cols[0].metric(
                "Risk score",
                f"{risk_data['overall_risk_score']}/100" if risk_data.get("overall_risk_score") is not None else "Not generated",
            )
            summary_cols[1].metric("Market analysis", "Ready" if report.get("market_analysis") else "Not generated")
            summary_cols[2].metric("SWOT analysis", "Ready" if report.get("swot") else "Not generated")
            summary_cols[3].metric("Improvement roadmap", "Ready" if report.get("roadmap") else "Not generated")
            sections = {
                "Market": report.get("market_analysis"),
                "Risk": report.get("risk_assessment"),
                "Feasibility": report.get("feasibility"),
                "SWOT": report.get("swot"),
                "Recommendations": report.get("recommendations"),
                "Financial plan": report.get("financial_plan"),
                "Mitigation": report.get("mitigations"),
                "Roadmap": report.get("roadmap"),
                "Agents": report.get("agent_analysis"),
            }
            completed = sum(bool(value) for value in sections.values())
            st.progress(completed / len(sections), text=f"Analysis completion: {completed} of {len(sections)} sections ready")
            status_cols = st.columns(3)
            for index, (label, value) in enumerate(sections.items()):
                status_cols[index % len(status_cols)].markdown(
                    f"{'✅' if value else '⬜'} {label}"
                )
            st.download_button(
                "Download this project report (JSON)",
                data=json.dumps(report, indent=2, default=str),
                file_name=f"project_{project_id}_report.json",
                mime="application/json",
                key=f"analysis_report_download_{project_id}",
            )
            st.info("Use the buttons on the Risk Assessment page to generate or refresh an analysis.")
        elif selected_page == "Market":
            st.markdown("### Market and competitor analysis")
            show_market_analysis(report.get("market_analysis"))
        elif selected_page == "Risk & feasibility":
            st.markdown("### Risk assessment and feasibility")
            risk_detail = api("GET", f"/projects/{project_id}/risk-assessment", allow_404=True, show_errors=False)
            feasibility = report.get("feasibility") or {}
            risk_cols = st.columns(2)
            risk_cols[0].metric(
                "Overall risk",
                f"{risk_detail.get('overall_risk_score')}/100" if risk_detail else "Not generated",
                risk_detail.get("risk_level") if risk_detail else None,
            )
            risk_cols[1].metric(
                "Feasibility",
                f"{feasibility.get('feasibility_score')}%" if feasibility else "Not generated",
                feasibility.get("feasibility_level") if feasibility else None,
            )
            if risk_detail:
                st.markdown("**Key risk factors**")
                show_items(risk_detail.get("key_risk_factors"), "risk factors")
                with st.expander("All risk categories"):
                    show_items(risk_detail.get("risk_categories"), "risk categories")
                risk_chart_data = [
                    {"Category": item.get("category"), "Score": item.get("score")}
                    for item in risk_detail.get("risk_categories", [])
                    if item.get("category") is not None and item.get("score") is not None
                ]
                if risk_chart_data:
                    st.markdown("**Risk score by category**")
                    st.bar_chart(pd.DataFrame(risk_chart_data).set_index("Category"))
                    st.caption("Scores are heuristic indicators based on the submitted project information.")
            if feasibility:
                st.write(feasibility.get("explanation", ""))
        elif selected_page == "SWOT":
            st.markdown("### SWOT analysis")
            swot = report.get("swot") or {}
            swot_cols = st.columns(2)
            for col, label in zip(swot_cols, ("strengths", "weaknesses")):
                with col:
                    with st.container(border=True):
                        st.markdown(f"#### {label.title()}")
                        show_items(swot.get(label), label)
            swot_cols = st.columns(2)
            for col, label in zip(swot_cols, ("opportunities", "threats")):
                with col:
                    with st.container(border=True):
                        st.markdown(f"#### {label.title()}")
                        show_items(swot.get(label), label)
            if not swot:
                st.info("SWOT has not been generated yet. Generate it on the Risk Assessment page.")
        elif selected_page == "Recommendations":
            st.markdown("### Strategic recommendations")
            show_recommendations(report.get("recommendations"))
        elif selected_page == "Financial plan":
            st.markdown("### Financial plan")
            plan = report.get("financial_plan") or {}
            if plan:
                financial_summary = dict(plan.get("financial_plan") or {})
                strategy_steps = financial_summary.pop("business_strategy_plan", [])
                st.markdown("#### Business strategy plan")
                show_items(strategy_steps, "business strategy steps")
                show_planning_results({key: plan.get(key) for key in [
                    "budget_allocation", "cost_reduction_suggestions",
                    "funding_suggestions", "revenue_generation_ideas",
                ] if plan.get(key) not in (None, "", [])} | ({"financial_plan": financial_summary} if financial_summary else {}))
                st.markdown("#### Expansion and growth")
                show_planning_results({key: plan.get(key) for key in [
                    "project_expansion_opportunities", "growth_recommendations",
                ] if plan.get(key) not in (None, "", [])})
            else:
                st.info("The financial plan has not been generated yet. Generate it on the Risk Assessment page.")
        elif selected_page == "Mitigation":
            st.markdown("### Risk mitigation strategies")
            mitigations = report.get("mitigations") or []
            if mitigations:
                for item in mitigations:
                    st.markdown(
                        f"**{item.get('risk_category')} · {item.get('priority_level')} · {item.get('risk_score')}/100**"
                    )
                    st.write(item.get("risk_description"))
                    st.write(item.get("mitigation_strategy"))
                    st.caption(f"Expected impact: {item.get('expected_impact')}")
            else:
                st.info("Mitigation strategies have not been generated yet. Generate them on the Risk Assessment page.")
        elif selected_page == "Roadmap":
            st.markdown("### Project improvement roadmap")
            roadmap = report.get("roadmap") or {}
            if roadmap:
                st.write(roadmap.get("roadmap_summary", ""))
                for index, phase in enumerate(roadmap.get("phases", [])):
                    with st.expander(
                        f"Phase {phase.get('phase_number')}: {phase.get('title', 'Roadmap phase')} · {phase.get('priority', 'Priority not set')}",
                        expanded=index == 0,
                    ):
                        st.caption(f"Timeline: {phase.get('timeline', 'Not specified')}")
                        for label in ("objectives", "actions", "expected_outcomes"):
                            values = phase.get(label) or []
                            if values:
                                st.markdown(f"**{label.replace('_', ' ').title()}**")
                                show_items(values, label)
            else:
                st.info("The roadmap has not been generated yet. Generate it on the Risk Assessment page.")
        elif selected_page == "Agents":
            st.markdown("### Research, math and code agents")
            agent_result = report.get("agent_analysis") or {}
            if agent_result:
                st.markdown("**Research agent**")
                st.write(agent_result.get("research", "No research returned."))
                math_result = agent_result.get("math") or {}
                st.markdown("**Math agent**")
                for item in math_result.get("calculations", []):
                    st.markdown(f"- `{item.get('expression')}` = **{item.get('result')}**")
                st.write(math_result.get("analysis", "No math analysis returned."))
                st.markdown("**Code review agent**")
                st.write(agent_result.get("code_analysis", "No code review returned."))
            else:
                st.info("Agent results have not been generated yet. Use the agent form on the Risk Assessment page.")
        elif selected_page == "Compare projects":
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
                with st.spinner("Loading saved project assessments..."):
                    for compare_id in selected_ids:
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
                comparison_frame = pd.DataFrame(comparison)
                st.dataframe(comparison_frame, use_container_width=True, hide_index=True)
                score_columns = comparison_frame.set_index("Project")[["Risk score", "Feasibility score"]]
                if score_columns.notna().any().any():
                    st.markdown("**Risk and feasibility scores**")
                    st.bar_chart(score_columns)
