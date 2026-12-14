"""Compare home-region-only, region-agnostic and carbon-aware multi-region placement.

Real grid data (GB NESO, FR ODRE, DK1 Energi Data Service; fetch with fetch_grid_carbon.py)
over the config's window. Workload is the config's SYNTHETIC workload. Every region gets a
copy of the config's cluster. Grid methodologies differ per source, so cross-grid gaps are
indicative. Mapping cloud region -> grid zone is an explicit assumption (see
data/mappings/cloud_region_to_zone.csv).

Usage: uv run python scripts/spatial_compare.py --config configs/neso_2week.yaml
"""

import argparse
from pathlib import Path

from carbon_aware_scheduling.cli import load_config
from carbon_aware_scheduling.evaluation.spatial import run_spatial_comparison


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, default=Path("data/processed"))
    args = parser.parse_args()
    cfg = load_config(args.config)
    print(
        f"{'setup':32s} {'total g':>9s} {'vs GB-only':>10s} {'dynamic g':>9s} {'SLA':>5s}  by region (g)"
    )
    for row in run_spatial_comparison(cfg, args.data_dir):
        by_region = ", ".join(f"{r} {g:,.0f}" for r, g in sorted(row.carbon_by_region.items()))
        print(
            f"{row.label:32s} {row.total_gco2:9,.0f} {row.saving_vs_home_pct:9.1f}% "
            f"{row.dynamic_gco2:9,.0f} {row.sla_violation_rate:5.0%}  {by_region}"
        )


if __name__ == "__main__":
    main()
