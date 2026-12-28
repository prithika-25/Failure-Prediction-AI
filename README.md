# Failure Prediction AI: Startup & Project Risk Analyzer

Failure Prediction AI is a decision-support platform for startups, student projects and hackathon ideas. A user submits an idea, and the system analyses the market, scores the risks, builds a SWOT and feasibility view, suggests how to reduce the risks, and gives an early warning when the project is likely to fail.

It was built as a four-member team project, delivered in four milestones.


| Milestone | What it delivers |
|---|---|
| 1. Project and market | Project submission, market and competitor analysis, storage in PostgreSQL |
| 2. What could go wrong | Risk scoring (five categories), success probability, SWOT analysis, feasibility assessment |
| 3. Prevent or reduce | Recommendations, mitigation strategies, improvement roadmap, financial planning, LangGraph research, math and code-review agents |
| 4. Early warning | Machine learning failure-risk prediction with an explanation of the main drivers, results dashboard |

## Tech stack

- **Backend:** Python, FastAPI, Uvicorn, Pydantic
- **Database:** PostgreSQL with SQLAlchemy
- **AI:** Google Gemini API (`gemini-3.5-flash-lite`), LangGraph agents
- **Machine learning:** scikit-learn, pandas, NumPy, joblib
- **Frontend:** Streamlit
- **Workflow:** Git and GitHub, with one branch per member and pull-request reviews

## How it works

```
Streamlit frontend  ->  FastAPI backend  ->  Gemini API / ML model
                              |
                         PostgreSQL (every table links to projects by project_id)
```

1. A project is submitted and saved.
2. The market analysis, risk assessment, SWOT and feasibility are generated and saved against the project.
3. Mitigation strategies (for high-priority risks), the improvement roadmap and the other Milestone 3 outputs are built on top of those results.
4. The early warning model predicts a risk score and level (Low, Moderate, High or Critical) and explains the top drivers.

## Getting started

**Requirements:** Python 3.11, PostgreSQL, a Gemini API key.

1. Clone the repository and open the folder that contains `main.py`.
2. Create and activate a virtual environment:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
3. Install the dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
4. Create a PostgreSQL database, then copy `.env.example` to `.env` and fill it in:
   ```
   DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/failure_prediction
   GEMINI_API_KEY=your_gemini_api_key
   GEMINI_MODEL=gemini-3.5-flash-lite
   ```
   If your password contains special characters, URL-encode them (for example `@` becomes `%40`).
5. Create the dataset and train the early warning model:
   ```powershell
   python ml/generate_dataset.py
   python ml/train_model.py
   ```
6. Start the backend (tables are created on startup):
   ```powershell
   python -m uvicorn main:app --reload
   ```
   Interactive API docs: http://127.0.0.1:8000/docs
7. In a second terminal, start the frontend:
   ```powershell
   streamlit run app.py
   ```

## Main API endpoints

The full, current list is in the Swagger docs at `/docs`.

| Method | Endpoint | Purpose |
|---|---|---|
| POST, GET | `/projects` | Submit and list projects |
| POST, GET | `/projects/{id}/market-analysis` | Market and competitor analysis |
| POST, GET | `/projects/{id}/risk-assessment` | Risk scores and success probability |
| POST, GET | `/projects/{id}/swot` | SWOT analysis |
| POST, GET | `/projects/{id}/feasibility` | Feasibility score and level |
| POST, GET | `/projects/{id}/mitigation` | Mitigation strategies for high-priority risks |
| GET | `/projects/{id}/roadmap` | Improvement roadmap |
| POST, GET | `/projects/{id}/early-warning` | ML risk level with explanation |

## Testing

```powershell
python -m unittest tests.test_risk_service -v
```


### My contribution 

- **SWOT analysis:** Gemini-generated strengths, weaknesses, opportunities and threats, grounded in the project and market data and validated before saving.
- **Feasibility assessment:** a rule-based score (100 minus the overall risk score) with a level and an explanation.
- **Mitigation strategies:** selects the high-priority risks, asks Gemini for a strategy, action steps and expected outcome for each, and stores them in the database.
- **Improvement roadmap:** a phased plan built from the risk, SWOT, feasibility and mitigation results.
- **Early warning system:** a machine learning model trained on a generated dataset of 5,000 projects. It predicts a 0 to 100 risk score from seven factors, classifies it into a level, and explains the top drivers.

## Notes

- The early warning model is trained on generated data, so its accuracy shows how well it reproduces the scoring rules, not how well it predicts real project outcomes. Retraining on real outcomes is the way to improve it.
- Never commit `.env` or any API key.
- Tables are created only when they don't exist. If you pull an update and see a "column does not exist" error, drop the affected table (or use a fresh database) and restart the app.

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
