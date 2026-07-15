"""FastAPI vertical slice for validation, reports, analytics and metrics."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Response, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from quality_observability.synthetic_data import generate_dataset
from quality_observability.validation import validate_dataset

STATIC_DIR = Path(__file__).with_name("static")


class ValidationRequest(BaseModel):
    """A synthetic dataset plus an optional synthetic baseline."""

    dataset: dict[str, list[dict[str, Any]]]
    baseline: dict[str, list[dict[str, Any]]] | None = None
    temperature_drift_threshold: float = Field(default=5.0, gt=0)
    quality_rate_drift_threshold: float = Field(default=0.10, gt=0)


def _overview(dataset: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    runs = dataset["production_runs"]
    batches = dataset["batches"]
    events = dataset["quality_events"]
    defects = dataset["defects"]
    aoi_signals = dataset["aoi_signals"]
    passed = sum(event.get("inspection_result") == "PASS" for event in events)
    return {
        "run_count": len(runs),
        "batch_count": len(batches),
        "quality_event_count": len(events),
        "defect_count": len(defects),
        "defect_quantity": sum(int(defect.get("quantity", 0)) for defect in defects),
        "aoi_flagged_signal_count": sum(signal.get("flagged") is True for signal in aoi_signals),
        "out_of_range_event_count": sum(event.get("out_of_range_flag") is True for event in events),
        "planned_units": sum(int(row.get("planned_units", 0)) for row in runs),
        "actual_units": sum(int(row.get("actual_units", 0)) for row in runs),
        "inspection_pass_rate": round(passed / len(events), 4) if events else 0.0,
        "mean_changeover_minutes": round(
            sum(int(row.get("changeover_minutes", 0)) for row in runs) / len(runs), 2
        )
        if runs
        else 0.0,
        "synthetic_data": True,
    }


def _pareto(dataset: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    counts = Counter()
    for defect in dataset["defects"]:
        defect_type = defect.get("defect_type")
        quantity = defect.get("quantity")
        if defect_type and isinstance(quantity, int) and quantity > 0:
            counts[str(defect_type)] += quantity
    items = [
        {"defect_type": defect_type, "count": count}
        for defect_type, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]
    return {"items": items, "synthetic_data": True}


def _trends(dataset: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    buckets: dict[str, dict[str, int]] = defaultdict(
        lambda: {"run_count": 0, "planned_units": 0, "actual_units": 0}
    )
    for run in dataset["production_runs"]:
        day = str(run.get("started_at", "unknown"))[:10]
        bucket = buckets[day]
        bucket["run_count"] += 1
        bucket["planned_units"] += int(run.get("planned_units", 0))
        bucket["actual_units"] += int(run.get("actual_units", 0))
    return {
        "items": [{"date": day, **buckets[day]} for day in sorted(buckets)],
        "synthetic_data": True,
    }


def create_app(*, seed_demo: bool = False) -> FastAPI:
    """Create an isolated application; each instance owns its in-memory state."""

    app = FastAPI(
        title="Quality Observability Platform",
        version="0.1.0",
        description="Synthetic data demonstrator only. No real production data.",
    )
    reports: dict[str, dict[str, Any]] = {}
    latest_dataset: dict[str, list[dict[str, Any]]] | None = None
    metrics: dict[str, int | float] = {
        "rows_valid": 0,
        "rows_invalid": 0,
        "validation_errors_total": 0,
        "drift_score": 0.0,
        "report_generation_seconds": 0.0,
    }

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "data_classification": "synthetic-only"}

    @app.post("/datasets/validate", status_code=status.HTTP_201_CREATED)
    def validate(payload: ValidationRequest) -> dict[str, Any]:
        nonlocal latest_dataset
        started = perf_counter()
        quality = validate_dataset(
            payload.dataset,
            baseline=payload.baseline,
            temperature_drift_threshold=payload.temperature_drift_threshold,
            quality_rate_drift_threshold=payload.quality_rate_drift_threshold,
        )
        report_id = uuid4().hex
        elapsed = perf_counter() - started
        report = {
            "report_id": report_id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "synthetic_data": True,
            **quality,
        }
        reports[report_id] = report
        latest_dataset = payload.dataset

        invalid_ids = {error["record_id"] for error in quality["errors"]}
        invalid_rows = min(len(invalid_ids), quality["rows_checked"])
        metrics["rows_invalid"] = invalid_rows
        metrics["rows_valid"] = quality["rows_checked"] - invalid_rows
        metrics["validation_errors_total"] = len(quality["errors"])
        metrics["drift_score"] = quality["drift_score"]
        metrics["report_generation_seconds"] = elapsed
        return report

    @app.get("/reports/latest")
    def latest_report() -> dict[str, Any]:
        if not reports:
            raise HTTPException(status_code=404, detail="no report available")
        return next(reversed(reports.values()))

    @app.get("/reports/{report_id}")
    def report(report_id: str) -> dict[str, Any]:
        if report_id not in reports:
            raise HTTPException(status_code=404, detail="report not found")
        return reports[report_id]

    def require_dataset() -> dict[str, list[dict[str, Any]]]:
        if latest_dataset is None:
            raise HTTPException(status_code=404, detail="no validated dataset available")
        return latest_dataset

    @app.get("/analytics/overview")
    def overview() -> dict[str, Any]:
        return _overview(require_dataset())

    @app.get("/analytics/pareto")
    def pareto() -> dict[str, Any]:
        return _pareto(require_dataset())

    @app.get("/analytics/trends")
    def trends() -> dict[str, Any]:
        return _trends(require_dataset())

    @app.get("/metrics")
    def prometheus_metrics() -> Response:
        lines = [
            "# Synthetic demonstrator metrics",
            f"rows_valid {metrics['rows_valid']}",
            f"rows_invalid {metrics['rows_invalid']}",
            f"validation_errors_total {metrics['validation_errors_total']}",
            f"drift_score {metrics['drift_score']}",
            f"report_generation_seconds {float(metrics['report_generation_seconds']):.6f}",
            "",
        ]
        return Response("\n".join(lines), media_type="text/plain; version=0.0.4")

    if seed_demo:
        validate(ValidationRequest(dataset=generate_dataset(seed=20260714, run_count=8)))

    return app


app = create_app(seed_demo=True)
