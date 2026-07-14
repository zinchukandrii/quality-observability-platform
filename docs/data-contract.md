# Synthetic data contract v1

All records are generated data. IDs and values have no relationship to a company, product or production line.

## `production_runs`

| Field | Type | Rule |
|---|---|---|
| `run_id` | string | unique, `RUN-YYYY-NNNN` |
| `line_id` | string | one of `LINE-A`, `LINE-B`, `LINE-C` |
| `started_at` | ISO-8601 UTC string | non-empty |
| `planned_units` | integer | > 0 |
| `actual_units` | integer | 0 <= actual <= planned |
| `changeover_minutes` | integer | >= 0 |

## `batches`

| Field | Type | Rule |
|---|---|---|
| `batch_id` | string | unique, `BATCH-NNNNN` |
| `run_id` | string | exists in `production_runs.run_id` |
| `temperature_c` | float | 15.0 <= value <= 80.0 |
| `quality_status` | string | `PASS` or `HOLD` |

## `quality_events`

| Field | Type | Rule |
|---|---|---|
| `event_id` | string | unique, `QE-NNNNNN` |
| `batch_id` | string | exists in `batches.batch_id` |
| `inspection_result` | string | `PASS` or `FAIL` |
| `defect_type` | string/null | null for PASS; defined for FAIL |
| `severity` | integer | 0 for PASS; 1..5 for FAIL |

## Generator invariant

The same seed and configuration must return byte-for-byte equivalent Python values. Every foreign-key reference must resolve.
