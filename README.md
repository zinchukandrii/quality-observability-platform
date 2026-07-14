# Data Validation & Quality Observability Platform

A public engineering-data demonstrator built **only with synthetic data**. It models production runs, batches, inspection events and defects, then validates data quality and exposes explainable analytics.

> **Synthetic data — demonstrator only.** No employer, customer or production data is included.

## Goal

Show reproducible Python engineering: deterministic data generation, validation rules, tests, API/metrics and a dashboard. The project does not claim real business impact.

## Local run

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest
python -m uvicorn quality_observability.api:app --host 127.0.0.1 --port 8000
```

Then open the local OpenAPI UI at `http://127.0.0.1:8000/docs`.

## API surface

| Endpoint | Purpose |
|---|---|
| `POST /datasets/validate` | Validate a synthetic dataset and store a JSON report |
| `GET /reports/{report_id}` | Read a stored validation report |
| `GET /analytics/overview` | Return non-decorative KPI computed from the last submitted dataset |
| `GET /analytics/pareto` | Return defect Pareto values from the last submitted dataset |
| `GET /analytics/trends` | Return daily run/units trend values from the last submitted dataset |
| `GET /metrics` | Return simple Prometheus-style quality and runtime metrics |

The initial API keeps reports in memory. Persistent storage, Docker, CI and the dashboard are separate milestones.

## Data model

See [`docs/data-contract.md`](docs/data-contract.md).

Privacy and release policy: [`docs/privacy.md`](docs/privacy.md).
