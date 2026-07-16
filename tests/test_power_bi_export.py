import csv
import json
import subprocess
import sys
from pathlib import Path

from quality_observability.power_bi_export import export_power_bi_dataset


def test_export_writes_relational_power_bi_tables_and_synthetic_manifest(tmp_path: Path):
    result = export_power_bi_dataset(tmp_path, seed=42, run_count=3)

    assert result["data_classification"] == "synthetic-only"
    assert result["seed"] == 42
    assert result["run_count"] == 3
    assert result["files"] == [
        "aoi_signals.csv",
        "batches.csv",
        "defects.csv",
        "power_bi_manifest.json",
        "production_runs.csv",
        "quality_events.csv",
        "run_quality_summary.csv",
    ]

    manifest = json.loads((tmp_path / "power_bi_manifest.json").read_text(encoding="utf-8"))
    assert manifest["synthetic_data"] is True
    assert manifest["data_classification"] == "synthetic-only"
    assert manifest["relationships"] == [
        {"from": "production_runs.run_id", "to": "batches.run_id"},
        {"from": "batches.batch_id", "to": "quality_events.batch_id"},
        {"from": "quality_events.event_id", "to": "defects.event_id"},
        {"from": "batches.batch_id", "to": "aoi_signals.batch_id"},
        {"from": "production_runs.run_id", "to": "run_quality_summary.run_id"},
    ]
    assert manifest["row_counts"]["production_runs"] == 3
    assert manifest["row_counts"]["batches"] == 6

    with (tmp_path / "run_quality_summary.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 3
    assert set(rows[0]) == {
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
    }
    assert all(0.0 <= float(row["yield_rate"]) <= 1.0 for row in rows)


def test_cli_exports_power_bi_package(tmp_path: Path):
    output_dir = tmp_path / "power-bi"

    completed = subprocess.run(
        [
            sys.executable,
            "scripts/export_power_bi_dataset.py",
            "--output-dir",
            str(output_dir),
            "--seed",
            "7",
            "--run-count",
            "2",
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    result = json.loads(completed.stdout)
    assert result["seed"] == 7
    assert (output_dir / "power_bi_manifest.json").exists()
