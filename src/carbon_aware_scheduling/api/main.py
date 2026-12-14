"""FastAPI backend: runs the real Python engine for the dashboard.

Run with: uvicorn carbon_aware_scheduling.api.main:app --port 8000

Every number returned comes from `SimulationEngine` + `EvaluationEngine`; the API only
overrides a few config fields on top of a named preset (a YAML file in `configs/`).
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from carbon_aware_scheduling.cli import (
    build_cluster,
    build_schedulers,
    build_workload_and_carbon,
    load_config,
    run_simulation,
)
from carbon_aware_scheduling.evaluation.engine import EvaluationEngine

ROOT = Path(__file__).resolve().parents[3]

# preset id -> (config file, label, what the data is)
PRESETS: dict[str, tuple[str, str, str]] = {
    "demo-24h": (
        "configs/default.yaml",
        "24 h demo",
        "Synthetic workload and synthetic sinusoidal carbon curve.",
    ),
    "gb-2week": (
        "configs/neso_2week.yaml",
        "GB grid, 2 weeks",
        "Synthetic workload on real NESO GB carbon intensity (2026-11-01 to 2026-11-14).",
    ),
}
MAX_POINTS = 240

app = FastAPI(title="Carbon-Aware Scheduling API", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:3100"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class RunRequest(BaseModel):
    preset: Literal["demo-24h", "gb-2week"] = "demo-24h"
    policy: Literal["threshold", "forecast_min"] = "threshold"
    node_sleep: bool = False
    wake_aware: bool = False
    carbon_limit: float | None = Field(default=None, gt=0, le=1000)
    max_deferral_hours: float | None = Field(default=None, gt=0, le=48)
    num_tasks: int | None = Field(default=None, ge=1, le=2000)
    random_seed: int | None = None


def _prepare_config(req: RunRequest) -> dict[str, Any]:
    cfg = copy.deepcopy(load_config(ROOT / PRESETS[req.preset][0]))
    for section in ("workload", "carbon"):
        tf = cfg.get(section, {}).get("trace_file")
        if tf:
            cfg[section]["trace_file"] = str(ROOT / tf)
    cfg.setdefault("scheduler", {})["policy"] = req.policy
    thr = cfg["scheduler"].setdefault("threshold", {})
    thr["wake_aware"] = req.wake_aware
    if req.carbon_limit is not None:
        thr["carbon_intensity_limit"] = req.carbon_limit
    if req.max_deferral_hours is not None:
        thr["max_deferral_hours"] = req.max_deferral_hours
    if req.num_tasks is not None:
        cfg["workload"]["num_tasks"] = req.num_tasks
    if req.random_seed is not None:
        cfg["simulation"]["random_seed"] = req.random_seed
    energy = cfg.setdefault("energy", {})
    if req.node_sleep:
        energy.setdefault(
            "power_management",
            {"idle_timeout_seconds": 600, "wake_seconds": 120, "p_sleep_watts": 10},
        )
    else:
        energy.pop("power_management", None)
    return cfg


def _series(telemetry: list[Any]) -> list[dict[str, float]]:
    """Downsample telemetry to <= MAX_POINTS buckets (mean power, mean CI)."""
    if not telemetry:
        return []
    stride = max(1, -(-len(telemetry) // MAX_POINTS))
    out: list[dict[str, float]] = []
    for i in range(0, len(telemetry), stride):
        chunk = telemetry[i : i + stride]
        out.append(
            {
                "t_hours": chunk[0].sim_time / 3600.0,
                "power_w": sum(r.cluster_power_watts for r in chunk) / len(chunk),
                "ci": sum(r.carbon_intensity_gco2_kwh for r in chunk) / len(chunk),
            }
        )
    return out


@app.get("/api/presets")
def presets() -> list[dict[str, str]]:
    return [{"id": k, "label": v[1], "data": v[2]} for k, v in PRESETS.items()]


@app.post("/api/run")
def run(req: RunRequest) -> dict[str, Any]:
    try:
        cfg = _prepare_config(req)
        cluster = build_cluster(cfg)
        tasks, carbon_trace = build_workload_and_carbon(cfg)
        fcfs, aware = build_schedulers(cfg)
        fcfs_res = run_simulation(cluster, carbon_trace, fcfs, tasks, cfg)
        aware_res = run_simulation(cluster, carbon_trace, aware, tasks, cfg)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=f"Missing data file: {exc}") from exc
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    cost = float(cfg.get("energy", {}).get("cost_per_kwh_usd", 0.15))
    fm, am = EvaluationEngine(cost_per_kwh_usd=cost).compare(fcfs_res, aware_res)
    return {
        "preset": req.preset,
        "data_note": PRESETS[req.preset][2],
        "config": {
            "policy": req.policy,
            "node_sleep": req.node_sleep,
            "wake_aware": req.wake_aware,
            "num_nodes": len(cluster.nodes),
            "num_tasks": len(tasks),
            "duration_hours": cfg["simulation"]["duration_hours"],
        },
        "baseline": fm.to_dict(),
        "carbon_aware": am.to_dict(),
        "series": {
            "baseline": _series(fcfs_res.telemetry),
            "carbon_aware": _series(aware_res.telemetry),
        },
    }
