"""DuckDB warehouse builder for deterministic, synthetic-only quality data.

This local analytical layer is intentionally a portfolio demonstrator: it derives
relational stage, dimension, fact and mart tables from generated synthetic data.
It never connects to employer, customer or production systems.
"""

from __future__ import annotations

import csv
import json
import tempfile
from pathlib import Path
from typing import Any

import duckdb

from quality_observability.power_bi_export import TABLE_FIELDS
from quality_observability.synthetic_data import generate_dataset


RAW_TABLES = tuple(TABLE_FIELDS)
WAREHOUSE_TABLES = (
    "dim_runs",
    "dim_batches",
    "fct_quality_events",
    "fct_defects",
    "fct_aoi_signals",
    "mart_run_quality",
    "data_quality_checks",
)


def _write_source_csv(path: Path, *, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def _scalar(connection: duckdb.DuckDBPyConnection, query: str) -> int:
    value = connection.execute(query).fetchone()
    assert value is not None
    return int(value[0])


def _check(connection: duckdb.DuckDBPyConnection, name: str, query: str) -> dict[str, Any]:
    failed_rows = _scalar(connection, query)
    return {
        "check_name": name,
        "failed_rows": failed_rows,
        "status": "PASS" if failed_rows == 0 else "FAIL",
    }


def build_warehouse(output_path: Path, *, seed: int, run_count: int) -> dict[str, Any]:
    """Build a testable local DuckDB warehouse and return its provenance manifest."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    dataset = generate_dataset(seed=seed, run_count=run_count)

    with tempfile.TemporaryDirectory(prefix="qop-synthetic-") as temporary_dir:
        source_dir = Path(temporary_dir)
        for table_name in RAW_TABLES:
            _write_source_csv(
                source_dir / f"{table_name}.csv",
                fieldnames=TABLE_FIELDS[table_name],
                rows=dataset[table_name],
            )

        connection = duckdb.connect(str(output_path))
        try:
            for table_name in RAW_TABLES:
                source_file = (source_dir / f"{table_name}.csv").as_posix()
                connection.execute(
                    f"CREATE OR REPLACE TABLE stg_{table_name} AS "
                    "SELECT * FROM read_csv_auto(?, header=true)",
                    [source_file],
                )

            connection.execute(
                """
                CREATE OR REPLACE TABLE dim_runs AS
                SELECT
                    run_id,
                    line_id,
                    product_code,
                    CAST(started_at AS TIMESTAMPTZ) AS started_at,
                    planned_units,
                    actual_units,
                    target_cycle_seconds,
                    changeover_minutes
                FROM stg_production_runs
                """
            )
            connection.execute(
                """
                CREATE OR REPLACE TABLE dim_batches AS
                SELECT batch_id, run_id, trace_id, temperature_c, quality_status, aoi_flag
                FROM stg_batches
                """
            )
            connection.execute(
                """
                CREATE OR REPLACE TABLE fct_quality_events AS
                SELECT
                    event.event_id,
                    event.batch_id,
                    batch.run_id,
                    event.trace_id,
                    event.inspection_result,
                    event.defect_type,
                    event.severity,
                    event.out_of_range_flag
                FROM stg_quality_events AS event
                INNER JOIN dim_batches AS batch USING (batch_id)
                """
            )
            connection.execute(
                """
                CREATE OR REPLACE TABLE fct_defects AS
                SELECT
                    defect.defect_id,
                    defect.event_id,
                    event.run_id,
                    defect.station_id,
                    defect.defect_type,
                    defect.severity,
                    defect.quantity
                FROM stg_defects AS defect
                INNER JOIN fct_quality_events AS event USING (event_id)
                """
            )
            connection.execute(
                """
                CREATE OR REPLACE TABLE fct_aoi_signals AS
                SELECT
                    signal.signal_id,
                    signal.batch_id,
                    batch.run_id,
                    signal.trace_id,
                    signal.station_id,
                    signal.anomaly_score,
                    signal.detection_confidence,
                    signal.flagged
                FROM stg_aoi_signals AS signal
                INNER JOIN dim_batches AS batch USING (batch_id)
                """
            )
            connection.execute(
                """
                CREATE OR REPLACE TABLE mart_run_quality AS
                WITH event_metrics AS (
                    SELECT
                        run_id,
                        count(*) AS inspection_count,
                        count(*) FILTER (WHERE inspection_result = 'FAIL') AS inspection_fail_count,
                        count(*) FILTER (WHERE out_of_range_flag) AS out_of_range_event_count
                    FROM fct_quality_events
                    GROUP BY run_id
                ), defect_metrics AS (
                    SELECT run_id, coalesce(sum(quantity), 0) AS defect_quantity
                    FROM fct_defects
                    GROUP BY run_id
                ), aoi_metrics AS (
                    SELECT run_id, count(*) FILTER (WHERE flagged) AS aoi_flagged_signal_count
                    FROM fct_aoi_signals
                    GROUP BY run_id
                )
                SELECT
                    run.run_id,
                    run.started_at,
                    run.line_id,
                    run.product_code,
                    run.planned_units,
                    run.actual_units,
                    round(run.actual_units::DOUBLE / run.planned_units, 4) AS yield_rate,
                    run.changeover_minutes,
                    coalesce(event.inspection_count, 0) AS inspection_count,
                    coalesce(event.inspection_fail_count, 0) AS inspection_fail_count,
                    coalesce(defect.defect_quantity, 0) AS defect_quantity,
                    coalesce(aoi.aoi_flagged_signal_count, 0) AS aoi_flagged_signal_count,
                    coalesce(event.out_of_range_event_count, 0) AS out_of_range_event_count
                FROM dim_runs AS run
                LEFT JOIN event_metrics AS event USING (run_id)
                LEFT JOIN defect_metrics AS defect USING (run_id)
                LEFT JOIN aoi_metrics AS aoi USING (run_id)
                """
            )

            checks = [
                _check(connection, "runs_present", "SELECT count(*) = 0 FROM dim_runs"),
                _check(
                    connection,
                    "events_have_runs",
                    "SELECT count(*) FROM fct_quality_events WHERE run_id IS NULL",
                ),
                _check(
                    connection,
                    "defects_have_events",
                    "SELECT count(*) FROM fct_defects WHERE event_id IS NULL",
                ),
                _check(
                    connection,
                    "aoi_signals_have_runs",
                    "SELECT count(*) FROM fct_aoi_signals WHERE run_id IS NULL",
                ),
                _check(
                    connection,
                    "yield_is_bounded",
                    "SELECT count(*) FROM mart_run_quality WHERE yield_rate < 0 OR yield_rate > 1",
                ),
            ]
            connection.execute("DROP TABLE IF EXISTS data_quality_checks")
            connection.execute(
                "CREATE TABLE data_quality_checks (check_name VARCHAR, failed_rows BIGINT, status VARCHAR)"
            )
            connection.executemany(
                "INSERT INTO data_quality_checks VALUES (?, ?, ?)",
                [(item["check_name"], item["failed_rows"], item["status"]) for item in checks],
            )
            table_counts = {
                table_name: _scalar(connection, f"SELECT count(*) FROM {table_name}")
                for table_name in WAREHOUSE_TABLES
            }
        finally:
            connection.close()

    manifest = {
        "data_classification": "synthetic-only",
        "synthetic_data": True,
        "warehouse_engine": "DuckDB",
        "seed": seed,
        "run_count": run_count,
        "warehouse_path": str(output_path),
        "tables": table_counts,
        "checks": checks,
    }
    manifest_path = output_path.with_suffix(".manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest
