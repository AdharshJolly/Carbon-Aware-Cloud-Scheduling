"""Write a deterministic SYNTHETIC usage export for trying the advisor (not real usage data).

Usage: uv run python scripts/make_sample_usage.py --output data/synthetic/sample_usage.csv
"""

import argparse
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=150)
    parser.add_argument("--start", default="2026-11-01T00:00:00Z")
    parser.add_argument("--days", type=int, default=14)
    args = parser.parse_args()
    rng = np.random.default_rng(42)
    t0 = datetime.fromisoformat(args.start.replace("Z", "+00:00")).astimezone(UTC)
    offsets = np.sort(rng.uniform(0, (args.days - 1) * 86400, args.jobs))
    rows = []
    for i, off in enumerate(offsets):
        batch = rng.random() < 0.6  # batch jobs may wait; others may not
        rows.append(
            {
                "job_id": f"job-{i:04d}",
                "start_utc": (t0 + timedelta(seconds=float(off))).isoformat(),
                "duration_hours": round(float(rng.uniform(0.5, 6.0)), 2),
                "vcpus": int(rng.choice([2, 4, 8, 16])),
                "flex_hours": 24.0 if batch else 0.0,
            }
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(args.output, index=False)
    print(f"wrote {len(rows)} synthetic jobs to {args.output}")


if __name__ == "__main__":
    main()
