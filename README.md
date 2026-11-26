# Machine-Learning-System
Failure Prediction AI – Startup &amp; Project Risk Analyzer

## Risk assessment provider

The risk assessment endpoint uses OpenRouter. Set `OPENROUTER_API_KEY` and
`OPENROUTER_MODEL` in `Fast-api/.env` (for example, `openai/gpt-4o-mini`) to
enable live risk scoring. Keep the key private and do not commit `.env`.
Risk scoring sends project and latest market-analysis details to the configured
OpenRouter model. Without a key, risk scoring is unavailable; local unit tests
use mocked responses and do not make network requests.
