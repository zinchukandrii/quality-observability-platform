"""Fail-closed validation for the synthetic data contract v1."""

from __future__ import annotations

from typing import Any


REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    "production_runs": (
        "run_id",
        "line_id",
        "started_at",
        "planned_units",
        "actual_units",
        "changeover_minutes",
    ),
    "batches": ("batch_id", "run_id", "temperature_c", "quality_status"),
    "quality_events": (
        "event_id",
        "batch_id",
        "inspection_result",
        "defect_type",
        "severity",
    ),
}


def _error(code: str, record_id: str, message: str) -> dict[str, str]:
    return {"code": code, "record_id": record_id, "message": message}


def _validate_required_fields(
    table_name: str, records: list[dict[str, Any]], errors: list[dict[str, str]]
) -> None:
    identifier = REQUIRED_FIELDS[table_name][0]
    for row in records:
        record_id = str(row.get(identifier, f"<missing-{identifier}>"))
        for field in REQUIRED_FIELDS[table_name]:
            if field not in row:
                errors.append(
                    _error(
                        "MISSING_REQUIRED_FIELD",
                        record_id,
                        f"{table_name}.{field} is required",
                    )
                )


def _mean_temperature(batches: list[dict[str, Any]]) -> float | None:
    temperatures = [row.get("temperature_c") for row in batches]
    if not temperatures or not all(isinstance(value, (int, float)) for value in temperatures):
        return None
    return sum(float(value) for value in temperatures) / len(temperatures)


def validate_dataset(
    dataset: dict[str, list[dict[str, Any]]],
    *,
    baseline: dict[str, list[dict[str, Any]]] | None = None,
    temperature_drift_threshold: float = 5.0,
) -> dict[str, Any]:
    """Validate contract v1 and return a serialisable quality report.

    Errors mean the data violates its structural contract. Warnings, including
    temperature drift, preserve a valid dataset but surface operational signals.
    Input dictionaries are never mutated.
    """
    if temperature_drift_threshold <= 0:
        raise ValueError("temperature_drift_threshold must be greater than 0")

    required = tuple(REQUIRED_FIELDS)
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    if any(name not in dataset or not isinstance(dataset[name], list) for name in required):
        missing = [name for name in required if name not in dataset or not isinstance(dataset[name], list)]
        return {
            "is_valid": False,
            "rows_checked": 0,
            "errors": [_error("MISSING_COLLECTION", ",".join(missing), "required collection missing")],
            "warnings": warnings,
            "drift_score": 0.0,
        }

    runs = dataset["production_runs"]
    batches = dataset["batches"]
    events = dataset["quality_events"]
    for table_name, records in (
        ("production_runs", runs),
        ("batches", batches),
        ("quality_events", events),
    ):
        _validate_required_fields(table_name, records, errors)

    run_ids = {row.get("run_id") for row in runs}
    batch_ids = {row.get("batch_id") for row in batches}

    for run in runs:
        record_id = str(run.get("run_id", "<missing-run-id>"))
        planned = run.get("planned_units")
        actual = run.get("actual_units")
        if not isinstance(planned, int) or planned <= 0:
            errors.append(_error("INVALID_PLANNED_UNITS", record_id, "planned_units must be a positive integer"))
        if not isinstance(actual, int) or actual < 0:
            errors.append(_error("INVALID_ACTUAL_UNITS", record_id, "actual_units must be a non-negative integer"))
        elif isinstance(planned, int) and actual > planned:
            errors.append(_error("ACTUAL_EXCEEDS_PLANNED", record_id, "actual_units cannot exceed planned_units"))

    for batch in batches:
        record_id = str(batch.get("batch_id", "<missing-batch-id>"))
        if batch.get("run_id") not in run_ids:
            errors.append(_error("UNKNOWN_RUN_REFERENCE", record_id, "batch run_id does not exist"))
        temperature = batch.get("temperature_c")
        if not isinstance(temperature, (int, float)) or not 15.0 <= temperature <= 80.0:
            errors.append(_error("TEMPERATURE_OUT_OF_RANGE", record_id, "temperature_c must be within 15.0..80.0"))
        if batch.get("quality_status") not in {"PASS", "HOLD"}:
            errors.append(_error("INVALID_QUALITY_STATUS", record_id, "quality_status must be PASS or HOLD"))

    for event in events:
        record_id = str(event.get("event_id", "<missing-event-id>"))
        if event.get("batch_id") not in batch_ids:
            errors.append(_error("UNKNOWN_BATCH_REFERENCE", record_id, "event batch_id does not exist"))
        result = event.get("inspection_result")
        defect = event.get("defect_type")
        severity = event.get("severity")
        if result == "PASS" and (defect is not None or severity != 0):
            errors.append(_error("PASS_EVENT_HAS_DEFECT", record_id, "PASS event must have null defect_type and severity 0"))
        elif result == "FAIL" and (not defect or not isinstance(severity, int) or not 1 <= severity <= 5):
            errors.append(_error("INVALID_FAIL_EVENT", record_id, "FAIL event needs defect_type and severity 1..5"))
        elif result not in {"PASS", "FAIL"}:
            errors.append(_error("INVALID_INSPECTION_RESULT", record_id, "inspection_result must be PASS or FAIL"))

    drift_score = 0.0
    if baseline is not None and isinstance(baseline.get("batches"), list):
        baseline_mean = _mean_temperature(baseline["batches"])
        candidate_mean = _mean_temperature(batches)
        if baseline_mean is not None and candidate_mean is not None:
            absolute_shift = abs(candidate_mean - baseline_mean)
            drift_score = round(absolute_shift / temperature_drift_threshold, 2)
            if absolute_shift > temperature_drift_threshold:
                warnings.append(
                    _error(
                        "TEMPERATURE_MEAN_DRIFT",
                        "batches.temperature_c",
                        "mean temperature shifted by "
                        f"{absolute_shift:.2f}C (threshold {temperature_drift_threshold:.2f}C)",
                    )
                )

    return {
        "is_valid": not errors,
        "rows_checked": len(runs) + len(batches) + len(events),
        "errors": errors,
        "warnings": warnings,
        "drift_score": drift_score,
    }
