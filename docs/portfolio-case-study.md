# Case study — Data Validation & Quality Observability Platform

## Problem

Industrial quality and process data becomes unreliable when a dashboard hides missing fields, invalid values, broken references or unexpected shifts in process signals. This project demonstrates a transparent validation-and-observability flow without using any employer, customer or real production data.

## What I built

```text
Deterministic synthetic records
→ fail-closed Python validation
→ JSON quality report
→ FastAPI analytics + metrics
→ responsive dashboard
→ Docker + local CI-equivalent gates
```

The dataset contains synthetic `production_runs`, `batches`, `quality_events`, `defects` and `aoi_signals`. Trace IDs connect batch/event/signal records; defect quantities power Pareto; AOI-like scores and out-of-range flags provide explainable anomaly indicators. None represents an existing plant, product or client.

## Engineering decisions

| Decision | Why it matters |
|---|---|
| Deterministic seed-based generator | Test fixtures and dashboard demos are reproducible. |
| Separate structural errors from drift warnings | A process shift is observable without being misclassified as a malformed payload. |
| Fail-closed validation | Invalid schema, ranges, foreign keys and event semantics produce explicit errors. |
| API-derived dashboard | KPI, Pareto and trend values are fetched from the backend instead of hard-coded markup. |
| In-memory reports | Keeps the public demonstrator small and makes the persistence boundary explicit. |
| Docker healthcheck + CI smoke | A clone can be tested as an executable product, not only as Python files. |

## Verified evidence

Run locally:

```bash
uv pip install --python .venv/bin/python -e '.[dev]'
.venv/bin/python -m ruff check .
.venv/bin/python -m coverage run -m pytest
.venv/bin/python -m coverage report --fail-under=85
docker compose up --build
```

The dashboard is served at `http://127.0.0.1:8012/` by default. Its synthetic provenance label is visible in the UI and `/health` reports the `synthetic-only` data classification.

## Scope boundaries

This project demonstrates Python, validation design, API design, testing, containerisation and data-product presentation. It does **not** claim:

- production deployment or real manufacturing impact;
- access to employer data or customer systems;
- real-time integrations, authentication or persistent storage;
- ML anomaly detection beyond explainable temperature-mean and failure-rate drift signals.

## Next extension

A production-oriented sequel could add a durable report store, authenticated ingestion, provenance versioning, alert routing and statistical/process-control methods — all requiring new evidence and tests before being claimed.
