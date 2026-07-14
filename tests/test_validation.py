from copy import deepcopy

from quality_observability.synthetic_data import generate_dataset
from quality_observability.validation import validate_dataset


def test_generated_dataset_is_valid():
    report = validate_dataset(generate_dataset(seed=11, run_count=3))

    assert report["is_valid"] is True
    assert report["errors"] == []
    assert report["rows_checked"] == 15


def test_invalid_actual_units_is_reported_with_row_context():
    dataset = generate_dataset(seed=11, run_count=2)
    dataset["production_runs"][0]["actual_units"] = 100_000

    report = validate_dataset(dataset)

    assert report["is_valid"] is False
    assert {error["code"] for error in report["errors"]} == {"ACTUAL_EXCEEDS_PLANNED"}
    assert report["errors"][0]["record_id"] == "RUN-2026-0001"


def test_unknown_run_reference_is_reported():
    dataset = deepcopy(generate_dataset(seed=11, run_count=2))
    dataset["batches"][0]["run_id"] = "RUN-UNKNOWN"

    report = validate_dataset(dataset)

    assert report["is_valid"] is False
    assert report["errors"][0]["code"] == "UNKNOWN_RUN_REFERENCE"
    assert report["errors"][0]["record_id"] == "BATCH-00001"


def test_pass_event_with_defect_is_reported():
    dataset = generate_dataset(seed=13, run_count=2)
    dataset["quality_events"][0].update(
        inspection_result="PASS", defect_type="alignment", severity=4
    )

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
