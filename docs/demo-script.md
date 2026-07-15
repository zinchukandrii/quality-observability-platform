# 60–90 second demo recording script (CANDIDATE)

> This is a recording script, **not** evidence that a video has already been published.

## Setup

```bash
docker compose up --build
```

Open `http://127.0.0.1:8012/` with the dashboard fully loaded.

## Narrative

| Time | On-screen action | Spoken point |
|---:|---|---|
| 0–10 s | Show README title and synthetic-data disclaimer. | “This is a public quality-observability demonstrator; every record is synthetic.” |
| 10–25 s | Open dashboard overview and point to runs, batches, inspection rate and mean changeover. | “Each KPI is fetched from FastAPI; the UI contains no hard-coded metrics.” |
| 25–40 s | Show Defect Pareto and anomaly panel. | “Pareto aggregates defect quantities; AOI-like flags, out-of-range events and drift remain visible separately.” |
| 40–55 s | Open `/docs` and then `/metrics`. | “The same validation pipeline exposes an OpenAPI contract and Prometheus-style metrics.” |
| 55–75 s | Use Swagger to call `POST /datasets/validate` with a synthetic fixture, then open its report. | “Schema, range, cross-table and trace checks fail closed; temperature and failure-rate drift are warnings.” |
| 75–90 s | Return to README Docker command and limitations. | “Docker and CI gates make it reproducible; persistence, real connectors and production claims are intentionally out of scope.” |

## Publication checklist

- [ ] Record only synthetic dashboard data.
- [ ] Check the disclaimer is visible in the captured opening frame.
- [ ] Verify no private browser tabs, credentials, hostnames or filesystem paths are visible.
- [ ] Publish a video link only after manual review.
