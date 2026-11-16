"""Failure Prediction AI - Streamlit UI (Milestone 1). Talks to the FastAPI backend."""
import math
import json
import os
import pandas as pd
import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")
st.set_page_config(page_title="Failure Prediction AI", page_icon="📡", layout="wide")
st.markdown("""
<style>
  .stApp { background: #f5f7fb; }
  [data-testid="stHeader"] { background: rgba(245,247,251,.92); }
  .block-container { max-width: 1440px; padding-top: 1.6rem; padding-bottom: 3rem; }
  h1, h2, h3 { color: #14213d; letter-spacing: -.025em; }
  [data-testid="stMetric"] { background: #fff; border: 1px solid #e7ebf3; padding: 18px 20px; border-radius: 16px; box-shadow: 0 4px 16px rgba(28,44,78,.045); }
  [data-testid="stMetricLabel"] p { color: #69758a; font-weight: 600; }
  [data-testid="stMetricValue"] { color: #18294b; }
  div.stButton > button, div.stDownloadButton > button { border-radius: 10px; font-weight: 600; }
  div.stButton > button[kind="primary"], button[kind="primaryFormSubmit"] { background: #315efb; border-color: #315efb; }
  [data-testid="stTabs"] button[role="tab"] { font-weight: 600; }
  [data-testid="stDataFrame"] { border: 1px solid #e7ebf3; border-radius: 12px; overflow: hidden; }
  [data-testid="stForm"] { background: white; border: 1px solid #e7ebf3; border-radius: 16px; padding: 22px; }
</style>
""", unsafe_allow_html=True)


def api(method, path, **kw):
    try:
        timeout = kw.pop("timeout", 15)
        r = requests.request(method, f"{API_URL}{path}", timeout=timeout, **kw)
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except ValueError:
                detail = r.text
            st.error(f"API error {r.status_code}: {detail}")
            return None
        return True if r.status_code == 204 else r.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Cannot reach backend at {API_URL}. Is it running? ({e})")
        return None


def money(v):
    v = float(v)
    for u, d in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if abs(v) >= d:
            return f"${v / d:,.1f}{u}"
    return f"${v:,.0f}"


def radar_svg(data: dict) -> str:
    """Hand-drawn SVG radar chart (no chart library needed)."""
    keys, n, R, C = list(data), len(data), 95, 130
    pt = lambda i, r: (C + r * math.sin(2 * math.pi * i / n), C - r * math.cos(2 * math.pi * i / n))
    g = ""
    for f in (.25, .5, .75, 1):
        g += f'<polygon points="{" ".join("%.1f,%.1f" % pt(i, R * f) for i in range(n))}" fill="none" stroke="#8884"/>'
    for i, k in enumerate(keys):
        x, y = pt(i, R); tx, ty = pt(i, R + 16)
        g += f'<line x1="{C}" y1="{C}" x2="{x:.1f}" y2="{y:.1f}" stroke="#8884"/>'
        g += f'<text x="{tx:.1f}" y="{ty:.1f}" text-anchor="middle" font-size="11" fill="gray">{k}</text>'
    g += f'<polygon points="{" ".join("%.1f,%.1f" % pt(i, R * data[k] / 100) for i, k in enumerate(keys))}" fill="#2de2a640" stroke="#12b886" stroke-width="2"/>'
    return f'<svg viewBox="0 0 260 260" width="100%" style="max-height:300px">{g}</svg>'


