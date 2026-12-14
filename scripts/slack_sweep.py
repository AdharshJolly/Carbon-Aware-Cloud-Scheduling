"""Sweep synthetic deadline slack and compare Threshold to the offline bound.

Slack is SYNTHETIC (uniform in [min, max] hours). Threshold max deferral is scaled to the
maximum slack so the policy is never artificially capped.

Usage: uv run python scripts/slack_sweep.py --config configs/neso_2week.yaml
"""

import argparse
import copy
from pathlib import Path

from carbon_aware_scheduling.cli import (
    build_cluster,
    build_forecast_min,
    build_schedulers,
    build_workload_and_carbon,
    load_config,
    run_simulation,
)
from carbon_aware_scheduling.evaluation.optimal import optimality_gap

SLACK_MAX_HOURS = [6, 12, 24, 48, 72]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    cfg = load_config(parser.parse_args().config)
    horizon = float(cfg["simulation"]["duration_hours"]) * 3600.0
    print(
        f"{'slack max':>9s} {'bound':>6s}  {'Thr+oracle':>16s}  {'Thr+diurnal':>16s}  "
        f"{'FMin+oracle':>16s}  {'FMin+diurnal':>16s}  (dynamic-carbon savings)"
    )
    for hours in SLACK_MAX_HOURS:
        base = copy.deepcopy(cfg)
        base["workload"]["slack_min_hours"] = 0.5
        base["workload"]["slack_max_hours"] = float(hours)
        base["scheduler"]["threshold"]["max_deferral_hours"] = float(hours)
        tasks, trace = build_workload_and_carbon(base)[:2]
        row = []
        bound = 0.0
        combos = [
            (build_schedulers, {"type": "perfect"}),
            (build_schedulers, {"type": "diurnal"}),
            (build_forecast_min, {"type": "perfect"}),
            (build_forecast_min, {"type": "diurnal"}),
        ]
        for builder, fc in combos:
            run_cfg = copy.deepcopy(base)
            run_cfg["scheduler"]["forecast"] = fc
            thr = builder(run_cfg)[1] if builder is build_schedulers else builder(run_cfg)
            res = run_simulation(build_cluster(run_cfg), trace, thr, copy.deepcopy(tasks), run_cfg)
            gap = optimality_gap(
                tasks, trace, build_cluster(run_cfg), res.dynamic_carbon_gco2, horizon
            )
            bound = gap.max_possible_savings_pct
            row.append(f"{gap.achieved_savings_pct:4.1f}% (SLA {res.sla_violation_rate:.0%})")
        print(f"{hours:>8d}h {bound:5.1f}%  " + "  ".join(f"{r:>16s}" for r in row))


if __name__ == "__main__":
    main()
