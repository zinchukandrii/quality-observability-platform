# Synthetic data contract v1

All records are deterministic synthetic fixtures. IDs, product codes, stations, timestamps, quantities and process values have **no relationship** to an employer, customer, product, plant or production line.

## Collections

| Collection | Purpose | Referential links |
|---|---|---|
| `production_runs` | Synthetic run-level plan, output, cycle and changeover context | Parent for `batches` |
| `batches` | Synthetic traceable batch/process state | References `production_runs` |
| `quality_events` | Inspection result and out-of-range flag | References `batches` by batch and trace ID |
| `defects` | Defect quantity and AOI-like station context | References a `FAIL` quality event |
| `aoi_signals` | Synthetic AOI-like anomaly/confidence signal | References `batches` by batch and trace ID |

## `production_runs`

| Field | Type | Rule |
|---|---|---|
| `run_id` | string | unique, `RUN-2026-NNNN` |
| `line_id` | string | one of `LINE-A`, `LINE-B`, `LINE-C`; synthetic label only |
| `product_code` | string | synthetic-only `SYN-PROD-NN` |
| `started_at` | ISO-8601 UTC string | non-empty synthetic timestamp |
| `planned_units` | integer | `> 0` |
| `actual_units` | integer | `0 <= actual <= planned` |
| `target_cycle_seconds` | integer | `> 0` |
| `changeover_minutes` | integer | `>= 0` |

## `batches`

| Field | Type | Rule |
|---|---|---|
| `batch_id` | string | unique, `BATCH-NNNNN` |
| `run_id` | string | exists in `production_runs.run_id` |
| `trace_id` | string | non-empty synthetic trace key |
| `temperature_c` | float | `15.0 <= value <= 80.0` |
| `quality_status` | string | `PASS` or `HOLD` |
| `aoi_flag` | boolean | synthetic aggregate AOI flag |

## `quality_events`

| Field | Type | Rule |
|---|---|---|
| `event_id` | string | unique, `QE-NNNNNN` |
| `batch_id` | string | exists in `batches.batch_id` |
| `trace_id` | string | must equal the referenced batch trace ID |
| `inspection_result` | string | `PASS` or `FAIL` |
| `defect_type` | string/null | null for `PASS`; defined for `FAIL` |
| `severity` | integer | `0` for `PASS`; `1..5` for `FAIL` |
| `out_of_range_flag` | boolean | synthetic process-limit indicator |

## `defects`

| Field | Type | Rule |
|---|---|---|
| `defect_id` | string | unique, `DEF-NNNNNN` |
| `event_id` | string | exists in `quality_events.event_id` and must reference `FAIL` |
| `station_id` | string | synthetic AOI station: `AOI-01`, `AOI-02` or `AOI-03` |
| `defect_type` | string | equals the referenced event defect type |
| `severity` | integer | equals the referenced event severity, `1..5` |
| `quantity` | integer | `>= 1` |

## `aoi_signals`

| Field | Type | Rule |
|---|---|---|
| `signal_id` | string | unique, `AOI-NNNNNN` |
| `batch_id` | string | exists in `batches.batch_id` |
| `trace_id` | string | must equal the referenced batch trace ID |
| `station_id` | string | `AOI-01`, `AOI-02` or `AOI-03` only |
| `anomaly_score` | float | `0.0..1.0` |
| `detection_confidence` | float | `0.0..1.0` |
| `flagged` | boolean | true exactly when `anomaly_score >= 0.75` |

## Validation and drift invariants

1. Every collection must be present as a list and every identifier is unique per collection.
2. Every foreign key and trace relation must resolve.
3. Every `FAIL` event needs at least one matching `defects` record; a defect cannot point to a `PASS` event.
4. Schema/range/relationship failures are report `errors` and fail closed.
5. Temperature-mean and inspection failure-rate changes against an optional synthetic baseline are report `warnings`, not structural failures.
6. `drift_score` is the maximum normalised drift dimension, so `>= 1.0` means at least one configured threshold was exceeded.

## Generator invariant

The same `seed` and `run_count` return byte-for-byte equivalent Python values. The generator never reads external files, APIs or real manufacturing data.
