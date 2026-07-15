from quality_observability.synthetic_data import generate_dataset


def test_same_seed_generates_identical_dataset():
    assert generate_dataset(seed=20260714, run_count=3) == generate_dataset(
        seed=20260714, run_count=3
    )


def test_generated_dataset_obeys_cross_table_references_and_traceability():
    dataset = generate_dataset(seed=7, run_count=4)

    run_ids = {row["run_id"] for row in dataset["production_runs"]}
    batch_ids = {row["batch_id"] for row in dataset["batches"]}
    batch_traces = {row["batch_id"]: row["trace_id"] for row in dataset["batches"]}
    event_ids = {row["event_id"] for row in dataset["quality_events"]}
    event_results = {row["event_id"]: row["inspection_result"] for row in dataset["quality_events"]}

    assert set(dataset) == {
        "production_runs",
        "batches",
        "quality_events",
        "defects",
        "aoi_signals",
    }
    assert len(run_ids) == 4
    assert all(row["run_id"] in run_ids for row in dataset["batches"])
    assert all(row["batch_id"] in batch_ids for row in dataset["quality_events"])
    assert all(row["trace_id"] == batch_traces[row["batch_id"]] for row in dataset["quality_events"])
    assert all(row["event_id"] in event_ids for row in dataset["defects"])
    assert all(event_results[row["event_id"]] == "FAIL" for row in dataset["defects"])
    assert all(row["batch_id"] in batch_ids for row in dataset["aoi_signals"])
    assert all(row["trace_id"] == batch_traces[row["batch_id"]] for row in dataset["aoi_signals"])


def test_pass_events_have_no_defect_and_fail_events_have_severity():
    dataset = generate_dataset(seed=9, run_count=5)

    for event in dataset["quality_events"]:
        if event["inspection_result"] == "PASS":
            assert event["defect_type"] is None
            assert event["severity"] == 0
        else:
            assert event["defect_type"] is not None
            assert 1 <= event["severity"] <= 5
