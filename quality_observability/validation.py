"""Fail-closed validation for the synthetic data contract v1."""

from __future__ import annotations

from typing import Any, TypeGuard


REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    "production_runs": (
        "run_id",
        "line_id",
        "product_code",
        "started_at",
        "planned_units",
        "actual_units",
        "target_cycle_seconds",
        "changeover_minutes",
    ),
    "batches": ("batch_id", "run_id", "trace_id", "temperature_c", "quality_status", "aoi_flag"),
    "quality_events": (
        "event_id",
        "batch_id",
        "trace_id",
        "inspection_result",
        "defect_type",
        "severity",
        "out_of_range_flag",
    ),
    "defects": ("defect_id", "event_id", "station_id", "defect_type", "severity", "quantity"),
    "aoi_signals": (
        "signal_id",
        "batch_id",
        "trace_id",
        "station_id",
        "anomaly_score",
        "detection_confidence",
        "flagged",
    ),
}
STATIONS = {"AOI-01", "AOI-02", "AOI-03"}


def _error(code: str, record_id: str, message: str) -> dict[str, str]:
    return {"code": code, "record_id": record_id, "message": message}


def _is_number(value: Any) -> TypeGuard[int | float]:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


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
    if not temperatures or not all(_is_number(value) for value in temperatures):
        return None
    return sum(float(value) for value in temperatures) / len(temperatures)


def _failure_rate(events: list[dict[str, Any]]) -> float | None:
    results = [row.get("inspection_result") for row in events]
    if not results or any(result not in {"PASS", "FAIL"} for result in results):
        return None
    return sum(result == "FAIL" for result in results) / len(results)


def _add_unique_id_errors(
    records: list[dict[str, Any]], identifier: str, table_name: str, errors: list[dict[str, str]]
) -> None:
    seen: set[Any] = set()
    for row in records:
        record_id = str(row.get(identifier, f"<missing-{identifier}>"))
        if row.get(identifier) in seen:
            errors.append(_error("DUPLICATE_IDENTIFIER", record_id, f"duplicate {table_name}.{identifier}"))
        seen.add(row.get(identifier))


