#!/usr/bin/env python3
"""Create a reproducible, synthetic-only Power BI CSV import package."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from quality_observability.power_bi_export import export_power_bi_dataset


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("output/power-bi"),
        help="Directory for generated CSV files and manifest.",
    )
    parser.add_argument("--seed", type=int, default=20260714)
    parser.add_argument("--run-count", type=int, default=30)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    result = export_power_bi_dataset(
        args.output_dir, seed=args.seed, run_count=args.run_count
    )
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
