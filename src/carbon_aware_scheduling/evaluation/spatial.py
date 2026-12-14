"""Single-region vs multi-region placement comparison on real grid data.

Shared by `scripts/spatial_compare.py` and the API. Real grid data (GB NESO, FR ODRE, DK1
Energi Data Service) over the config's window; the workload is the config's SYNTHETIC
workload. Every region gets a copy of the config's cluster. Grid methodologies differ per
source, so cross-grid gaps are indicative. The cloud region -> grid zone mapping is an explicit
assumption (see data/mappings/cloud_region_to_zone.csv).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from carbon_aware_scheduling.cli import build_workload_and_carbon
from carbon_aware_scheduling.data.neso_loader import load_neso_parquet, neso_df_to_carbon_trace
from carbon_aware_scheduling.models import Cluster, Node
from carbon_aware_scheduling.scheduler.base import BaseScheduler
from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler
from carbon_aware_scheduling.scheduler.spatial import LowestCarbonRegionScheduler
from carbon_aware_scheduling.simulation.engine import PowerManagement, SimulationEngine

ZONE_FILES = {"GB": "neso_carbon.parquet", "FR": "fr_carbon.parquet", "DK1": "dk1_carbon.parquet"}
# node-id prefix so first-fit fills the home region first
ZONE_ORDER = {"GB": 0, "FR": 1, "DK1": 2}


@dataclass
class SpatialRow:
    label: str
    total_gco2: float
    dynamic_gco2: float
    saving_vs_home_pct: float
    sla_violation_rate: float
    carbon_by_region: dict[str, float]


def build_regional_cluster(cfg: dict[str, Any], regions: list[str]) -> Cluster:
    spec = cfg["cluster"]["node_spec"]
    nodes = [
        Node(
            id=f"{ZONE_ORDER[r]}-{r.lower()}-{i:02d}",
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


def run_spatial_comparison(cfg: dict[str, Any], data_dir: Path) -> list[SpatialRow]:
    """Run home-region FCFS, 3-region FCFS first-fit and 3-region lowest-CI placement."""
    dur = float(cfg["simulation"]["duration_hours"]) * 3600.0
    start = datetime.fromisoformat(cfg["carbon"]["sim_start_utc"].replace("Z", "+00:00"))
    traces = {
        z: neso_df_to_carbon_trace(load_neso_parquet(data_dir / f), start, dur)
        for z, f in ZONE_FILES.items()
    }
    tasks, _ = build_workload_and_carbon(cfg)
    pm = PowerManagement(**{k: float(v) for k, v in cfg["energy"]["power_management"].items()})
    zones = list(ZONE_FILES)
    runs: list[tuple[str, list[str], BaseScheduler]] = [
        ("GB only, FCFS (home region)", ["GB"], FCFSScheduler()),
        ("3 regions, FCFS first-fit", zones, FCFSScheduler()),
        ("3 regions, lowest-CI region", zones, LowestCarbonRegionScheduler()),
    ]
    rows: list[SpatialRow] = []
    base: float | None = None
    for label, node_regions, sched in runs:
        run_tasks = copy.deepcopy(tasks)
        for t in run_tasks:
            t.region_constraints = list(node_regions)
        res = SimulationEngine(
            build_regional_cluster(cfg, node_regions),
            traces["GB"],
            sched,
            run_tasks,
            dur,
            monitor_interval_seconds=300.0,
            random_seed=int(cfg["simulation"]["random_seed"]),
            power_management=pm,
            region_traces={r: traces[r] for r in node_regions},
        ).run()
        base = res.total_carbon_gco2 if base is None else base
        rows.append(
            SpatialRow(
                label=label,
                total_gco2=res.total_carbon_gco2,
                dynamic_gco2=res.dynamic_carbon_gco2,
                saving_vs_home_pct=100.0 * (1.0 - res.total_carbon_gco2 / base),
                sla_violation_rate=res.sla_violation_rate,
                carbon_by_region=dict(res.carbon_by_region),
            )
        )
    return rows
