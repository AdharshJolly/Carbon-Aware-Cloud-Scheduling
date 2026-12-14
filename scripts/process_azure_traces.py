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

    Place vmtable.csv.gz (headerless release file) or vmtable_*.parquet files into:
    data/raw/azure_vm_traces/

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
        help="Directory containing vmtable*.csv.gz or vmtable_*.parquet",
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
    parser.add_argument(
        "--window-days",
        type=float,
        default=14.0,
        help="Keep VMs created in the first N days of the 30-day trace (default 14)",
    )
    parser.add_argument(
        "--unknown-delay-tolerant",
        choices=["yes", "no"],
        default="no",
        help='Treat VMs with category "Unknown" (~91%% of the trace) as deferrable (default no)',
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

    from carbon_aware_scheduling.data.azure_loader import read_azure_vmtable_csv

    csv_files = sorted(input_dir.glob("*vmtable*.csv.gz")) + sorted(input_dir.glob("*vmtable*.csv"))
    parquet_files = sorted(input_dir.glob("vmtable_*.parquet")) or sorted(
        input_dir.glob("*.parquet")
    )
    if csv_files:
        logger.info("Reading %s (this takes about a minute)", csv_files[0].name)
        combined_df = read_azure_vmtable_csv(csv_files[0])
    elif parquet_files:
        combined_df = pd.concat(
            [pd.read_parquet(pf, engine="pyarrow") for pf in parquet_files], ignore_index=True
        )
    else:
        logger.error("No vmtable CSV(.gz) or Parquet files found in %s", input_dir)
        return 1
    logger.info("Loaded %d VM rows", len(combined_df))

    tasks = normalize_azure_vmtable(
        combined_df,
        max_tasks=args.max_tasks,
        seed=args.seed,
        deadline_slack_min_seconds=args.deadline_slack_min,
        deadline_slack_max_seconds=args.deadline_slack_max,
        window_start_seconds=0.0,
        window_end_seconds=args.window_days * 86400.0,
        unknown_delay_tolerant=args.unknown_delay_tolerant == "yes",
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
