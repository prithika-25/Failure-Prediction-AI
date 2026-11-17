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
