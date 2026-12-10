# Failure Prediction AI - Startup and Project Risk Analyzer

This repository contains the Streamlit frontend and FastAPI backend. The backend stores project data in SQLite by default for local development, and also supports PostgreSQL via `DATABASE_URL`.

## Run locally on Windows

From the repository root, create an environment and install backend plus frontend dependencies:

```powershell
py -m venv .venv
./.venv/Scripts/Activate.ps1
python -m pip install -r requirements.txt
Copy-Item Fast-api/.env.example Fast-api/.env
```

Configure environment variables in `Fast-api/.env` (keep this file private and do not commit it):

- `DATABASE_URL`: SQLite URL for local development (`sqlite:///./risk_engine.db`) or a PostgreSQL connection URL before starting the FastAPI application in production.
- `GEMINI_API_KEY`: Required for market analysis, SWOT, strategic recommendations, risk mitigation, improvement roadmap, and Gemini-based risk scoring / financial planning / agent execution.
- `GEMINI_MODEL`: Optional Gemini model override (defaults to `gemini-3.5-flash-lite` with fallback support in `gemini_service.py`).
- `OPENROUTER_API_KEY`: Optional OpenRouter key; when configured, risk scoring, financial planning, and LangChain agents can use OpenRouter.
- `OPENROUTER_MODEL`: Optional OpenRouter model override (defaults to `openai/gpt-4o-mini`).

Note: The Milestone 4 Early Warning ML module (`Fast-api/early_warning_service.py`) loads `Fast-api/ml/failure_model.pkl` using `joblib`, `pandas`, and `scikit-learn`. Ensure those packages are installed when running Early Warning predictions.

In Terminal 1, start the backend:

```powershell
./.venv/Scripts/Activate.ps1
cd Fast-api
python -m uvicorn main:app --reload
```

In Terminal 2, from the repository root, start the frontend:

```powershell
./.venv/Scripts/Activate.ps1
streamlit run app.py
```

Open the Streamlit URL shown in the terminal, usually `http://localhost:8501`. The frontend uses `http://localhost:8000` for the API by default. Set `API_URL` if the backend runs elsewhere. FastAPI interactive docs are at `http://localhost:8000/docs`.

## Project workflow

1. Submit a startup or project from **New submission** (`POST /projects` or `POST /startups`).
2. In **Risk Assessment**, select the project and generate market and competitor analysis, five-category risk assessment, and SWOT.
3. Generate feasibility after risk assessment has been saved. The feasibility endpoint derives its score from that risk assessment.
4. Generate strategic recommendations after SWOT, then generate a financial plan with an ordered business strategy, budget allocation, cost reduction, funding, revenue, expansion, and growth suggestions.
5. Use **Research, math and code agents** to research the project, evaluate supplied calculations, and statically review a code sample. Their latest result is saved with the project and appears again after refresh.
6. Generate risk mitigation after risk scoring. The endpoint selects high-priority risks, asks Gemini for mitigation strategies, and stores the strategies for the project.
7. Generate the improvement roadmap after risk assessment, SWOT, feasibility, and mitigation are available. The roadmap is saved with the project and shown in the project report.
8. Run **Early Warning** (`POST /projects/{project_id}/early-warning`) after risk assessment to compute an ML-based failure risk score, risk level (`Low`, `Moderate`, `High`, `Critical`), derived feature ratings, top risk drivers, and an explanation.
9. Use **What-if analysis** (`POST /projects/{project_id}/what-if`) to compare the saved risk assessment against alternative budget, team-experience, market-validation, and competition assumptions.
10. Generate a **Comprehensive Report** (`POST /projects/{project_id}/comprehensive-report`) to save a snapshot of available Milestone 1–4 outputs (downloadable as JSON).

Market analysis, SWOT, strategic recommendations, risk mitigation, and improvement roadmap use `GEMINI_API_KEY`. Risk scoring uses Gemini by default and switches to OpenRouter when `OPENROUTER_API_KEY` is configured. Financial planning and the LangChain agents also support either provider; agents prefer OpenRouter when configured and otherwise use Gemini through its OpenAI-compatible endpoint. The research, math, and code agents are sequenced with LangGraph. Missing keys are reported by the API; the frontend does not substitute mock results.

The risk service calculates success probability as 100 minus the overall risk score. This is a demo estimate, not a calibrated forecast or trained prediction model. Feasibility is a rule-based screening indicator, not a complete feasibility study.

## Market and competitor analysis

The backend generates structured market intelligence for an existing project with:

```text
POST /projects/{project_id}/market-analysis
GET  /projects/{project_id}/market-analysis
```

Each generated analysis stores:

- market overview and target customers;
- opportunities, challenges, and industry trends as structured items;
- competitor profiles with product, website, target segments, pricing, strengths, weaknesses, and differentiators;
- evidence labels (`verified`, `estimate`, or `assumption`) and traceable source names and URLs.

The endpoint rejects invalid or incomplete model output before it is persisted.

## Milestone 4 features

### Early Warning System (Member 2)

```text
POST /projects/{project_id}/early-warning
GET  /projects/{project_id}/early-warning
```

Requires a saved risk assessment. Maps the five saved risk categories into seven model features (`budget_adequacy`, `market_validation`, `technical_readiness`, `team_experience`, `resource_availability`, `competition_intensity`, and `regulatory_complexity`), predicts a 0–100 risk score using the trained model at `Fast-api/ml/failure_model.pkl`, classifies the risk level (`Low`, `Moderate`, `High`, `Critical`), identifies the top three risk-reducing factors, and stores the explanation in `early_warning_assessments`.

### What-if Analysis and Comprehensive Reports (Member 3)

```text
POST /projects/{project_id}/what-if
GET  /projects/{project_id}/what-if
POST /projects/{project_id}/comprehensive-report
GET  /projects/{project_id}/comprehensive-report
```

What-if analysis requires a saved five-category risk assessment. It applies documented, bounded heuristic adjustments to the saved Financial, Market, Operational, and Execution category scores; Technical risk remains unchanged. It is a deterministic scenario comparison, not a new AI prediction. The comprehensive report assembles saved module results across Milestones 1–4 without calling an AI provider and reports unavailable sections explicitly.

## API endpoints

- `GET /` — Health check
- `POST /projects` and `GET /projects` — Create and list projects
- `GET /projects/{project_id}` — Get project details
- `POST /startups` and `GET /startups` — Create and list startups
- `POST` and `GET /projects/{project_id}/market-analysis` — Market and competitor analysis
- `POST` and `GET /projects/{project_id}/swot` — SWOT analysis
- `POST` and `GET /projects/{project_id}/risk-assessment` — Five-category risk assessment and scoring
- `POST` and `GET /projects/{project_id}/feasibility` — Feasibility assessment
- `POST` and `GET /projects/{project_id}/recommendations` — Strategic recommendations
- `POST` and `GET /projects/{project_id}/financial-plan` — Financial planning and growth recommendations
- `POST` and `GET /projects/{project_id}/agent-analysis` — LangGraph research, math, and code agents
- `POST` and `GET /projects/{project_id}/mitigation` — Risk mitigation strategies
- `POST` and `GET /projects/{project_id}/roadmap` — Project improvement roadmap
- `POST` and `GET /projects/{project_id}/early-warning` — ML-based early warning assessment
- `POST` and `GET /projects/{project_id}/what-if` — Deterministic What-if scenario analysis
- `GET /projects/{project_id}/report` — Aggregated project report
- `POST` and `GET /projects/{project_id}/comprehensive-report` — Saved Milestone 1–4 comprehensive report snapshot
