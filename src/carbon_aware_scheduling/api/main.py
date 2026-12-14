"""FastAPI backend: runs the real Python engine for the dashboard.

Run with: uvicorn carbon_aware_scheduling.api.main:app --port 8000

Every number returned comes from `SimulationEngine` + `EvaluationEngine`; the API only
overrides a few config fields on top of a named preset (a YAML file in `configs/`).
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from carbon_aware_scheduling.api.landing import router as landing_router
from carbon_aware_scheduling.api.runs import PRESETS, RunRequest, execute, series
from carbon_aware_scheduling.evaluation.engine import EvaluationEngine

app = FastAPI(title="Carbon-Aware Scheduling API", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:3100"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


app.include_router(landing_router)


@app.get("/api/presets")
def presets() -> list[dict[str, str]]:
    return [{"id": k, "label": v[1], "data": v[2]} for k, v in PRESETS.items()]


@app.post("/api/run")
def run(req: RunRequest) -> dict[str, Any]:
    try:
        cfg, cluster, tasks, fcfs_res, aware_res = execute(req)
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
            "baseline": series(fcfs_res.telemetry),
            "carbon_aware": series(aware_res.telemetry),
        },
    }
