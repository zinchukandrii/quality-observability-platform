"""Deterministic generator for clearly labelled synthetic manufacturing data."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from random import Random
from typing import Any

LINES = ("LINE-A", "LINE-B", "LINE-C")
DEFECT_TYPES = ("alignment", "void", "surface_mark", "missing_component")
BASELINE = datetime(2026, 1, 1, 6, 0, tzinfo=timezone.utc)


def generate_dataset(*, seed: int, run_count: int) -> dict[str, list[dict[str, Any]]]:
    """Return deterministic, synthetic and referentially consistent demo data.

    The function must never ingest or infer real manufacturing data.  `seed` makes
    local demos and test fixtures reproducible.
    """
    if run_count < 1:
        raise ValueError("run_count must be at least 1")

    rng = Random(seed)
    runs: list[dict[str, Any]] = []
    batches: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []

    batch_sequence = 1
    event_sequence = 1
    for run_sequence in range(1, run_count + 1):
        planned = rng.randrange(900, 1501)
        actual = rng.randrange(int(planned * 0.78), planned + 1)
        run_id = f"RUN-2026-{run_sequence:04d}"
        runs.append(
            {
                "run_id": run_id,
                "line_id": LINES[(run_sequence - 1) % len(LINES)],
                "started_at": (BASELINE + timedelta(hours=(run_sequence - 1) * 8)).isoformat(),
                "planned_units": planned,
                "actual_units": actual,
                "changeover_minutes": rng.randrange(12, 61),
            }
        )

        for _ in range(2):
            batch_id = f"BATCH-{batch_sequence:05d}"
            is_hold = rng.random() < 0.12
            batches.append(
                {
                    "batch_id": batch_id,
                    "run_id": run_id,
                    "temperature_c": round(rng.uniform(18.0, 74.0), 2),
                    "quality_status": "HOLD" if is_hold else "PASS",
                }
            )

            failed = is_hold or rng.random() < 0.15
            events.append(
                {
                    "event_id": f"QE-{event_sequence:06d}",
                    "batch_id": batch_id,
                    "inspection_result": "FAIL" if failed else "PASS",
                    "defect_type": rng.choice(DEFECT_TYPES) if failed else None,
                    "severity": rng.randrange(1, 6) if failed else 0,
                }
            )
            batch_sequence += 1
            event_sequence += 1

    return {
        "production_runs": runs,
        "batches": batches,
        "quality_events": events,
    }
