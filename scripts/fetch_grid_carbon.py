"""Fetch and cache carbon intensity for a grid zone as Parquet.

Usage: uv run python scripts/fetch_grid_carbon.py --zone FR --start 2026-11-01 --end 2026-11-14 \
    --output data/processed/fr_carbon.parquet
Zones: GB, FR, DK1, DK2 (all key-less).
"""

import argparse
import logging
from datetime import date
from pathlib import Path

from carbon_aware_scheduling.data.grid_adapters import fetch_zone_range
from carbon_aware_scheduling.data.neso_loader import save_neso_parquet


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--zone", required=True)
    p.add_argument("--start", required=True, type=date.fromisoformat)
    p.add_argument("--end", required=True, type=date.fromisoformat)
    p.add_argument("--output", required=True, type=Path)
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    df = fetch_zone_range(a.zone, a.start, a.end)
    if df.empty:
        raise SystemExit(f"No data returned for {a.zone} {a.start}..{a.end}")
    save_neso_parquet(df, a.output)
    ci = df["carbon_intensity_gco2_kwh"]
    print(f"{a.zone}: {len(df)} rows, mean {ci.mean():.1f}, range {ci.min():.0f}-{ci.max():.0f}")


if __name__ == "__main__":
    main()
