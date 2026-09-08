#!/usr/bin/env python3
"""Process Azure Public Dataset VM Traces v2 Parquet files into a normalized workload.

Usage:
    uv run python scripts/process_azure_traces.py \
        --input data/raw/azure_vm_traces/ \
        --output data/processed/azure_workload.parquet \
        --max-tasks 1000

PREREQUISITES:
    Download Azure Public Dataset VM Traces v2 from:
    https://github.com/Azure/AzurePublicDataset/releases

    Place vmtable_*.parquet files into:  data/raw/azure_vm_traces/

IMPORTANT LIMITATIONS (reproduced from azure_loader.py):
    - NO GEOGRAPHIC METADATA: Region mapping to GB is an experimental assumption.
    - NO SLA DEADLINES: Deadlines are SYNTHETICALLY generated and tagged.
    - NO IDLE POWER TELEMETRY: Power estimated via linear model.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Process Azure VM trace files")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/raw/azure_vm_traces"),
        help="Directory containing vmtable_*.parquet files",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/processed/azure_workload.parquet"),
        help="Output normalized Parquet file",
    )
    parser.add_argument("--max-tasks", type=int, default=1000, help="Max tasks to extract")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for sampling")
    parser.add_argument(
        "--deadline-slack-min", type=float, default=1800.0, help="Min synthetic deadline slack (s)"
    )
    parser.add_argument(
        "--deadline-slack-max", type=float, default=21600.0, help="Max synthetic deadline slack (s)"
    )
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args()

    import logging

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )
    logger = logging.getLogger("process_azure")

    import pandas as pd

    from carbon_aware_scheduling.data.azure_loader import normalize_azure_vmtable

    input_dir = Path(args.input)
    if not input_dir.exists():
        logger.error("Input directory not found: %s", input_dir)
        logger.error(
            "Download Azure VM Traces v2 from: https://github.com/Azure/AzurePublicDataset/releases"
        )
        return 1

    parquet_files = sorted(input_dir.glob("vmtable_*.parquet"))
    if not parquet_files:
        parquet_files = sorted(input_dir.glob("*.parquet"))
    if not parquet_files:
        logger.error("No .parquet files found in %s", input_dir)
        return 1

    logger.info("Found %d Parquet files in %s", len(parquet_files), input_dir)

    # Load and concatenate files (up to max_tasks)
    all_dfs = []
    total_rows = 0
    for pf in parquet_files:
        logger.info("Loading: %s", pf.name)
        df = pd.read_parquet(pf, engine="pyarrow")
        all_dfs.append(df)
        total_rows += len(df)
        if args.max_tasks and total_rows >= args.max_tasks * 3:
            logger.info("Loaded enough rows (%d), stopping early", total_rows)
            break

    combined_df = pd.concat(all_dfs, ignore_index=True)
    logger.info("Combined: %d rows from %d files", len(combined_df), len(all_dfs))

    tasks = normalize_azure_vmtable(
        combined_df,
        max_tasks=args.max_tasks,
        seed=args.seed,
        deadline_slack_min_seconds=args.deadline_slack_min,
        deadline_slack_max_seconds=args.deadline_slack_max,
    )
    logger.info("Normalized %d tasks", len(tasks))

    # Serialize tasks to parquet for downstream use
    rows = []
    for t in tasks:
        rows.append(
            {
                "id": t.id,
                "arrival_time": t.arrival_time,
                "duration": t.duration,
                "cpu_request": t.cpu_request,
                "memory_request": t.memory_request,
                "deadline": t.deadline,
                "deadline_source": "SYNTHETIC",  # CRITICAL: must always be labelled
                "delay_tolerance": t.delay_tolerance,
                "priority": t.priority,
                "region_constraints": ",".join(t.region_constraints),
            }
        )

    output_df = pd.DataFrame(rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    output_df.to_parquet(args.output, index=False, engine="pyarrow")
    logger.info("Saved processed workload to: %s", args.output)

    print("\nSummary:")
    print(f"  Tasks extracted:      {len(tasks)}")
    print(f"  Delay-tolerant:       {sum(t.delay_tolerance for t in tasks)}")
    print(f"  Delay-intolerant:     {sum(not t.delay_tolerance for t in tasks)}")
    print("  Deadline source:      SYNTHETIC (not from Azure dataset)")
    print("  Region assumption:    GB (experimental - Azure v2 has no geo metadata)")
    print(f"  Output:               {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
