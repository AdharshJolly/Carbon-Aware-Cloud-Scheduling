"""FastAPI Backend for Carbon-Aware Scheduling Dashboard.

Run with: uvicorn carbon_aware_scheduling.api.main:app --reload
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import copy
import numpy as np

from carbon_aware_scheduling.models import Task, Node, Cluster, CarbonTrace
from carbon_aware_scheduling.data.synthetic import generate_synthetic_workload, generate_synthetic_carbon_trace
from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler
from carbon_aware_scheduling.scheduler.threshold import ThresholdScheduler
from carbon_aware_scheduling.simulation.engine import SimulationEngine
from carbon_aware_scheduling.evaluation.engine import EvaluationEngine

app = FastAPI(title="Carbon-Aware Scheduling API", version="1.0.0")
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class SimulationRequest(BaseModel):
    num_tasks: int = 50
    carbon_threshold_limit: float = 150.0
    delay_tolerant_fraction: float = 0.6
    slack_max_hours: float = 6.0
    random_seed: int = 42

class PolicyMetricsResponse(BaseModel):
    policy_name: str
    total_carbon_gco2: float
    carbon_savings_pct: float
    sla_violation_rate_pct: float
    avg_wait_time_minutes: float
    total_energy_kwh: float

class SimulationResponse(BaseModel):
    fcfs_metrics: PolicyMetricsResponse
    threshold_metrics: PolicyMetricsResponse
    telemetry_times_hours: List[float]
    telemetry_carbon_intensity: List[float]

@app.post("/api/simulate", response_model=SimulationResponse)
def run_simulation(req: SimulationRequest):
    try:
        # 1. Setup Models
        nodes = [Node(f"node-{i}", 16.0, 64.0, 100.0, 250.0) for i in range(4)]
        base_cluster = Cluster(nodes)
        
        # 2. Generate Workload & Grid
        tasks = generate_synthetic_workload(
            num_tasks=req.num_tasks,
            sim_duration_seconds=86400.0,
            seed=req.random_seed,
            delay_tolerant_fraction=req.delay_tolerant_fraction,
            deadline_slack_max_seconds=req.slack_max_hours * 3600.0
        )
        trace = generate_synthetic_carbon_trace(sim_duration_seconds=86400.0, seed=req.random_seed)
        
        # 3. Run FCFS
        fcfs = FCFSScheduler()
        engine_fcfs = SimulationEngine(
            cluster=copy.deepcopy(base_cluster),
            carbon_trace=trace,
            scheduler=fcfs,
            tasks=copy.deepcopy(tasks),
            sim_duration_seconds=86400.0,
            power_model_type="linear",
            telemetry_interval_seconds=300.0,
            random_seed=req.random_seed
        )
        res_fcfs = engine_fcfs.run()
        
        # 4. Run Threshold
        thresh = ThresholdScheduler(carbon_intensity_limit=req.carbon_threshold_limit)
        engine_thresh = SimulationEngine(
            cluster=copy.deepcopy(base_cluster),
            carbon_trace=trace,
            scheduler=thresh,
            tasks=copy.deepcopy(tasks),
            sim_duration_seconds=86400.0,
            power_model_type="linear",
            telemetry_interval_seconds=300.0,
            random_seed=req.random_seed
        )
        res_thresh = engine_thresh.run()
        
        # 5. Evaluate
        eval_engine = EvaluationEngine()
        m_fcfs, m_thresh = eval_engine.compare(res_fcfs, res_thresh)
        
        times = [r.sim_time / 3600.0 for r in res_fcfs.telemetry] if res_fcfs.telemetry else []
        intensities = [r.carbon_intensity_gco2_kwh for r in res_fcfs.telemetry] if res_fcfs.telemetry else []

        return SimulationResponse(
            fcfs_metrics=PolicyMetricsResponse(
                policy_name=m_fcfs.policy_name,
                total_carbon_gco2=m_fcfs.total_carbon_gco2,
                carbon_savings_pct=0.0,
                sla_violation_rate_pct=m_fcfs.sla_violation_rate_pct,
                avg_wait_time_minutes=m_fcfs.avg_wait_time_seconds / 60.0,
                total_energy_kwh=m_fcfs.total_energy_kwh
            ),
            threshold_metrics=PolicyMetricsResponse(
                policy_name=m_thresh.policy_name,
                total_carbon_gco2=m_thresh.total_carbon_gco2,
                carbon_savings_pct=m_thresh.carbon_savings_pct,
                sla_violation_rate_pct=m_thresh.sla_violation_rate_pct,
                avg_wait_time_minutes=m_thresh.avg_wait_time_seconds / 60.0,
                total_energy_kwh=m_thresh.total_energy_kwh
            ),
            telemetry_times_hours=times,
            telemetry_carbon_intensity=intensities
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

