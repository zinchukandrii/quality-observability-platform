from copy import deepcopy

import pytest

from quality_observability.synthetic_data import generate_dataset
from quality_observability.validation import validate_dataset


def test_generated_dataset_is_valid():
    dataset = generate_dataset(seed=11, run_count=3)
    report = validate_dataset(dataset)

    assert report["is_valid"] is True
    assert report["errors"] == []
    assert report["rows_checked"] == sum(len(rows) for rows in dataset.values())


def test_invalid_actual_units_is_reported_with_row_context():
    dataset = generate_dataset(seed=11, run_count=2)
    dataset["production_runs"][0]["actual_units"] = 100_000

    report = validate_dataset(dataset)

    assert report["is_valid"] is False
    assert {error["code"] for error in report["errors"]} == {"ACTUAL_EXCEEDS_PLANNED"}
    assert report["errors"][0]["record_id"] == "RUN-2026-0001"


def test_invalid_run_contract_fields_are_reported():
    dataset = generate_dataset(seed=12, run_count=1)
    dataset["production_runs"][0].update(
        product_code="PROD-REAL-01",
        planned_units=-1,
        actual_units=-1,
        target_cycle_seconds=0,
        changeover_minutes=-1,
    )

    report = validate_dataset(dataset)

    assert {error["code"] for error in report["errors"]} == {
        "INVALID_PRODUCT_CODE",
        "INVALID_PLANNED_UNITS",
        "INVALID_ACTUAL_UNITS",
        "INVALID_TARGET_CYCLE",
        "INVALID_CHANGEOVER",
    }


def test_drift_thresholds_must_be_positive():
    dataset = generate_dataset(seed=12, run_count=1)

    with pytest.raises(ValueError, match="temperature_drift_threshold"):
        validate_dataset(dataset, temperature_drift_threshold=0)
    with pytest.raises(ValueError, match="quality_rate_drift_threshold"):
        validate_dataset(dataset, quality_rate_drift_threshold=0)


def test_unknown_run_reference_is_reported():
    dataset = deepcopy(generate_dataset(seed=11, run_count=2))
    dataset["batches"][0]["run_id"] = "RUN-UNKNOWN"

    report = validate_dataset(dataset)

    assert report["is_valid"] is False
    assert report["errors"][0]["code"] == "UNKNOWN_RUN_REFERENCE"
    assert report["errors"][0]["record_id"] == "BATCH-00001"


def test_pass_event_with_defect_is_reported():
    dataset = generate_dataset(seed=13, run_count=2)
    event = next(event for event in dataset["quality_events"] if event["inspection_result"] == "PASS")
    event.update(defect_type="alignment", severity=4)

    report = validate_dataset(dataset)

    assert report["is_valid"] is False
    assert {error["code"] for error in report["errors"]} == {"PASS_EVENT_HAS_DEFECT"}


def test_missing_schema_field_is_reported_with_table_and_record_context():
    dataset = generate_dataset(seed=17, run_count=2)
    del dataset["production_runs"][0]["line_id"]

    report = validate_dataset(dataset)

    assert report["is_valid"] is False
    assert report["errors"] == [
        {
            "code": "MISSING_REQUIRED_FIELD",
            "record_id": "RUN-2026-0001",
            "message": "production_runs.line_id is required",
        }
    ]


def test_temperature_drift_is_an_explicit_warning_not_a_schema_failure():
    baseline = generate_dataset(seed=19, run_count=3)
    candidate = deepcopy(baseline)
    for batch in candidate["batches"]:
        batch["temperature_c"] = 72.0
    for batch in baseline["batches"]:
        batch["temperature_c"] = 20.0

    report = validate_dataset(candidate, baseline=baseline, temperature_drift_threshold=5.0)

    assert report["is_valid"] is True
    assert report["errors"] == []
    assert report["warnings"] == [
        {
            "code": "TEMPERATURE_MEAN_DRIFT",
            "record_id": "batches.temperature_c",
            "message": "mean temperature shifted by 52.00C (threshold 5.00C)",
        }
    ]
    assert report["drift_score"] == 10.4


def test_aoi_trace_mismatch_is_a_cross_table_error():
    dataset = generate_dataset(seed=23, run_count=2)
    dataset["aoi_signals"][0]["trace_id"] = "TRACE-UNKNOWN"

    report = validate_dataset(dataset)

    assert report["is_valid"] is False
    assert {error["code"] for error in report["errors"]} == {"AOI_TRACE_MISMATCH"}


def test_failure_rate_drift_is_an_operational_warning():
    baseline = generate_dataset(seed=31, run_count=3)
    candidate = deepcopy(baseline)
    candidate["defects"] = []
    for event in candidate["quality_events"]:
        event.update(inspection_result="PASS", defect_type=None, severity=0)
    for event in candidate["quality_events"][:3]:
        event.update(inspection_result="FAIL", defect_type="alignment", severity=2)
        candidate["defects"].append(
            {
                "defect_id": f"DEF-TEST-{event['event_id']}",
                "event_id": event["event_id"],
                "station_id": "AOI-01",
                "defect_type": "alignment",
                "severity": 2,
                "quantity": 1,
            }
        )
    for event in baseline["quality_events"]:
        event.update(inspection_result="PASS", defect_type=None, severity=0)
    baseline["defects"] = []

    report = validate_dataset(candidate, baseline=baseline, quality_rate_drift_threshold=0.1)

    assert report["is_valid"] is True
    assert {warning["code"] for warning in report["warnings"]} == {"FAILURE_RATE_DRIFT"}
    assert report["drift_score"] == 5.0
