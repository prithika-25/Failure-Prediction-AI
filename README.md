<<<<<<< HEAD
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

Market analysis and SWOT require `GEMINI_API_KEY`. Risk scoring requires `OPENROUTER_API_KEY` and optionally `OPENROUTER_MODEL`. Missing keys are shown as API errors; the frontend does not substitute mock results.

The risk service calculates success probability as 100 minus the overall risk score. This is a demo estimate, not a calibrated forecast or trained prediction model. Feasibility is a rule-based screening indicator, not a complete feasibility study.

## API routes used by the frontend

- `POST /projects` and `GET /projects`
- `POST /projects/{project_id}/market-analysis`
- `GET /projects/{project_id}/report`
- `POST` and `GET /projects/{project_id}/swot`
- `POST` and `GET /projects/{project_id}/risk-assessment`
- `POST` and `GET /projects/{project_id}/feasibility`
=======
# Machine-Learning-System
Failure Prediction AI - Startup & Project Risk Analyzer

## Market and competitor analysis

The backend generates market intelligence for an existing project with:

```text
POST /projects/{project_id}/market-analysis
GET  /projects/{project_id}/market-analysis
```

Each generated analysis stores:

- market overview and target customers;
- opportunities, challenges, and industry trends as structured items;
- competitor profiles with product, website, target segments, pricing, strengths,
  weaknesses, and differentiators;
- evidence labels (`verified`, `estimate`, or `assumption`) and traceable source
  names and URLs.

The endpoint rejects invalid or incomplete model output before it is persisted.
The `DATABASE_URL` configuration must point to a PostgreSQL database before
starting the FastAPI application.
>>>>>>> origin/feature/market-competitor-analysis
