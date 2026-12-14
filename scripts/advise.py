"""Carbon advisor: replay a usage export under carbon-aware policies and report savings.

Carbon data: pass --carbon-file (Parquet from fetch_grid_carbon.py) or omit it to fetch the
zone's data live for the usage window (GB, FR, DK1, DK2).

Usage:
  uv run python scripts/advise.py --usage data/synthetic/sample_usage.csv --provider aws \
      --zone GB --carbon-file data/processed/neso_carbon.parquet
"""

import argparse
from datetime import timedelta
from pathlib import Path

from carbon_aware_scheduling.advisor import load_usage_csv, run_advisor
from carbon_aware_scheduling.data.grid_adapters import fetch_zone_range
from carbon_aware_scheduling.data.neso_loader import load_neso_parquet, neso_df_to_carbon_trace


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--usage", type=Path, required=True)
    p.add_argument("--provider", default="aws", choices=["aws", "gcp", "azure"])
    p.add_argument("--zone", default="GB", choices=["GB", "FR", "DK1", "DK2"])
    p.add_argument("--carbon-file", type=Path)
    p.add_argument("--default-flex-hours", type=float, default=0.0)
    p.add_argument("--node-vcpus", type=int, default=32)
    p.add_argument("--headroom", type=float, default=1.25)
    p.add_argument("--pue", type=float, default=1.0)
    p.add_argument("--out", type=Path)
    a = p.parse_args()

    window = load_usage_csv(a.usage, a.zone, a.default_flex_hours)
    if a.carbon_file:
        df = load_neso_parquet(a.carbon_file)
    else:
        end = window.start_utc + timedelta(seconds=window.horizon_seconds)
        df = fetch_zone_range(a.zone, window.start_utc.date(), end.date())
    trace = neso_df_to_carbon_trace(df, window.start_utc, window.horizon_seconds)
    md = run_advisor(
        window,
        trace,
        provider=a.provider,
        zone=a.zone,
        node_vcpus=a.node_vcpus,
        headroom=a.headroom,
        pue=a.pue,
    ).to_markdown()
    print(md)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(md + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
