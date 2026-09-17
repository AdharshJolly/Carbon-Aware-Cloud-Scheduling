"""Streamlit Dashboard for Real-Time Faculty Demonstration."""

import streamlit as st
import numpy as np
import copy
from pathlib import Path

from carbon_aware_scheduling.models import Task, Node, Cluster, CarbonTrace
from carbon_aware_scheduling.data.synthetic import generate_synthetic_workload, generate_synthetic_carbon_trace
from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler
from carbon_aware_scheduling.scheduler.threshold import ThresholdScheduler
from carbon_aware_scheduling.simulation.engine import SimulationEngine
from carbon_aware_scheduling.evaluation.engine import EvaluationEngine
from carbon_aware_scheduling.evaluation.visualizations import generate_all_plots

st.set_page_config(page_title="Carbon-Aware Scheduling", layout="wide")

st.title("🌱 Carbon-Aware Cloud Scheduling Simulation")
st.markdown("""
Welcome to the interactive demonstration dashboard.
Adjust the parameters on the left and run the simulation to see real-time carbon savings without SLA violations.
""")

st.sidebar.header("Simulation Parameters")
num_tasks = st.sidebar.slider("Number of Tasks", 10, 200, 30)
threshold_limit = st.sidebar.slider("Carbon Threshold Limit (gCO2e/kWh)", 50, 400, 150)
delay_tol = st.sidebar.slider("Delay Tolerant Fraction", 0.0, 1.0, 0.6)
slack_max = st.sidebar.slider("Max Slack (Hours)", 1, 24, 6)

if st.sidebar.button("Run Simulation", type="primary"):
    with st.spinner("Running Simulation..."):
        # 1. Setup Models
        nodes = [
            Node("node-0", 16.0, 64.0, 100.0, 250.0),
            Node("node-1", 16.0, 64.0, 100.0, 250.0),
            Node("node-2", 16.0, 64.0, 100.0, 250.0),
            Node("node-3", 16.0, 64.0, 100.0, 250.0)
        ]
        base_cluster = Cluster(nodes)
        
        # 2. Generate Workload
        tasks = generate_synthetic_workload(
            num_tasks=num_tasks,
            sim_duration_seconds=86400.0,
            seed=42,
            delay_tolerant_fraction=delay_tol,
            deadline_slack_max_seconds=slack_max * 3600.0
        )
        
        # 3. Generate Grid Carbon
        trace = generate_synthetic_carbon_trace(sim_duration_seconds=86400.0, seed=42)
        
        # 4. Run FCFS (Baseline)
        fcfs = FCFSScheduler()
        engine_fcfs = SimulationEngine(
            cluster=copy.deepcopy(base_cluster),
            carbon_trace=trace,
            scheduler=fcfs,
            tasks=copy.deepcopy(tasks),
            sim_duration_seconds=86400.0,
            power_model_type="linear",
            telemetry_interval_seconds=300.0,
            random_seed=42
        )
        res_fcfs = engine_fcfs.run()
        
        # 5. Run Threshold (Carbon-Aware)
        thresh = ThresholdScheduler(carbon_intensity_limit=threshold_limit)
        engine_thresh = SimulationEngine(
            cluster=copy.deepcopy(base_cluster),
            carbon_trace=trace,
            scheduler=thresh,
            tasks=copy.deepcopy(tasks),
            sim_duration_seconds=86400.0,
            power_model_type="linear",
            telemetry_interval_seconds=300.0,
            random_seed=42
        )
        res_thresh = engine_thresh.run()
        
        # 6. Evaluation & Metrics
        eval_engine = EvaluationEngine()
        m_fcfs, m_thresh = eval_engine.compare(res_fcfs, res_thresh)
        
        st.success("Simulation Complete!")
        
        # 7. Display Key Metrics
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("FCFS Carbon", f"{m_fcfs.total_carbon_gco2:.1f} gCO2")
        col2.metric("Threshold Carbon", f"{m_thresh.total_carbon_gco2:.1f} gCO2", f"-{m_thresh.carbon_savings_pct:.1f}%")
        col3.metric("SLA Violations", f"{m_thresh.sla_violation_rate_pct}%")
        col4.metric("Avg Wait Time", f"{m_thresh.avg_wait_time_seconds / 60.0:.1f} min")

        # 8. Generate & Display Plots
        out_dir = Path("results/streamlit_demo")
        plots = generate_all_plots(res_fcfs, res_thresh, m_fcfs, m_thresh, out_dir)
        
        st.subheader("Visual Analysis")
        c1, c2 = st.columns(2)
        with c1:
            st.image(str(out_dir / "plots" / "carbon_intensity_timeline.png"))
            st.image(str(out_dir / "plots" / "delay_comparison.png"))
        with c2:
            st.image(str(out_dir / "plots" / "carbon_comparison.png"))
            st.image(str(out_dir / "plots" / "carbon_sla_tradeoff.png"))
