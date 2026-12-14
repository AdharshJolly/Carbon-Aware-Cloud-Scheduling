"""Sweep forecasters for the Threshold policy and report carbon vs. the offline bound.

Usage: uv run python scripts/forecast_sweep.py --config configs/default.yaml
"""

import argparse
import copy
from pathlib import Path

from carbon_aware_scheduling.cli import (
    build_cluster,
    build_schedulers,
    build_workload_and_carbon,
    load_config,
    run_simulation,
)
from carbon_aware_scheduling.evaluation.optimal import optimality_gap

VARIANTS: list[tuple[str, dict | None]] = [
    ("perfect (oracle)", {"type": "perfect"}),
    ("noisy 5%+2%/h", {"type": "noisy", "sigma_base": 0.05, "sigma_per_hour": 0.02}),
    ("noisy 10%+5%/h", {"type": "noisy", "sigma_base": 0.10, "sigma_per_hour": 0.05}),
    ("diurnal (yesterday)", {"type": "diurnal"}),
    ("persistence (none)", {"type": "persistence"}),
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    cfg = load_config(parser.parse_args().config)
    tasks, trace = build_workload_and_carbon(cfg)[:2]
    horizon = float(cfg["simulation"]["duration_hours"]) * 3600.0
    for name, fc in VARIANTS:
        run_cfg = copy.deepcopy(cfg)
        run_cfg["scheduler"]["forecast"] = fc
        _, thr = build_schedulers(run_cfg)
        res = run_simulation(build_cluster(run_cfg), trace, thr, copy.deepcopy(tasks), run_cfg)
        gap = optimality_gap(tasks, trace, build_cluster(run_cfg), res.dynamic_carbon_gco2, horizon)
        print(
            f"{name:22s} dyn={gap.achieved_gco2:7.1f} g  saved {gap.achieved_savings_pct:5.1f}% "
            f"of max {gap.max_possible_savings_pct:4.1f}%  captured "
            f"{100 * gap.fraction_of_potential_captured:5.1f}%  SLA viol {res.sla_violation_rate:.1%}"
        )


if __name__ == "__main__":
    main()
