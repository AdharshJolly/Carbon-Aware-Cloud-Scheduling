"""Run the Kubernetes carbon gate against a cluster, replaying a cached carbon trace.

The gate releases suspended Jobs labelled `carbon-gate/managed=true`. Replay mode maps wall
clock to trace time (`--speedup` trace-seconds per real second), so a day of grid data plays
in minutes. The forecast is the cached trace itself (an oracle forecast), as in the simulator.

Usage:
  uv run python scripts/k8s_gate.py --carbon-file data/processed/neso_carbon.parquet \
      --context kind-carbon-gate --speedup 3600 --start 2026-11-03T00:00:00
"""

import argparse
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from carbon_aware_scheduling.data.neso_loader import load_neso_parquet, neso_df_to_carbon_trace
from carbon_aware_scheduling.k8s import CarbonGate, KubectlClient, ReplayClock, reconcile


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--carbon-file", type=Path, required=True)
    p.add_argument("--start", help="Replay start (UTC ISO). Default: first row of the file.")
    p.add_argument("--hours", type=float, default=72.0, help="Trace window length in hours.")
    p.add_argument("--mode", choices=["threshold", "forecast_min"], default="threshold")
    p.add_argument("--ci-limit", type=float, help="Threshold limit; default = trace median.")
    p.add_argument("--urgency-margin-s", type=float, default=1800.0)
    p.add_argument("--speedup", type=float, default=1.0)
    p.add_argument("--interval", type=float, default=5.0, help="Real seconds between passes.")
    p.add_argument("--context", default=None)
    p.add_argument("--namespace", default=None)
    p.add_argument("--once", action="store_true", help="Run a single pass and exit.")
    a = p.parse_args()

    df = load_neso_parquet(a.carbon_file)
    start = (
        datetime.fromisoformat(a.start).replace(tzinfo=UTC)
        if a.start
        else df["timestamp_utc"].min().to_pydatetime()
    )
    trace = neso_df_to_carbon_trace(df, start, a.hours * 3600.0)
    limit = (
        a.ci_limit if a.ci_limit is not None else float(sorted(trace.intensities)[len(trace) // 2])
    )
    gate = CarbonGate(trace, mode=a.mode, ci_limit=limit, urgency_margin_s=a.urgency_margin_s)
    client = KubectlClient(a.context, a.namespace)
    clock = ReplayClock(a.speedup)
    print(f"gate mode={a.mode} limit={limit:.0f} gCO2e/kWh start={start.isoformat()}")

    while True:
        now_s = clock.trace_seconds()
        if now_s > a.hours * 3600.0:
            print("trace exhausted; stopping")
            return
        stamp = (start + timedelta(seconds=now_s)).strftime("%m-%d %H:%M")
        for job, d in reconcile(client, gate, now_s):
            print(f"[{stamp} UTC] {job.namespace}/{job.name}: {d.action} - {d.reason}")
        if a.once:
            return
        time.sleep(a.interval)


if __name__ == "__main__":
    main()
