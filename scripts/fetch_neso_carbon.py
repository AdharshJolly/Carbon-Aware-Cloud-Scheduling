#!/usr/bin/env python3
"""Fetch and cache NESO GB carbon intensity data as Parquet.

Usage:
    uv run python scripts/fetch_neso_carbon.py --start 2026-01-01 --end 2026-01-07 --output data/processed/neso_carbon.parquet

This script fetches historical half-hourly carbon intensity from the NESO
Carbon Intensity API (https://api.carbonintensity.org.uk) and caches the
result as a Parquet file for reproducible offline use.

NOTE: Future periods return forecast values only (actual=null in the API).
The loader transparently falls back to forecast when actual is unavailable.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

# Add project src to path for script invocation
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch NESO carbon intensity data")
    parser.add_argument(
        "--start", required=True, type=date.fromisoformat, help="Start date (YYYY-MM-DD)"
    )
    parser.add_argument(
        "--end", required=True, type=date.fromisoformat, help="End date (YYYY-MM-DD)"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/processed/neso_carbon.parquet"),
        help="Output Parquet file path",
    )
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args()

    import logging

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )
    logger = logging.getLogger("fetch_neso")

    from carbon_aware_scheduling.data.neso_loader import fetch_neso_range, save_neso_parquet

    n_days = (args.end - args.start).days + 1
    logger.info("Fetching NESO carbon intensity: %s to %s (%d days)", args.start, args.end, n_days)

    if n_days > 365:
        logger.warning("Fetching > 365 days may take several minutes due to API rate limiting.")

    df = fetch_neso_range(args.start, args.end)
    logger.info(
        "Fetched %d half-hourly intervals. CI range: [%.0f, %.0f] gCO2e/kWh",
        len(df),
        df["carbon_intensity_gco2_kwh"].min(),
        df["carbon_intensity_gco2_kwh"].max(),
    )

    save_neso_parquet(df, args.output)
    logger.info("Done. File saved to: %s", args.output)

    # Print summary
    actual_count = (df["source"] == "actual").sum()
    forecast_count = (df["source"] == "forecast").sum()
    print("\nSummary:")
    print(f"  Total intervals:  {len(df)}")
    print(f"  Actual readings:  {actual_count}")
    print(f"  Forecast only:    {forecast_count}")
    print(f"  Mean CI:          {df['carbon_intensity_gco2_kwh'].mean():.1f} gCO2e/kWh")
    print(f"  Output:           {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
