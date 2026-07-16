#!/usr/bin/env python3
"""Build the local synthetic-only DuckDB analytical warehouse."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from quality_observability.warehouse import build_warehouse


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-path",
        type=Path,
        default=Path("output/warehouse/quality_observability.duckdb"),
        help="Local DuckDB file to create or replace.",
    )
    parser.add_argument("--seed", type=int, default=20260716)
    parser.add_argument("--run-count", type=int, default=30)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    result = build_warehouse(args.output_path, seed=args.seed, run_count=args.run_count)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
