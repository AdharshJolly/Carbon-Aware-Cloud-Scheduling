"""Replicated Azure-trace sweep with 95% confidence intervals.

Each replicate draws a fresh sample of VMs (and fresh SYNTHETIC deadlines) from the real Azure
vmtable using its own seed, runs FCFS, Threshold and ForecastMin on identical tasks against real
NESO data, and records carbon savings vs FCFS. Savings are paired per replicate; the summary is
mean and Student-t 95% CI across replicates.

Factors: whether category "Unknown" VMs are deferrable, and the maximum SYNTHETIC deadline slack.
Cluster size is fixed by the config; a replicate where any run does not complete every task is
flagged, because its savings would be artifacts.

Usage: uv run python scripts/replicated_sweep.py --config configs/azure_2week.yaml
"""

from __future__ import annotations

import argparse
import copy
import logging
from pathlib import Path

import pandas as pd

from carbon_aware_scheduling.cli import (
    build_cluster,
    build_forecast_min,
    build_schedulers,
    build_workload_and_carbon,
    load_config,
    run_simulation,
)
from carbon_aware_scheduling.data.azure_loader import (
    normalize_azure_vmtable,
    read_azure_vmtable_csv,
)
from carbon_aware_scheduling.evaluation.stats import mean_ci

logging.getLogger("carbon_aware_scheduling").setLevel(logging.WARNING)

POLICIES = ("threshold", "forecast_min")


def _carbon_trace(cfg: dict):
    """Load only the carbon trace (the throwaway synthetic workload is discarded)."""
    tmp = copy.deepcopy(cfg)
    tmp["workload"] = {"dataset_type": "synthetic", "num_tasks": 1}
    return build_workload_and_carbon(tmp)[1]


def _replicate(cfg: dict, trace, tasks: list, seed: int, slack: float) -> dict:
    run_cfg = copy.deepcopy(cfg)
    run_cfg["simulation"]["random_seed"] = seed
    run_cfg["scheduler"]["threshold"]["max_deferral_hours"] = slack
    fcfs, threshold = build_schedulers(run_cfg)
    base = run_simulation(build_cluster(run_cfg), trace, fcfs, copy.deepcopy(tasks), run_cfg)
    out: dict = {"fcfs_g": base.total_carbon_gco2}
    complete = base.completed_tasks == len(tasks)
    for name, sched in (("threshold", threshold), ("forecast_min", build_forecast_min(run_cfg))):
        res = run_simulation(build_cluster(run_cfg), trace, sched, copy.deepcopy(tasks), run_cfg)
        complete = complete and res.completed_tasks == len(tasks)
        out[f"{name}_g"] = res.total_carbon_gco2
        out[f"{name}_saving_pct"] = 100.0 * (1.0 - res.total_carbon_gco2 / base.total_carbon_gco2)
        out[f"{name}_sla_pct"] = 100.0 * res.sla_violation_rate
    out["all_completed"] = complete
    return out


def _summarize(runs: pd.DataFrame) -> pd.DataFrame:
    out = []
    for (unk, slack), g in runs.groupby(["unknown_deferrable", "slack_max_h"]):
        rec: dict[str, object] = {
            "unknown_deferrable": unk,
            "slack_max_h": slack,
            "n": len(g),
            "deferrable_vms_mean": round(float(g["deferrable_vms"].mean())),
            "all_completed": bool(g["all_completed"].all()),
        }
        for name in POLICIES:
            ci = mean_ci(g[f"{name}_saving_pct"].tolist())
            rec[f"{name}_mean_pct"] = round(ci.mean, 2)
            rec[f"{name}_ci95"] = f"[{ci.ci_low:.2f}, {ci.ci_high:.2f}]"
            rec[f"{name}_sla_pct_max"] = round(float(g[f"{name}_sla_pct"].max()), 2)
        out.append(rec)
    return pd.DataFrame(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--vmtable", type=Path, default=None, help="vmtable CSV(.gz) path")
    parser.add_argument("--replicates", type=int, default=10)
    parser.add_argument("--max-tasks", type=int, default=1000)
    parser.add_argument("--window-days", type=float, default=5.0)
    parser.add_argument("--slack-max-hours", type=float, nargs="+", default=[6.0, 24.0])
    parser.add_argument("--out-dir", type=Path, default=Path("results/replicated_sweep"))
    args = parser.parse_args()

    cfg = load_config(args.config)
    vmtable = args.vmtable or next(Path("data/raw/azure_vm_traces").glob("*vmtable*.csv*"))
    print(f"Reading {vmtable.name} (about a minute) ...", flush=True)
    df = read_azure_vmtable_csv(vmtable)
    df = df[df["vmcreated"] < args.window_days * 86400.0]
    trace = _carbon_trace(cfg)

    rows: list[dict] = []
    for unknown in (False, True):
        for slack in args.slack_max_hours:
            for rep in range(args.replicates):
                seed = 1000 + rep
                tasks = normalize_azure_vmtable(
                    df,
                    max_tasks=args.max_tasks,
                    seed=seed,
                    deadline_slack_max_seconds=slack * 3600.0,
                    window_start_seconds=0.0,
                    window_end_seconds=args.window_days * 86400.0,
                    unknown_delay_tolerant=unknown,
                )
                res = _replicate(cfg, trace, tasks, seed, slack)
                rows.append(
                    {
                        "unknown_deferrable": unknown,
                        "slack_max_h": slack,
                        "seed": seed,
                        "deferrable_vms": sum(t.delay_tolerance for t in tasks),
                        **res,
                    }
                )
                print(
                    f"unknown={unknown!s:5} slack={slack:>4.0f}h seed={seed} "
                    f"thr={res['threshold_saving_pct']:.2f}% "
                    f"fmin={res['forecast_min_saving_pct']:.2f}% "
                    f"complete={res['all_completed']}",
                    flush=True,
                )

    args.out_dir.mkdir(parents=True, exist_ok=True)
    runs = pd.DataFrame(rows)
    runs.to_csv(args.out_dir / "runs.csv", index=False)
    summary = _summarize(runs)
    summary.to_csv(args.out_dir / "summary.csv", index=False)
    print("\n" + summary.to_string(index=False))
    bad = int((~runs["all_completed"]).sum())
    if bad:
        print(f"\nWARNING: {bad} replicate(s) did not complete every task (undersized cluster).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
