"""Report how close FCFS and Threshold get to the offline dynamic-carbon lower bound.

Usage: uv run python scripts/optimality_gap.py --config configs/default.yaml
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    cfg = load_config(parser.parse_args().config)
    tasks, trace = build_workload_and_carbon(cfg)[:2]
    horizon = float(cfg["simulation"]["duration_hours"]) * 3600.0
    fcfs, thr = build_schedulers(cfg)
    for sched in (fcfs, thr):
        res = run_simulation(build_cluster(cfg), trace, sched, copy.deepcopy(tasks), cfg)
        gap = optimality_gap(tasks, trace, build_cluster(cfg), res.dynamic_carbon_gco2, horizon)
        print(
            f"{res.policy_name:10s} dynamic={gap.achieved_gco2:8.1f} g | "
            f"no-shift={gap.run_at_arrival_gco2:8.1f} | bound={gap.lower_bound_gco2:8.1f} | "
            f"saved {gap.achieved_savings_pct:5.1f}% of max {gap.max_possible_savings_pct:5.1f}% "
            f"({100 * gap.fraction_of_potential_captured:5.1f}% captured)"
        )


if __name__ == "__main__":
    main()
