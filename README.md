# Machine-Learning-System
Failure Prediction AI – Startup &amp; Project Risk Analyzer

## Run locally (Windows)

The backend uses SQLite by default, so a PostgreSQL server is not required for
local development.

```powershell
cd Fast-api
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn main:app --reload
```

Open `http://127.0.0.1:8000/docs` to explore the API. The SQLite database is
created automatically as `Fast-api/risk_engine.db`. Each developer has their
own local database; use a shared PostgreSQL database for shared team data.

Market analysis and live risk scoring require their respective API keys in
`Fast-api/.env`; the server itself can start without them.

## Risk assessment provider

The risk assessment endpoint uses OpenRouter. Set `OPENROUTER_API_KEY` and
`OPENROUTER_MODEL` in `Fast-api/.env` (for example, `openai/gpt-4o-mini`) to
enable live risk scoring. Keep the key private and do not commit `.env`.
Risk scoring sends project and latest market-analysis details to the configured
OpenRouter model. Without a key, risk scoring is unavailable; local unit tests
use mocked responses and do not make network requests.
