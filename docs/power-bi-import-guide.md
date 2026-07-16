# Power BI import guide — Synthetic Quality Observability Platform

> **Synthetic data — demonstrator only.** The generated CSV package contains no employer, customer, product, line, or real production parameters.

## 1. Generate a reproducible import package

From the repository root:

```bash
.venv/bin/python scripts/export_power_bi_dataset.py \
  --output-dir output/power-bi \
  --seed 20260716 \
  --run-count 30
```

The command emits only generated local artifacts, which are intentionally Git-ignored:

```text
production_runs.csv
batches.csv
quality_events.csv
defects.csv
aoi_signals.csv
run_quality_summary.csv
power_bi_manifest.json
```

Read `power_bi_manifest.json` before import. It records the seed, counts, relationships and the `synthetic-only` classification.

## 2. Import into Power BI Desktop

1. Open **Get data → Text/CSV** and import all six `.csv` files.
2. Confirm types:
   - IDs and labels → Text;
   - `started_at` → Date/Time/Timezone-aware transformation as needed;
   - quantities/counts → Whole number;
   - `yield_rate`, `anomaly_score`, `detection_confidence` → Decimal number;
   - boolean flags → True/False.
3. Add this report subtitle on every page:

   ```text
   SYNTHETIC DATA — PORTFOLIO DEMONSTRATOR ONLY
   ```

## 3. Create the model relationships

Use one-to-many, single-direction relationships from the left side:

| From | To | Cardinality |
|---|---|---|
| `production_runs[run_id]` | `batches[run_id]` | 1 → * |
| `batches[batch_id]` | `quality_events[batch_id]` | 1 → * |
| `quality_events[event_id]` | `defects[event_id]` | 1 → * |
| `batches[batch_id]` | `aoi_signals[batch_id]` | 1 → * |
| `production_runs[run_id]` | `run_quality_summary[run_id]` | 1 → 1 |

`run_quality_summary` is a denormalised executive table. Use it for high-level yield/changeover cards and trends; use the raw tables for traceability and drill-through.

## 4. Measures

Create these DAX measures:

```DAX
Total Planned Units = SUM(run_quality_summary[planned_units])

Total Actual Units = SUM(run_quality_summary[actual_units])

Yield Rate = DIVIDE([Total Actual Units], [Total Planned Units])

Defect Quantity = SUM(defects[quantity])

Inspection Count = COUNTROWS(quality_events)

Failed Inspections =
CALCULATE(
    COUNTROWS(quality_events),
    quality_events[inspection_result] = "FAIL"
)

Defect Rate = DIVIDE([Failed Inspections], [Inspection Count])

AOI Flagged Signals =
CALCULATE(
    COUNTROWS(aoi_signals),
    aoi_signals[flagged] = TRUE()
)

Out-of-Range Events =
CALCULATE(
    COUNTROWS(quality_events),
    quality_events[out_of_range_flag] = TRUE()
)

Mean Changeover Minutes = AVERAGE(run_quality_summary[changeover_minutes])
```

Format `Yield Rate` and `Defect Rate` as percentages.

## 5. Four report pages

| Page | Purpose | Visuals |
|---|---|---|
| Executive Overview | Fast operational health read | KPI cards: yield, defect rate, defect quantity, active AOI flags; trend by `started_at` |
| Quality Analysis | Prioritise quality loss | Pareto: `defects[defect_type]` by `[Defect Quantity]`; matrix by line/product; drill-through to run |
| Process Drift & Changeovers | Show explainable risk signals | line chart: yield/changeover by date; bar: out-of-range by line; table: flagged AOI signals |
| Data Trust | Make provenance visible | `power_bi_manifest.json` details as a text box; record counts; synthetic-only disclaimer; relationship diagram screenshot |

## Scope boundary

This package is **Power-BI-ready**, not a `.pbix` file. Power BI Desktop was not present on the current Windows host during verification, so a manually created and visually checked `.pbix` remains a separate final artifact. Do not claim that a Power BI report exists until it has been created and opened in Power BI Desktop.
