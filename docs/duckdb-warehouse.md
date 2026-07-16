# DuckDB analytical warehouse — Synthetic Quality Observability

> **Synthetic-only portfolio demonstrator.** This warehouse is local, reproducible and contains generated records only. It is not a production warehouse and it does not connect to employer, customer, MES or manufacturing systems.

## Purpose

The FastAPI app demonstrates validation and observability. This adjacent DuckDB layer demonstrates the analytical step between validated source records and consumption in BI tooling:

```text
Deterministic synthetic source tables
→ local DuckDB staging tables
→ dimensions and facts
→ mart_run_quality
→ tested data-quality checks
→ Power BI-ready CSV export / local SQL analysis
```

## Build it

From the repository root:

```bash
.venv/bin/python scripts/build_duckdb_warehouse.py \
  --output-path output/warehouse/quality_observability.duckdb \
  --seed 20260716 \
  --run-count 30
```

The command writes two intentionally Git-ignored local artifacts:

```text
output/warehouse/quality_observability.duckdb
output/warehouse/quality_observability.manifest.json
```

The manifest records the seed, row counts, synthetic-only classification and actual check outcomes.

## Model

| Layer | Table | Purpose |
|---|---|---|
| Dimension | `dim_runs` | Run, line, product, planned/actual units and timing attributes. |
| Dimension | `dim_batches` | Traceable batches tied to a run. |
| Fact | `fct_quality_events` | Inspection result, severity and out-of-range signals, enriched with `run_id`. |
| Fact | `fct_defects` | Defect quantities tied to their inspection event and run. |
| Fact | `fct_aoi_signals` | AOI-like anomaly and confidence signals tied to a run. |
| Mart | `mart_run_quality` | One row per run for yield, inspection, defect, AOI and range metrics. |
| Quality | `data_quality_checks` | Executed integrity outcomes, not hard-coded labels. |

Staging tables are retained inside the local `.duckdb` file to make lineage inspectable.

## Data-quality checks

The builder executes and stores these checks:

1. a run exists;
2. quality events have a derived run;
3. defects have an event;
4. AOI-like signals have a derived run;
5. yield remains bounded from 0 to 1.

A check reports `PASS` only when its executed failed-row count is zero.

## Example queries

```sql
SELECT line_id, round(avg(yield_rate) * 100, 2) AS mean_yield_pct
FROM mart_run_quality
GROUP BY line_id
ORDER BY mean_yield_pct;

SELECT defect_type, sum(quantity) AS defect_quantity
FROM fct_defects
GROUP BY defect_type
ORDER BY defect_quantity DESC;

SELECT check_name, failed_rows, status
FROM data_quality_checks
ORDER BY check_name;
```

## Relation to Power BI

The DuckDB warehouse and `scripts/export_power_bi_dataset.py` use the same deterministic synthetic generator, seed convention and source semantics. The existing Power BI export intentionally stays CSV-based so a reviewer can import the raw relational model directly. A `.pbix` remains **MANUAL_CHECK** until it is created and visually opened in Power BI Desktop.
