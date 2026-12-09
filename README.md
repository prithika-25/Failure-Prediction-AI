# Failure Prediction AI - Startup and Project Risk Analyzer

This repository contains the Streamlit frontend and FastAPI backend. The backend stores project data in SQLite by default for local development.

## Run locally on Windows

From the repository root, create an environment and install backend plus frontend dependencies:

```powershell
py -m venv .venv
./.venv/Scripts/Activate.ps1
python -m pip install -r requirements.txt
Copy-Item Fast-api/.env.example Fast-api/.env
```

Add your Gemini and OpenRouter API keys to `Fast-api/.env`. Keep that file private and do not commit it.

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

Open the Streamlit URL shown in the terminal, usually `http://localhost:8501`. The frontend uses `http://localhost:8000` for the API by default. Set `API_URL` if the backend runs elsewhere. FastAPI docs are at `http://localhost:8000/docs`.

## Project workflow

1. Submit a startup or project from **New submission**.
2. In **Risk Assessment**, select the project and generate market analysis, risk assessment, and SWOT.
3. Generate feasibility after risk assessment has been saved. The feasibility endpoint derives its score from that risk assessment.
4. Generate strategic recommendations after SWOT, then generate a financial plan with an ordered business strategy, budget, funding, revenue, expansion, and growth suggestions.
5. Use **Research, math and code agents** to research the project, evaluate supplied calculations, and statically review a code sample. Their latest result is saved with the project and appears again after refresh.
6. Generate risk mitigation after risk scoring. The endpoint selects high-priority risks, asks Gemini for mitigation strategies, and stores the strategies for the project.
7. Generate the improvement roadmap after risk assessment, SWOT, feasibility, and mitigation are available. The roadmap is saved with the project and shown in the project report.
8. Use **What-if analysis** to compare the saved risk assessment with alternative budget, team-experience, market-validation, and competition assumptions. Generate a comprehensive report to save a snapshot of available Milestone 1-4 outputs.

Market analysis, SWOT, strategic recommendations, and risk mitigation use `GEMINI_API_KEY`. Risk scoring uses Gemini by default and switches to OpenRouter when `OPENROUTER_API_KEY` is configured. Financial planning and the LangChain agents also support either provider; agents prefer OpenRouter when configured and otherwise use Gemini through its OpenAI-compatible endpoint. The research, math, and code agents are sequenced with LangGraph. Missing keys are reported by the API; the frontend does not substitute mock results.

The risk service calculates success probability as 100 minus the overall risk score. This is a demo estimate, not a calibrated forecast or trained prediction model. Feasibility is a rule-based screening indicator, not a complete feasibility study.

## API routes used by the frontend

- `POST /projects` and `GET /projects`
- `POST /projects/{project_id}/market-analysis`
- `GET /projects/{project_id}/report`
- `POST` and `GET /projects/{project_id}/swot`
- `POST` and `GET /projects/{project_id}/risk-assessment`
- `POST` and `GET /projects/{project_id}/feasibility`
- `POST` and `GET /projects/{project_id}/recommendations`
- `POST` and `GET /projects/{project_id}/financial-plan`
- `POST /projects/{project_id}/agent-analysis`
- `GET /projects/{project_id}/agent-analysis`
- `POST` and `GET /projects/{project_id}/mitigation`
- `POST` and `GET /projects/{project_id}/roadmap`
- `POST` and `GET /projects/{project_id}/what-if`
- `POST` and `GET /projects/{project_id}/comprehensive-report`

What-if analysis requires a saved five-category risk assessment. It applies documented,
bounded heuristic adjustments to the saved Financial, Market, Operational, and
Execution category scores; Technical risk remains unchanged. It is a scenario
comparison, not a new AI prediction. The comprehensive report assembles saved
module results without calling an AI provider and reports unavailable sections
explicitly. Early-warning model outputs are not yet available in this integrated
backend.
