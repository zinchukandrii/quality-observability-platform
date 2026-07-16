import json
import subprocess
import sys
from pathlib import Path

import duckdb

from quality_observability.warehouse import WAREHOUSE_TABLES, build_warehouse


def test_build_warehouse_materialises_testable_synthetic_star_schema(tmp_path: Path):
    warehouse_path = tmp_path / "quality.duckdb"

    result = build_warehouse(warehouse_path, seed=42, run_count=3)

    assert warehouse_path.exists()
    assert result["data_classification"] == "synthetic-only"
    assert result["synthetic_data"] is True
    assert result["warehouse_engine"] == "DuckDB"
    assert result["tables"]["dim_runs"] == 3
    assert result["tables"]["dim_batches"] == 6
    assert result["tables"]["fct_quality_events"] == 6
    assert result["tables"]["fct_aoi_signals"] == 6
    assert result["tables"]["data_quality_checks"] == 5
    assert all(check["status"] == "PASS" for check in result["checks"])

    connection = duckdb.connect(str(warehouse_path), read_only=True)
    try:
        tables = {
            row[0]
            for row in connection.execute("SHOW TABLES").fetchall()
            if not row[0].startswith("stg_")
        }
        assert set(WAREHOUSE_TABLES) == tables
        assert connection.execute("SELECT count(*) FROM mart_run_quality").fetchone()[0] == 3
        assert connection.execute(
            "SELECT count(*) FROM mart_run_quality WHERE yield_rate < 0 OR yield_rate > 1"
        ).fetchone()[0] == 0
        assert connection.execute(
            "SELECT count(*) FROM data_quality_checks WHERE status != 'PASS'"
        ).fetchone()[0] == 0
    finally:
        connection.close()

    manifest = json.loads(warehouse_path.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert manifest["seed"] == 42
    assert manifest["tables"]["mart_run_quality"] == 3


def test_warehouse_cli_writes_duckdb_and_manifest(tmp_path: Path):
    warehouse_path = tmp_path / "cli-quality.duckdb"

    completed = subprocess.run(
        [
            sys.executable,
            "scripts/build_duckdb_warehouse.py",
            "--output-path",
            str(warehouse_path),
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
    assert warehouse_path.exists()
    assert warehouse_path.with_suffix(".manifest.json").exists()
