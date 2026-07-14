from fastapi.testclient import TestClient

from quality_observability.api import create_app


def test_dashboard_is_served_with_synthetic_data_provenance():
    client = TestClient(create_app(seed_demo=True))

    page = client.get("/")
    stylesheet = client.get("/static/styles.css")
    script = client.get("/static/app.js")

    assert page.status_code == stylesheet.status_code == script.status_code == 200
    assert "Synthetic data — demonstrator only" in page.text
    assert "Quality Observability" in page.text
    assert "overflow-x: hidden" in stylesheet.text
    assert "minmax(0, 1fr)" in stylesheet.text
    assert "overflow-wrap: anywhere" in stylesheet.text


def test_seeded_dashboard_has_a_validation_report_and_changeover_kpi():
    client = TestClient(create_app(seed_demo=True))

    report = client.get("/reports/latest")
    overview = client.get("/analytics/overview")

    assert report.status_code == overview.status_code == 200
    assert report.json()["report_id"]
    assert report.json()["rows_checked"] > 0
    assert overview.json()["mean_changeover_minutes"] > 0
