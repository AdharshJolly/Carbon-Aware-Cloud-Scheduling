"""Compare home-region-only, region-agnostic and carbon-aware multi-region placement.

Real grid data (GB NESO, FR ODRE, DK1 Energi Data Service; fetch with fetch_grid_carbon.py)
over the config's window. Workload is the config's SYNTHETIC workload. Every region gets a
copy of the config's cluster. Grid methodologies differ per source, so cross-grid gaps are
indicative. Mapping cloud region -> grid zone is an explicit assumption (see
data/mappings/cloud_region_to_zone.csv).

Usage: uv run python scripts/spatial_compare.py --config configs/neso_2week.yaml
"""

import argparse
import copy
from datetime import datetime
from pathlib import Path

from carbon_aware_scheduling.cli import (
    build_workload_and_carbon,
    load_config,
)
from carbon_aware_scheduling.data.neso_loader import load_neso_parquet, neso_df_to_carbon_trace
from carbon_aware_scheduling.models import Cluster, Node
from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler
from carbon_aware_scheduling.scheduler.spatial import LowestCarbonRegionScheduler
from carbon_aware_scheduling.simulation.engine import PowerManagement, SimulationEngine

ZONES = {"GB": "neso_carbon.parquet", "FR": "fr_carbon.parquet", "DK1": "dk1_carbon.parquet"}
ORDER = {"GB": 0, "FR": 1, "DK1": 2}  # node-id prefix so first-fit fills the home region first


def build_regional_cluster(cfg: dict, regions: list[str]) -> Cluster:
    spec = cfg["cluster"]["node_spec"]
    nodes = [
        Node(
            id=f"{ORDER[r]}-{r.lower()}-{i:02d}",
            cpu_capacity=float(spec["cpu_cores"]),
            memory_capacity=float(spec["memory_gb"]),
            p_idle=float(spec["power_idle_watts"]),
            p_max=float(spec["power_max_watts"]),
            region=r,
        )
        for r in regions
        for i in range(int(cfg["cluster"]["num_nodes"]))
    ]
    return Cluster(nodes=nodes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, default=Path("data/processed"))
    cfg_path = parser.parse_args()
    cfg = load_config(cfg_path.config)
    dur = float(cfg["simulation"]["duration_hours"]) * 3600.0
    start = datetime.fromisoformat(cfg["carbon"]["sim_start_utc"].replace("Z", "+00:00"))
    traces = {
        z: neso_df_to_carbon_trace(load_neso_parquet(cfg_path.data_dir / f), start, dur)
        for z, f in ZONES.items()
    }
    tasks, _ = build_workload_and_carbon(cfg)
    pm_cfg = cfg["energy"]["power_management"]
    pm = PowerManagement(**{k: float(v) for k, v in pm_cfg.items()})

    runs = [
        ("GB only, FCFS (home region)", ["GB"], ["GB"], FCFSScheduler()),
        ("3 regions, FCFS first-fit", list(ZONES), list(ZONES), FCFSScheduler()),
        ("3 regions, lowest-CI region", list(ZONES), list(ZONES), LowestCarbonRegionScheduler()),
    ]
    base = None
    print(
        f"{'setup':32s} {'total g':>9s} {'vs GB-only':>10s} {'dynamic g':>9s} {'SLA':>5s}  by region (g)"
    )
    for label, node_regions, allowed, sched in runs:
        run_tasks = copy.deepcopy(tasks)
        for t in run_tasks:
            t.region_constraints = list(allowed)
        eng = SimulationEngine(
            build_regional_cluster(cfg, node_regions),
            traces["GB"],
            sched,
            run_tasks,
            dur,
            monitor_interval_seconds=300.0,
            random_seed=int(cfg["simulation"]["random_seed"]),
            power_management=pm,
            region_traces={r: traces[r] for r in node_regions},
        )
        res = eng.run()
        base = res.total_carbon_gco2 if base is None else base
        saving = 100.0 * (1.0 - res.total_carbon_gco2 / base)
        by_region = ", ".join(f"{r} {g:,.0f}" for r, g in sorted(res.carbon_by_region.items()))
        print(
            f"{label:32s} {res.total_carbon_gco2:9,.0f} {saving:9.1f}% "
            f"{res.dynamic_carbon_gco2:9,.0f} {res.sla_violation_rate:5.0%}  {by_region}"
        )


if __name__ == "__main__":
    main()
