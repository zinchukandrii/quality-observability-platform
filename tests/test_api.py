from fastapi.testclient import TestClient

from quality_observability.api import create_app
from quality_observability.synthetic_data import generate_dataset


def test_validate_endpoint_persists_report_and_exposes_metrics():
    client = TestClient(create_app())
    payload = {"dataset": generate_dataset(seed=23, run_count=3)}

    response = client.post("/datasets/validate", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert body["is_valid"] is True
    assert body["report_id"]
    assert body["rows_checked"] == 15

    stored = client.get(f"/reports/{body['report_id']}")
    assert stored.status_code == 200
    assert stored.json() == body

    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "rows_valid 15" in metrics.text
    assert "rows_invalid 0" in metrics.text
    assert "validation_errors_total 0" in metrics.text


def test_analytics_endpoints_use_the_last_validated_dataset():
    client = TestClient(create_app())
    dataset = generate_dataset(seed=29, run_count=4)
    for event in dataset["quality_events"]:
        event.update(inspection_result="PASS", defect_type=None, severity=0)
    dataset["quality_events"][0].update(
        inspection_result="FAIL", defect_type="alignment", severity=3
    )
    assert client.post("/datasets/validate", json={"dataset": dataset}).status_code == 201

    overview = client.get("/analytics/overview")
    pareto = client.get("/analytics/pareto")
    trends = client.get("/analytics/trends")

    assert overview.status_code == pareto.status_code == trends.status_code == 200
    assert overview.json()["run_count"] == 4
    assert overview.json()["batch_count"] == 8
    assert pareto.json()["items"][0]["defect_type"] == "alignment"
    assert sum(point["run_count"] for point in trends.json()["items"]) == 4


def test_unknown_report_returns_404():
    client = TestClient(create_app())

    response = client.get("/reports/does-not-exist")

    assert response.status_code == 404