def show(res: dict):
    p, m, comps = res["project"], res["market"], res["competitors"]
    ins = api("GET", f"/projects/{p['project_id']}/insights")
    st.subheader(f"📡 {p['project_name']} · {p['industry']}")
    a, b, c, d = st.columns(4)
    a.metric("TAM (total market)", money(m["tam_usd"]), f"+{m['growth_rate']}% / yr")
    b.metric("SAM (serviceable)", money(m["sam_usd"]))
    c.metric("SOM (obtainable)", money(m["som_usd"]))
    d.metric("Opportunity score", f"{m['opportunity_score']}/100", f"{m['competition_level']} competition", delta_color="off")

    l, r = st.columns(2)
    if ins:
        l.markdown("**Readiness radar**")
        l.markdown(radar_svg(ins["radar"]), unsafe_allow_html=True)
    r.markdown("**Market size projection ($B)**")
    r.line_chart(pd.DataFrame(m["projection"]).set_index("year"))
    r.caption(f"Saturation: {m['saturation']}%")

    st.markdown("### 🏁 Competitor landscape")
    cdf = pd.DataFrame(comps)
    cdf["revenue_usd"] = cdf["revenue_usd"].apply(money)
    st.dataframe(cdf.rename(columns={"competitor_name": "Competitor", "competitor_type": "Type", "market_position": "Share %",
                                     "revenue_usd": "Revenue", "growth_rate": "Growth %", "competitive_risk": "Threat"}),
                 use_container_width=True, hide_index=True)

    t, ch = st.columns(2)

    def render_list(value):
        """Normalize JSON values from PostgreSQL before passing them to Streamlit."""
        if value is None:
            return "- No data available."
        if isinstance(value, str):
            try:
                decoded = json.loads(value)
                if isinstance(decoded, list):
                    value = decoded
            except json.JSONDecodeError:
                value = [value]
        if not isinstance(value, (list, tuple)):
            value = [value]
        lines = []
        for item in value:
            if isinstance(item, (dict, list, tuple)):
                item = json.dumps(item, ensure_ascii=False)
            lines.append(f"- {str(item)}")
        return "\n".join(lines) or "- No data available."

    t.markdown("**Trends**\n\n" + render_list(m.get("trends")))
    ch.markdown("**Challenges**\n\n" + render_list(m.get("challenges")))

    if ins:
        st.markdown(f"### ✅ Submission completeness: {ins['completeness']['score']}%")
        st.progress(ins["completeness"]["score"] / 100)
        st.markdown("  \n".join(("✔ " if x["ok"] else "✘ ") + x["item"] for x in ins["completeness"]["checks"]))
        st.markdown("### 🔍 Similar earlier ideas")
        if ins["similar"]:
            for s in ins["similar"]:
                st.markdown(f"- {s['project_name']} - {s['similarity']}% similar")
        else:
            st.caption("No similar ideas stored yet - yours looks unique.")
    st.download_button("⬇ Download JSON", pd.Series(res).to_json(indent=2), f"failure_prediction_ai_{p['project_id']}.json")
    st.caption("Market data is illustrative benchmark data (see industry_data.json).")
    if st.button("✨ Generate Gemini market review", key=f"gemini-{p['project_id']}"):
        with st.spinner("Asking Gemini to review this project…"):
            review = api("POST", f"/projects/{p['project_id']}/gemini-review", timeout=120)
        if review:
            if review.get("available"):
                st.markdown("### Gemini market review")
                st.markdown(review["review"])
                st.caption(f"Generated with {review['model']}. AI output may be inaccurate; verify assumptions.")
            else:
                st.info(review["message"])


st.markdown("# 📡 Failure Prediction AI")
st.markdown("### Startup & Project Risk Analyzer")
st.caption("MILESTONE 1  /  DATA COLLECTION & MARKET INTELLIGENCE")
meta = api("GET", "/meta") or {"industries": [], "project_types": []}
rows = api("GET", "/projects") or []
tab_dashboard, tab_input, tab_history = st.tabs(["📊 Dashboard", "📝 New submission", "🗂️ Project history"])