def validate_dataset(
    dataset: dict[str, list[dict[str, Any]]],
    *,
    baseline: dict[str, list[dict[str, Any]]] | None = None,
    temperature_drift_threshold: float = 5.0,
    quality_rate_drift_threshold: float = 0.10,
) -> dict[str, Any]:
    """Validate the synthetic data contract and return a serialisable report.

    Errors mean the input violates its structural contract. Temperature and failure-rate
    drift are warnings: operational signals remain visible without masquerading as
    malformed data. Input dictionaries are never mutated.
    """
    if temperature_drift_threshold <= 0:
        raise ValueError("temperature_drift_threshold must be greater than 0")
    if quality_rate_drift_threshold <= 0:
        raise ValueError("quality_rate_drift_threshold must be greater than 0")

    required = tuple(REQUIRED_FIELDS)
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    missing = [name for name in required if name not in dataset or not isinstance(dataset[name], list)]
    if missing:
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
    defects = dataset["defects"]
    aoi_signals = dataset["aoi_signals"]
    tables = {
        "production_runs": runs,
        "batches": batches,
        "quality_events": events,
        "defects": defects,
        "aoi_signals": aoi_signals,
    }
    for table_name, records in tables.items():
        _validate_required_fields(table_name, records, errors)
        _add_unique_id_errors(records, REQUIRED_FIELDS[table_name][0], table_name, errors)

    run_ids = {row.get("run_id") for row in runs}
    batches_by_id = {row.get("batch_id"): row for row in batches}
    event_by_id = {row.get("event_id"): row for row in events}

    for run in runs:
        record_id = str(run.get("run_id", "<missing-run-id>"))
        product_code = run.get("product_code")
        planned = run.get("planned_units")
        actual = run.get("actual_units")
        target_cycle = run.get("target_cycle_seconds")
        changeover = run.get("changeover_minutes")
        if not isinstance(product_code, str) or not product_code.startswith("SYN-PROD-"):
            errors.append(_error("INVALID_PRODUCT_CODE", record_id, "product_code must use SYN-PROD-*"))
        if not isinstance(planned, int) or planned <= 0:
            errors.append(_error("INVALID_PLANNED_UNITS", record_id, "planned_units must be a positive integer"))
        if not isinstance(actual, int) or actual < 0:
            errors.append(_error("INVALID_ACTUAL_UNITS", record_id, "actual_units must be a non-negative integer"))
        elif isinstance(planned, int) and actual > planned:
            errors.append(_error("ACTUAL_EXCEEDS_PLANNED", record_id, "actual_units cannot exceed planned_units"))
        if not isinstance(target_cycle, int) or target_cycle <= 0:
            errors.append(_error("INVALID_TARGET_CYCLE", record_id, "target_cycle_seconds must be a positive integer"))
        if not isinstance(changeover, int) or changeover < 0:
            errors.append(_error("INVALID_CHANGEOVER", record_id, "changeover_minutes must be a non-negative integer"))

    for batch in batches:
        record_id = str(batch.get("batch_id", "<missing-batch-id>"))
        if batch.get("run_id") not in run_ids:
            errors.append(_error("UNKNOWN_RUN_REFERENCE", record_id, "batch run_id does not exist"))
        if not isinstance(batch.get("trace_id"), str) or not batch.get("trace_id"):
            errors.append(_error("INVALID_TRACE_ID", record_id, "trace_id must be a non-empty string"))
        temperature = batch.get("temperature_c")
        if not _is_number(temperature) or not 15.0 <= float(temperature) <= 80.0:
            errors.append(_error("TEMPERATURE_OUT_OF_RANGE", record_id, "temperature_c must be within 15.0..80.0"))
        if batch.get("quality_status") not in {"PASS", "HOLD"}:
            errors.append(_error("INVALID_QUALITY_STATUS", record_id, "quality_status must be PASS or HOLD"))
        if not isinstance(batch.get("aoi_flag"), bool):
            errors.append(_error("INVALID_AOI_FLAG", record_id, "aoi_flag must be boolean"))

    fail_event_ids: set[Any] = set()
    for event in events:
        record_id = str(event.get("event_id", "<missing-event-id>"))
        batch = batches_by_id.get(event.get("batch_id"))
        if batch is None:
            errors.append(_error("UNKNOWN_BATCH_REFERENCE", record_id, "event batch_id does not exist"))
        elif event.get("trace_id") != batch.get("trace_id"):
            errors.append(_error("EVENT_TRACE_MISMATCH", record_id, "event trace_id must match its batch"))
        if not isinstance(event.get("out_of_range_flag"), bool):
            errors.append(_error("INVALID_OUT_OF_RANGE_FLAG", record_id, "out_of_range_flag must be boolean"))
        result = event.get("inspection_result")
        defect_type = event.get("defect_type")
        severity = event.get("severity")
        if result == "PASS" and (defect_type is not None or severity != 0):
            errors.append(_error("PASS_EVENT_HAS_DEFECT", record_id, "PASS event must have null defect_type and severity 0"))
        elif result == "FAIL":
            fail_event_ids.add(event.get("event_id"))
            if not defect_type or not isinstance(severity, int) or not 1 <= severity <= 5:
                errors.append(_error("INVALID_FAIL_EVENT", record_id, "FAIL event needs defect_type and severity 1..5"))
        elif result not in {"PASS", "FAIL"}:
            errors.append(_error("INVALID_INSPECTION_RESULT", record_id, "inspection_result must be PASS or FAIL"))

    defects_by_event: dict[Any, list[dict[str, Any]]] = {}
    for defect in defects:
        record_id = str(defect.get("defect_id", "<missing-defect-id>"))
        event = event_by_id.get(defect.get("event_id"))
        if event is None:
            errors.append(_error("UNKNOWN_EVENT_REFERENCE", record_id, "defect event_id does not exist"))
        elif event.get("inspection_result") != "FAIL":
            errors.append(_error("DEFECT_FOR_NON_FAIL_EVENT", record_id, "defect must reference a FAIL event"))
        elif defect.get("defect_type") != event.get("defect_type") or defect.get("severity") != event.get("severity"):
            errors.append(_error("DEFECT_EVENT_MISMATCH", record_id, "defect type and severity must match its event"))
        if defect.get("station_id") not in STATIONS:
            errors.append(_error("INVALID_AOI_STATION", record_id, "station_id must be a supported synthetic AOI station"))
        if not isinstance(defect.get("quantity"), int) or defect.get("quantity") < 1:
            errors.append(_error("INVALID_DEFECT_QUANTITY", record_id, "quantity must be a positive integer"))
        defects_by_event.setdefault(defect.get("event_id"), []).append(defect)
    for event_id in fail_event_ids:
        if event_id not in defects_by_event:
            errors.append(_error("MISSING_DEFECT_FOR_FAIL_EVENT", str(event_id), "FAIL event needs a defect record"))

    for signal in aoi_signals:
        record_id = str(signal.get("signal_id", "<missing-signal-id>"))
        batch = batches_by_id.get(signal.get("batch_id"))
        if batch is None:
            errors.append(_error("UNKNOWN_AOI_BATCH_REFERENCE", record_id, "AOI signal batch_id does not exist"))
        elif signal.get("trace_id") != batch.get("trace_id"):
            errors.append(_error("AOI_TRACE_MISMATCH", record_id, "AOI trace_id must match its batch"))
        if signal.get("station_id") not in STATIONS:
            errors.append(_error("INVALID_AOI_STATION", record_id, "station_id must be a supported synthetic AOI station"))
        score = signal.get("anomaly_score")
        confidence = signal.get("detection_confidence")
        if not _is_number(score) or not 0.0 <= float(score) <= 1.0:
            errors.append(_error("INVALID_ANOMALY_SCORE", record_id, "anomaly_score must be within 0.0..1.0"))
        if not _is_number(confidence) or not 0.0 <= float(confidence) <= 1.0:
            errors.append(_error("INVALID_DETECTION_CONFIDENCE", record_id, "detection_confidence must be within 0.0..1.0"))
        if not isinstance(signal.get("flagged"), bool):
            errors.append(_error("INVALID_AOI_FLAG", record_id, "flagged must be boolean"))
        elif _is_number(score) and signal["flagged"] != (float(score) >= 0.75):
            errors.append(_error("AOI_FLAG_SCORE_MISMATCH", record_id, "flagged must match anomaly_score threshold 0.75"))

    drift_components: list[float] = []
    if baseline is not None:
        baseline_batches = baseline.get("batches")
        if isinstance(baseline_batches, list):
            baseline_mean = _mean_temperature(baseline_batches)
            candidate_mean = _mean_temperature(batches)
            if baseline_mean is not None and candidate_mean is not None:
                absolute_shift = abs(candidate_mean - baseline_mean)
                drift_components.append(absolute_shift / temperature_drift_threshold)
                if absolute_shift > temperature_drift_threshold:
                    warnings.append(
                        _error(
                            "TEMPERATURE_MEAN_DRIFT",
                            "batches.temperature_c",
                            "mean temperature shifted by "
                            f"{absolute_shift:.2f}C (threshold {temperature_drift_threshold:.2f}C)",
                        )
                    )
        baseline_events = baseline.get("quality_events")
        if isinstance(baseline_events, list):
            baseline_rate = _failure_rate(baseline_events)
            candidate_rate = _failure_rate(events)
            if baseline_rate is not None and candidate_rate is not None:
                absolute_shift = abs(candidate_rate - baseline_rate)
                drift_components.append(absolute_shift / quality_rate_drift_threshold)
                if absolute_shift > quality_rate_drift_threshold:
                    warnings.append(
                        _error(
                            "FAILURE_RATE_DRIFT",
                            "quality_events.inspection_result",
                            "failure rate shifted by "
                            f"{absolute_shift * 100:.2f} percentage points "
                            f"(threshold {quality_rate_drift_threshold * 100:.2f})",
                        )
                    )

    return {
        "is_valid": not errors,
        "rows_checked": sum(len(records) for records in tables.values()),
        "errors": errors,
        "warnings": warnings,
        "drift_score": round(max(drift_components, default=0.0), 2),
    }
