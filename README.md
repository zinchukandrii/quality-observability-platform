# Data Validation & Quality Observability Platform

A public engineering-data demonstrator built **only with deterministic synthetic data**. It models production runs, batches, traceable inspection events, defects and AOI-like signals; validates quality; emits JSON reports; and visualises API-derived metrics in a local dashboard.

> **Synthetic data — demonstrator only.** No employer, customer, product, line, or real production parameter is included or inferred.

## What it demonstrates

- Deterministic synthetic-data generation with cross-table references.
- Fail-closed schema, range, cross-reference, traceability and event-semantics validation.
- Temperature-mean and failure-rate drift warnings that remain distinct from structural errors.
- FastAPI validation, report, analytics, dashboard and Prometheus-style metric surfaces.
- A local DuckDB analytical warehouse with staged source tables, dimensions, facts, a run-quality mart and executed integrity checks.
- A responsive web dashboard whose values are fetched from the API — no hard-coded KPI values.
- Automated tests, coverage gate, container healthcheck and CI workflow.

## Architecture

```mermaid
flowchart LR
    A[Deterministic synthetic generator] --> B[Validation core]
    B --> C[JSON validation report]
    B --> D[FastAPI]
    D --> E[Analytics endpoints]
    D --> F[Prometheus-style metrics]
    E --> G[Responsive dashboard]
    C --> G
```

## Run locally

Requires Python 3.11+ and [`uv`](https://docs.astral.sh/uv/).

```bash
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -e '.[dev]'
.venv/bin/python -m pytest
.venv/bin/python -m uvicorn quality_observability.api:app --host 127.0.0.1 --port 8000
```

Open:

- Dashboard: <http://127.0.0.1:8000/>
- OpenAPI: <http://127.0.0.1:8000/docs>
- Health: <http://127.0.0.1:8000/health>

The default application instance contains a deterministic synthetic demo dataset for the dashboard. `create_app()` starts isolated test instances without preloaded data.

## One-command Docker demo

```bash
docker compose up --build
```

Then open <http://127.0.0.1:8012/>. The host port is configurable without changing source:

```bash
QOP_PORT=8090 docker compose up --build
```

Stop it with:

```bash
docker compose down
```

## Local DuckDB analytical warehouse

Build an inspectable local analytical model from the same deterministic synthetic generator:

```bash
.venv/bin/python scripts/build_duckdb_warehouse.py \
  --output-path output/warehouse/quality_observability.duckdb \
  --seed 20260716 \
  --run-count 30
```

It creates stage tables, `dim_runs`, `dim_batches`, three fact tables, `mart_run_quality` and an executed `data_quality_checks` table. See [`docs/duckdb-warehouse.md`](docs/duckdb-warehouse.md) for the model, example SQL and scope boundary.

## Power BI-ready export

The repository also produces a reproducible CSV import package for a business-facing Power BI report:

```bash
.venv/bin/python scripts/export_power_bi_dataset.py \
  --output-dir output/power-bi \
  --seed 20260716 \
  --run-count 30
```

The package contains relational synthetic tables, a denormalised run summary and a provenance manifest. It does **not** contain a `.pbix` file; see [`docs/power-bi-import-guide.md`](docs/power-bi-import-guide.md) for the model, DAX measures and four-page report specification.

## Screenshots

| Desktop | Mobile |
|---|---|
| ![Desktop dashboard](docs/assets/dashboard-desktop.png) | ![Mobile dashboard](docs/assets/dashboard-mobile.png) |

The screenshots were captured from the local synthetic demo after API load. They contain no employer, customer or real production data.

## API surface

| Endpoint | Purpose |
|---|---|
| `GET /health` | Liveness endpoint; reports `synthetic-only` classification. |
| `POST /datasets/validate` | Validate a synthetic dataset and persist a JSON report in memory. |
| `GET /reports/latest` | Read the most recently generated report. |
| `GET /reports/{report_id}` | Read a stored validation report. |
| `GET /analytics/overview` | Compute non-decorative KPI from the last validated dataset. |
| `GET /analytics/pareto` | Return defect Pareto values from the last validated dataset. |
| `GET /analytics/trends` | Return daily planned/actual unit trend values. |
| `GET /metrics` | Return Prometheus-style quality and runtime metrics. |

## Verification commands

```bash
.venv/bin/python -m ruff check .
.venv/bin/python -m coverage run -m pytest
.venv/bin/python -m coverage report --fail-under=85
```

The GitHub Actions workflow repeats lint, tests, coverage, Docker build and live HTTP smoke after a future push. It is stored locally in [`.github/workflows/ci.yml`](.github/workflows/ci.yml); no repository has been published from this workspace.

## Data model and limits

- Contract: [`docs/data-contract.md`](docs/data-contract.md)
- Privacy/release rules: [`docs/privacy.md`](docs/privacy.md)
- Portfolio narrative: [`docs/portfolio-case-study.md`](docs/portfolio-case-study.md)
- Candidate recording script: [`docs/demo-script.md`](docs/demo-script.md)

This is a portfolio demonstrator, not a production monitoring system. Reports are intentionally in-memory; persistence, authentication, real manufacturing connectors and claims of business impact are out of scope.
