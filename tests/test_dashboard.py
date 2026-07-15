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
    assert "dashboard-shell" in page.text
    assert 'id="refresh-data"' in page.text
    assert "Defect Pareto" in page.text
    assert "Run trend" in page.text
    assert "AOI flagged signals" in page.text
    assert "Out-of-range events" in page.text
    assert "aoi_flagged_signal_count" in script.text
    assert "out_of_range_event_count" in script.text
    assert "refresh-data" in script.text
    assert "is-loading" in script.text
    assert "white-space:normal" in stylesheet.text
    assert "app-toolbar" in stylesheet.text
    assert "kpi-card" in stylesheet.text
    assert "grid-template-columns:minmax(0,160px)" in stylesheet.text
    assert "grid-template-columns:minmax(0,105px)" in stylesheet.text
    assert "overflow-x:hidden" in stylesheet.text
    assert "minmax(0,1fr)" in stylesheet.text
    assert "overflow-wrap:anywhere" in stylesheet.text


def test_seeded_dashboard_has_a_validation_report_and_changeover_kpi():
    client = TestClient(create_app(seed_demo=True))

    report = client.get("/reports/latest")
    overview = client.get("/analytics/overview")

    assert report.status_code == overview.status_code == 200
    assert report.json()["report_id"]
    assert report.json()["rows_checked"] > 0
    assert overview.json()["mean_changeover_minutes"] > 0