with tab_dashboard:
    st.subheader("Workspace overview")
    st.caption("A live snapshot of submissions stored in your PostgreSQL database.")
    total_budget = sum(float(x.get("budget") or 0) for x in rows)
    industry_count = len({x.get("industry") for x in rows if x.get("industry")})
    startup_count = sum(1 for x in rows if x.get("project_type") == "Startup")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Projects submitted", len(rows))
    k2.metric("Startup ideas", startup_count)
    k3.metric("Industries explored", industry_count)
    k4.metric("Combined project budgets", money(total_budget))

    left, right = st.columns([1, 1.5], gap="large")
    with left:
        st.markdown("#### Submissions by industry")
        if rows:
            industry_summary = pd.DataFrame(rows)["industry"].value_counts().rename_axis("Industry").to_frame("Projects")
            st.bar_chart(industry_summary, color="#315efb", height=280)
        else:
            st.info("Your industry breakdown will appear here after the first submission.")
    with right:
        st.markdown("#### Recent projects")
        if rows:
            recent = pd.DataFrame(rows).head(6)
            recent = recent.rename(columns={"project_name": "Project", "project_type": "Type", "industry": "Industry", "target_market": "Target market"})
            st.dataframe(recent[["Project", "Type", "Industry", "Target market"]], use_container_width=True, hide_index=True)
        else:
            st.info("No submissions yet. Open **New submission** to analyze your first idea.")
    st.caption("Market benchmarks are illustrative estimates. Review the analysis assumptions before relying on them.")

with tab_input:
    with st.form("form"):
        a, b, c = st.columns(3)
        name = a.text_input("Your name *"); email = b.text_input("Email *")
        role = c.selectbox("Role", ["Entrepreneur", "Startup Founder", "Student", "Hackathon Team", "Business Analyst"])
        d, e = st.columns(2)
        pname = d.text_input("Startup / Project name *"); ptype = e.selectbox("Project type *", meta["project_types"])
        f, g, h = st.columns(3)
        industry = f.selectbox("Industry / Sector *", meta["industries"])
        model = g.selectbox("Business model", ["SaaS", "Marketplace", "Freemium", "Subscription", "Service", "Hardware", "Advertising"])
        budget = h.number_input("Budget (USD) *", min_value=0.0, value=50000.0, step=5000.0)
        i, j = st.columns(2)
        target = i.text_input("Target market * (e.g. SMBs in India)"); team = j.number_input("Team size", min_value=1, value=3)
        obj = st.text_area("Objectives"); desc = st.text_area("Project description * (min 20 characters)")
        go = st.form_submit_button("Scan idea 📡", type="primary")
    if go:
        need = [k for k, v in {"name": name, "email": email, "project name": pname, "target market": target, "description": desc}.items() if not v.strip()]
        if need:
            st.warning("Please fill: " + ", ".join(need))
        else:
            res = api("POST", "/projects", json=dict(
                submitter_name=name, submitter_email=email, submitter_role=role, project_name=pname, project_type=ptype,
                industry=industry, business_model=model, budget=budget, target_market=target, team_size=int(team),
                objectives=obj or None, description=desc))
            if res:
                st.success("✅ Saved to PostgreSQL and analysis generated.")
                st.session_state["latest"] = res
    if "latest" in st.session_state:
        show(st.session_state["latest"])

with tab_history:
    if not rows:
        st.info("Nothing scanned yet.")
    else:
        st.dataframe(pd.DataFrame(rows)[["project_id", "project_name", "project_type", "industry", "budget", "target_market", "created_at"]],
                     use_container_width=True, hide_index=True)
        pid = st.selectbox("Open a project", [x["project_id"] for x in rows],
                           format_func=lambda i: next(f"#{x['project_id']} - {x['project_name']}" for x in rows if x["project_id"] == i))
        c1, c2 = st.columns(2)
        if c1.button("View analysis"):
            st.session_state["view"] = api("GET", f"/projects/{pid}")
        if c2.button("🗑️ Delete"):
            if api("DELETE", f"/projects/{pid}"):
                st.session_state.pop("view", None); st.rerun()
        if st.session_state.get("view"):
            show(st.session_state["view"])
