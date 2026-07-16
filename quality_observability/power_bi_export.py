"""Export deterministic synthetic data as a Power BI import package."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from quality_observability.synthetic_data import generate_dataset

TABLE_FIELDS: dict[str, list[str]] = {
    "production_runs": [
        "run_id",
        "line_id",
        "product_code",
        "started_at",
        "planned_units",
        "actual_units",
        "target_cycle_seconds",
        "changeover_minutes",
    ],
    "batches": [
        "batch_id",
        "run_id",
        "trace_id",
        "temperature_c",
        "quality_status",
        "aoi_flag",
    ],
    "quality_events": [
        "event_id",
        "batch_id",
        "trace_id",
        "inspection_result",
        "defect_type",
        "severity",
        "out_of_range_flag",
    ],
    "defects": [
        "defect_id",
        "event_id",
        "station_id",
        "defect_type",
        "severity",
        "quantity",
    ],
    "aoi_signals": [
        "signal_id",
        "batch_id",
        "trace_id",
        "station_id",
        "anomaly_score",
        "detection_confidence",
        "flagged",
    ],
}

SUMMARY_FIELDS = [
    "run_id",
    "started_at",
    "line_id",
    "product_code",
    "planned_units",
    "actual_units",
    "yield_rate",
    "changeover_minutes",
    "batch_count",
    "inspection_pass_count",
    "inspection_fail_count",
    "defect_quantity",
    "aoi_flagged_signal_count",
    "out_of_range_event_count",
]

RELATIONSHIPS = [
    {"from": "production_runs.run_id", "to": "batches.run_id"},
    {"from": "batches.batch_id", "to": "quality_events.batch_id"},
    {"from": "quality_events.event_id", "to": "defects.event_id"},
    {"from": "batches.batch_id", "to": "aoi_signals.batch_id"},
    {"from": "production_runs.run_id", "to": "run_quality_summary.run_id"},
]


def _write_csv(path: Path, *, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def _build_run_quality_summary(dataset: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    batch_to_run = {row["batch_id"]: row["run_id"] for row in dataset["batches"]}
    event_to_run = {
        row["event_id"]: batch_to_run[row["batch_id"]]
        for row in dataset["quality_events"]
    }
    batches_per_run = Counter(batch_to_run.values())
    pass_per_run: Counter[str] = Counter()
    fail_per_run: Counter[str] = Counter()
    out_of_range_per_run: Counter[str] = Counter()
    for event in dataset["quality_events"]:
        run_id = batch_to_run[event["batch_id"]]
        if event["inspection_result"] == "PASS":
            pass_per_run[run_id] += 1
        else:
            fail_per_run[run_id] += 1
        if event["out_of_range_flag"] is True:
            out_of_range_per_run[run_id] += 1

    defect_quantity_per_run: Counter[str] = Counter()
    for defect in dataset["defects"]:
        defect_quantity_per_run[event_to_run[defect["event_id"]]] += int(defect["quantity"])

    flagged_per_run: Counter[str] = Counter()
    for signal in dataset["aoi_signals"]:
        if signal["flagged"] is True:
            flagged_per_run[batch_to_run[signal["batch_id"]]] += 1

    summary: list[dict[str, Any]] = []
    for run in dataset["production_runs"]:
        run_id = run["run_id"]
        summary.append(
            {
                "run_id": run_id,
                "started_at": run["started_at"],
                "line_id": run["line_id"],
                "product_code": run["product_code"],
                "planned_units": run["planned_units"],
                "actual_units": run["actual_units"],
                "yield_rate": round(run["actual_units"] / run["planned_units"], 4),
                "changeover_minutes": run["changeover_minutes"],
                "batch_count": batches_per_run[run_id],
                "inspection_pass_count": pass_per_run[run_id],
                "inspection_fail_count": fail_per_run[run_id],
                "defect_quantity": defect_quantity_per_run[run_id],
                "aoi_flagged_signal_count": flagged_per_run[run_id],
                "out_of_range_event_count": out_of_range_per_run[run_id],
            }
        )
    return summary


def export_power_bi_dataset(output_dir: Path, *, seed: int, run_count: int) -> dict[str, Any]:
    """Write reproducible synthetic-only CSV tables and their Power BI manifest."""
    output_dir.mkdir(parents=True, exist_ok=True)
    dataset = generate_dataset(seed=seed, run_count=run_count)
    for collection, fields in TABLE_FIELDS.items():
        _write_csv(
            output_dir / f"{collection}.csv",
            fieldnames=fields,
            rows=dataset[collection],
        )

    summary = _build_run_quality_summary(dataset)
    _write_csv(
        output_dir / "run_quality_summary.csv",
        fieldnames=SUMMARY_FIELDS,
        rows=summary,
    )
    row_counts = {collection: len(rows) for collection, rows in dataset.items()}
    row_counts["run_quality_summary"] = len(summary)
    manifest = {
        "data_classification": "synthetic-only",
        "synthetic_data": True,
        "generator": "quality_observability.synthetic_data.generate_dataset",
        "seed": seed,
        "run_count": run_count,
        "relationships": RELATIONSHIPS,
        "row_counts": row_counts,
    }
    (output_dir / "power_bi_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return {
        "data_classification": manifest["data_classification"],
        "seed": seed,
        "run_count": run_count,
        "files": sorted([f"{collection}.csv" for collection in TABLE_FIELDS] + [
            "run_quality_summary.csv",
            "power_bi_manifest.json",
        ]),
    }
