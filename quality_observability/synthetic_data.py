"""Deterministic generator for clearly labelled synthetic manufacturing data."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from random import Random
from typing import Any

LINES = ("LINE-A", "LINE-B", "LINE-C")
STATIONS = ("AOI-01", "AOI-02", "AOI-03")
DEFECT_TYPES = ("alignment", "void", "surface_mark", "missing_component")
BASELINE = datetime(2026, 1, 1, 6, 0, tzinfo=timezone.utc)


def generate_dataset(*, seed: int, run_count: int) -> dict[str, list[dict[str, Any]]]:
    """Return deterministic, synthetic and referentially consistent demo data.

    The function never ingests or infers real manufacturing data. ``seed`` makes
    public demos and test fixtures reproducible.
    """
    if run_count < 1:
        raise ValueError("run_count must be at least 1")

    rng = Random(seed)
    runs: list[dict[str, Any]] = []
    batches: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    defects: list[dict[str, Any]] = []
    aoi_signals: list[dict[str, Any]] = []

    batch_sequence = 1
    event_sequence = 1
    defect_sequence = 1
    signal_sequence = 1
    for run_sequence in range(1, run_count + 1):
        planned = rng.randrange(900, 1501)
        actual = rng.randrange(int(planned * 0.78), planned + 1)
        run_id = f"RUN-2026-{run_sequence:04d}"
        runs.append(
            {
                "run_id": run_id,
                "line_id": LINES[(run_sequence - 1) % len(LINES)],
                "product_code": f"SYN-PROD-{(run_sequence - 1) % 4 + 1:02d}",
                "started_at": (BASELINE + timedelta(hours=(run_sequence - 1) * 8)).isoformat(),
                "planned_units": planned,
                "actual_units": actual,
                "target_cycle_seconds": rng.randrange(34, 61),
                "changeover_minutes": rng.randrange(12, 61),
            }
        )

        for _ in range(2):
            batch_id = f"BATCH-{batch_sequence:05d}"
            trace_id = f"TRACE-2026-{batch_sequence:06d}"
            is_hold = rng.random() < 0.12
            failed = is_hold or rng.random() < 0.15
            defect_type = rng.choice(DEFECT_TYPES) if failed else None
            severity = rng.randrange(1, 6) if failed else 0
            anomaly_score = round(rng.uniform(0.72, 0.99) if failed else rng.uniform(0.02, 0.65), 3)
            aoi_flag = anomaly_score >= 0.75
            batches.append(
                {
                    "batch_id": batch_id,
                    "run_id": run_id,
                    "trace_id": trace_id,
                    "temperature_c": round(rng.uniform(18.0, 74.0), 2),
                    "quality_status": "HOLD" if is_hold else "PASS",
                    "aoi_flag": aoi_flag,
                }
            )

            event_id = f"QE-{event_sequence:06d}"
            events.append(
                {
                    "event_id": event_id,
                    "batch_id": batch_id,
                    "trace_id": trace_id,
                    "inspection_result": "FAIL" if failed else "PASS",
                    "defect_type": defect_type,
                    "severity": severity,
                    "out_of_range_flag": is_hold or rng.random() < 0.05,
                }
            )
            aoi_signals.append(
                {
                    "signal_id": f"AOI-{signal_sequence:06d}",
                    "batch_id": batch_id,
                    "trace_id": trace_id,
                    "station_id": STATIONS[(batch_sequence - 1) % len(STATIONS)],
                    "anomaly_score": anomaly_score,
                    "detection_confidence": round(rng.uniform(0.80, 0.99), 3),
                    "flagged": aoi_flag,
                }
            )
            if failed:
                defects.append(
                    {
                        "defect_id": f"DEF-{defect_sequence:06d}",
                        "event_id": event_id,
                        "station_id": STATIONS[(batch_sequence - 1) % len(STATIONS)],
                        "defect_type": defect_type,
                        "severity": severity,
                        "quantity": rng.randrange(1, 4),
                    }
                )
                defect_sequence += 1
            batch_sequence += 1
            event_sequence += 1
            signal_sequence += 1

    return {
        "production_runs": runs,
        "batches": batches,
        "quality_events": events,
        "defects": defects,
        "aoi_signals": aoi_signals,
    }
