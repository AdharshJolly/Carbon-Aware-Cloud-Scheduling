"""Compare always-on vs. sleep-when-idle nodes for FCFS and Threshold.

Usage: uv run python scripts/consolidation_compare.py --config configs/consolidation_demo.yaml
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    cfg = load_config(parser.parse_args().config)
    tasks, trace = build_workload_and_carbon(cfg)[:2]
    rows = {}
    for label, pm in (("always-on", False), ("sleep", True)):
        run_cfg = copy.deepcopy(cfg)
        if not pm:
            run_cfg["energy"].pop("power_management", None)
        for sched in build_schedulers(run_cfg):
            res = run_simulation(
                build_cluster(run_cfg), trace, sched, copy.deepcopy(tasks), run_cfg
            )
            rows[(label, res.policy_name)] = res
            print(
                f"{label:9s} {res.policy_name:10s} total={res.total_carbon_gco2:8.1f} g "
                f"(idle {res.idle_carbon_gco2:7.1f} + dyn {res.dynamic_carbon_gco2:6.1f}) "
                f"{res.total_energy_kwh:6.2f} kWh wakes={res.wake_count} "
                f"SLA viol {res.sla_violation_rate:.1%}"
            )
    base = rows[("always-on", "fcfs")].total_carbon_gco2
    for key, res in rows.items():
        print(
            f"{key[0]:9s} {key[1]:10s} vs always-on FCFS: {100 * (1 - res.total_carbon_gco2 / base):5.1f}%"
        )


if __name__ == "__main__":
    main()
