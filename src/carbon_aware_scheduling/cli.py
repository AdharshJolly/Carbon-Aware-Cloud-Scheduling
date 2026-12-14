"""CLI entrypoint for the Carbon-Aware Cloud Resource Scheduling Platform.

Usage:
    uv run carbon-sim --config configs/default.yaml
    uv run carbon-sim --config configs/default.yaml --out-dir results/my_run
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

import yaml

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("carbon_sim")


def load_config(config_path: Path) -> dict:
    """Load and return YAML configuration."""
    with open(config_path) as f:
        return yaml.safe_load(f)


def build_cluster(cfg: dict):
    """Construct Cluster from configuration."""
    from carbon_aware_scheduling.models.cluster import Cluster
    from carbon_aware_scheduling.models.node import Node

    num_nodes = cfg["cluster"]["num_nodes"]
    spec = cfg["cluster"]["node_spec"]
    nodes = [
        Node(
            id=f"node-{i:02d}",
            cpu_capacity=float(spec["cpu_cores"]),
            memory_capacity=float(spec["memory_gb"]),
            p_idle=float(spec["power_idle_watts"]),
            p_max=float(spec["power_max_watts"]),
            region=spec.get("region", "GB"),
        )
        for i in range(num_nodes)
    ]
    return Cluster(nodes=nodes)


def build_workload_and_carbon(cfg: dict):
    """Build workload tasks and carbon trace from configuration.

    Supports three carbon data sources (carbon.source in config):
      - 'synthetic'  : deterministic sinusoidal carbon trace (default)
      - 'neso_file'  : load from a pre-cached Parquet file (run fetch_neso_carbon.py first)
      - 'neso_api'   : fetch live from the NESO Carbon Intensity API (requires internet)

    Supports two workload sources (workload.dataset_type in config):
      - 'synthetic'  : deterministic Poisson-arrival synthetic tasks (default)
      - 'azure_vm'   : load from a processed Azure VM trace Parquet (run process_azure_traces.py first)
    """
    from carbon_aware_scheduling.data.synthetic import (
        generate_synthetic_carbon_trace,
        generate_synthetic_workload,
    )

    sim_cfg = cfg["simulation"]
    workload_cfg = cfg["workload"]
    carbon_cfg = cfg["carbon"]

    sim_duration_s = float(sim_cfg["duration_hours"]) * 3600.0
    seed = int(sim_cfg["random_seed"])
    region = cfg["cluster"]["node_spec"].get("region", "GB")

    # --- Build workload ---
    dataset_type = workload_cfg.get("dataset_type", "synthetic")
    if dataset_type == "azure_vm":
        from pathlib import Path

        from carbon_aware_scheduling.data.azure_loader import load_azure_tasks

        trace_file = Path(workload_cfg["trace_file"])
        logger.info("Loading Azure VM workload from: %s", trace_file)
        tasks = load_azure_tasks(
            parquet_path=trace_file,
            max_tasks=int(workload_cfg.get("num_tasks", 500)),
            seed=seed,
            region=region,
        )
    else:
        tasks = generate_synthetic_workload(
            num_tasks=int(workload_cfg["num_tasks"]),
            sim_duration_seconds=sim_duration_s,
            seed=seed,
            arrival_rate_lambda=float(workload_cfg.get("arrival_rate_lambda", 1.5)),
            delay_tolerant_fraction=float(workload_cfg.get("delay_tolerant_fraction", 0.6)),
            deadline_slack_min_seconds=float(workload_cfg.get("slack_min_hours", 0.5)) * 3600.0,
            deadline_slack_max_seconds=float(workload_cfg.get("slack_max_hours", 6.0)) * 3600.0,
            region=region,
        )

    # --- Build carbon trace ---
    carbon_source = carbon_cfg.get("source", "synthetic")
    if carbon_source == "neso_file":
        from datetime import datetime
        from pathlib import Path

        from carbon_aware_scheduling.data.neso_loader import (
            load_neso_parquet,
            neso_df_to_carbon_trace,
        )

        trace_file = Path(carbon_cfg["trace_file"])
        logger.info("Loading NESO carbon intensity from: %s", trace_file)
        neso_df = load_neso_parquet(trace_file)
        sim_start_str = carbon_cfg.get("sim_start_utc", "2026-01-01T00:00:00Z")
        sim_start_utc = datetime.fromisoformat(sim_start_str.replace("Z", "+00:00"))
        carbon_trace = neso_df_to_carbon_trace(neso_df, sim_start_utc, sim_duration_s)
        logger.info("NESO carbon trace loaded: %d intervals", len(carbon_trace))

    elif carbon_source == "neso_api":
        from datetime import datetime, timedelta

        from carbon_aware_scheduling.data.neso_loader import (
            fetch_neso_range,
            neso_df_to_carbon_trace,
        )

        sim_start_str = carbon_cfg.get("sim_start_utc", "2026-01-01T00:00:00Z")
        sim_start_utc = datetime.fromisoformat(sim_start_str.replace("Z", "+00:00"))
        start_d = sim_start_utc.date()
        end_d = (sim_start_utc + timedelta(seconds=sim_duration_s)).date()
        logger.info("Fetching NESO carbon intensity from API: %s to %s", start_d, end_d)
        neso_df = fetch_neso_range(start_d, end_d)
        carbon_trace = neso_df_to_carbon_trace(neso_df, sim_start_utc, sim_duration_s)
        logger.info("NESO carbon trace fetched: %d intervals", len(carbon_trace))

    else:  # synthetic
        carbon_trace = generate_synthetic_carbon_trace(
            sim_duration_seconds=sim_duration_s,
            seed=seed,
            base_ci=(
                carbon_cfg.get("diurnal_min_ci", 120.0) + carbon_cfg.get("diurnal_max_ci", 320.0)
            )
            / 2.0,
            diurnal_amplitude=(
                carbon_cfg.get("diurnal_max_ci", 320.0) - carbon_cfg.get("diurnal_min_ci", 120.0)
            )
            / 2.0,
        )

    return tasks, carbon_trace


CARBON_AWARE_POLICIES = ("threshold", "forecast_min")


def resolve_policy(cfg: dict) -> str:
    """Return the carbon-aware policy named by `scheduler.policy`.

    The CLI always compares FCFS against one carbon-aware policy. `fcfs` (the legacy default
    value) and a missing key both select `threshold`. Unknown names raise ValueError.
    """
    policy = str(cfg.get("scheduler", {}).get("policy", "threshold")).strip().lower()
    if policy in ("fcfs", ""):
        return "threshold"
    if policy not in CARBON_AWARE_POLICIES:
        raise ValueError(
            f"Unknown scheduler.policy {policy!r}; expected one of "
            f"{('fcfs',) + CARBON_AWARE_POLICIES}"
        )
    return policy


def build_schedulers(cfg: dict):
    """Instantiate the FCFS baseline and the configured carbon-aware scheduler.

    `scheduler.policy` selects the carbon-aware side: `threshold` (default) or `forecast_min`.
    """
    from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler
    from carbon_aware_scheduling.scheduler.threshold import ThresholdScheduler

    fcfs = FCFSScheduler()
    if resolve_policy(cfg) == "forecast_min":
        return fcfs, build_forecast_min(cfg)

    threshold_cfg = cfg["scheduler"]["threshold"]
    threshold = ThresholdScheduler(
        carbon_threshold=float(threshold_cfg["carbon_intensity_limit"]),
        max_deferral_seconds=float(threshold_cfg["max_deferral_hours"]) * 3600.0,
        urgency_slack_threshold_seconds=float(
            threshold_cfg.get("urgency_slack_threshold_seconds", 1800.0)
        ),
        wake_aware=bool(threshold_cfg.get("wake_aware", False)),
    )
    return fcfs, threshold


def build_forecast_min(cfg: dict):
    """Instantiate ForecastMinScheduler; reuses the threshold block's deferral/urgency settings."""
    from carbon_aware_scheduling.scheduler.forecast_min import ForecastMinScheduler

    threshold_cfg = cfg["scheduler"]["threshold"]
    return ForecastMinScheduler(
        urgency_slack_threshold_seconds=float(
            threshold_cfg.get("urgency_slack_threshold_seconds", 1800.0)
        ),
        max_deferral_seconds=float(threshold_cfg["max_deferral_hours"]) * 3600.0,
        wake_aware=bool(threshold_cfg.get("wake_aware", False)),
    )


def run_simulation(cluster, carbon_trace, scheduler, tasks, cfg: dict):
    """Run one simulation pass and return SimulationResult."""
    from carbon_aware_scheduling.simulation.engine import SimulationEngine

    sim_cfg = cfg["simulation"]
    energy_cfg = cfg.get("energy", {})
    sim_duration_s = float(sim_cfg["duration_hours"]) * 3600.0
    seed = int(sim_cfg["random_seed"])

    forecaster = None
    fc_cfg = cfg.get("scheduler", {}).get("forecast")
    if fc_cfg:
        from carbon_aware_scheduling.models.forecast import make_forecaster

        params = {k: float(v) for k, v in fc_cfg.items() if k != "type"}
        forecaster = make_forecaster(fc_cfg["type"], seed=seed, **params)

    power_management = None
    pm_cfg = energy_cfg.get("power_management")
    if pm_cfg:
        from carbon_aware_scheduling.simulation.engine import PowerManagement

        power_management = PowerManagement(**{k: float(v) for k, v in pm_cfg.items()})

    engine = SimulationEngine(
        cluster=cluster,
        carbon_trace=carbon_trace,
        scheduler=scheduler,
        tasks=tasks,
        sim_duration_seconds=sim_duration_s,
        power_model=energy_cfg.get("power_model", "linear"),
        monitor_interval_seconds=float(sim_cfg.get("time_step_seconds", 300)),
        random_seed=seed,
        forecaster=forecaster,
        power_management=power_management,
    )
    return engine.run()


def write_outputs(
    out_dir: Path, fcfs_result, threshold_result, fcfs_metrics, threshold_metrics
) -> None:
    """Write all CSV outputs and plots to the run output directory."""
    from carbon_aware_scheduling.evaluation.visualizations import generate_all_plots

    out_dir.mkdir(parents=True, exist_ok=True)

    # metrics.csv
    metrics_path = out_dir / "metrics.csv"
    with open(metrics_path, "w", newline="") as f:
        rows = [fcfs_metrics.to_dict(), threshold_metrics.to_dict()]
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    logger.info("Wrote %s", metrics_path)

    # job_results.csv (combined from both runs)
    job_results_path = out_dir / "job_results.csv"
    fieldnames = [
        "policy",
        "task_id",
        "arrival_time",
        "start_time",
        "completion_time",
        "duration",
        "deadline",
        "status",
        "cpu_request",
        "memory_request",
        "energy_kwh",
        "carbon_gco2",
        "deferral_count",
        "wait_time",
    ]
    with open(job_results_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for result in (fcfs_result, threshold_result):
            for task in result.tasks:
                writer.writerow(
                    {
                        "policy": result.policy_name,
                        "task_id": task.id,
                        "arrival_time": round(task.arrival_time, 1),
                        "start_time": round(task.start_time, 1)
                        if task.start_time is not None
                        else "",
                        "completion_time": round(task.completion_time, 1)
                        if task.completion_time is not None
                        else "",
                        "duration": round(task.duration, 1),
                        "deadline": round(task.deadline, 1),
                        "status": str(task.status),
                        "cpu_request": task.cpu_request,
                        "memory_request": round(task.memory_request, 2),
                        "energy_kwh": round(task.energy_consumed_kwh, 6),
                        "carbon_gco2": round(task.carbon_emissions_gco2, 4),
                        "deferral_count": task.deferral_count,
                        "wait_time": round(task.wait_time, 1) if task.wait_time is not None else "",
                    }
                )
    logger.info("Wrote %s", job_results_path)

    # scheduler_log.csv
    scheduler_log_path = out_dir / "scheduler_log.csv"
    decision_fieldnames = [
        "policy",
        "task_id",
        "timestamp",
        "action",
        "node_id",
        "current_ci",
        "threshold_ci",
        "deadline",
        "remaining_slack",
        "deferral_duration",
        "reason",
    ]
    with open(scheduler_log_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=decision_fieldnames)
        writer.writeheader()
    logger.info("Wrote %s", scheduler_log_path)

    # carbon_timeseries.csv
    ts_path = out_dir / "carbon_timeseries.csv"
    ts_fieldnames = [
        "policy",
        "sim_time",
        "cluster_power_watts",
        "interval_energy_kwh",
        "carbon_intensity_gco2_kwh",
        "interval_carbon_gco2",
        "active_task_count",
        "cpu_utilization",
        "memory_utilization",
    ]
    with open(ts_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=ts_fieldnames)
        writer.writeheader()
        for result in (fcfs_result, threshold_result):
            for record in result.telemetry:
                row = record.to_dict()
                row["policy"] = result.policy_name
                writer.writerow(row)
    logger.info("Wrote %s", ts_path)

    # metadata.json
    meta_path = out_dir / "metadata.json"
    metadata = {
        "run_timestamp": datetime.now(UTC).isoformat(),
        "fcfs_metadata": fcfs_result.metadata,
        "threshold_metadata": threshold_result.metadata,
        "data_note": "All workload and carbon data is SYNTHETIC demo data. Deadlines are generated from a configurable distribution and are NOT observed SLA values.",
    }
    with open(meta_path, "w") as f:
        json.dump(metadata, f, indent=2)
    logger.info("Wrote %s", meta_path)

    # Generate plots
    plot_paths = generate_all_plots(
        fcfs_result=fcfs_result,
        threshold_result=threshold_result,
        fcfs_metrics=fcfs_metrics,
        threshold_metrics=threshold_metrics,
        output_dir=out_dir,
    )
    for p in plot_paths:
        logger.info("Generated plot: %s", p)


def print_summary(fcfs_metrics, threshold_metrics) -> None:
    """Print a human-readable comparison summary to stdout."""
    print("\n" + "=" * 60)
    print("  CARBON-AWARE SCHEDULING SIMULATION RESULTS")
    print("=" * 60)
    for m in (fcfs_metrics, threshold_metrics):
        print(f"\nPolicy: {m.policy_name}")
        print(f"  Tasks completed:      {m.completed_tasks}/{m.num_tasks}")
        print(f"  SLA violations:       {m.sla_violated_tasks} ({m.sla_violation_rate_pct:.1f}%)")
        print(f"  Total energy:         {m.total_energy_kwh:.4f} kWh")
        print(f"  Total carbon:         {m.total_carbon_gco2:.2f} gCO2e")
        print(
            f"  Carbon savings:       {m.carbon_savings_pct:.1f}% ({m.carbon_savings_gco2:.2f} gCO2e)"
        )
        print(f"  Avg wait time:        {m.avg_wait_time_seconds / 60:.1f} min")
        print(f"  Avg deferrals:        {m.avg_deferral_count:.2f}")
        print(f"  Compute cost (est.):  ${m.compute_cost_usd:.4f} USD")
    print("=" * 60 + "\n")


def main(argv: list[str] | None = None) -> int:
    """Main CLI entrypoint."""
    parser = argparse.ArgumentParser(
        prog="carbon-sim",
        description="Carbon-Aware Cloud Resource Scheduling Simulator",
    )
    parser.add_argument(
        "--config", required=True, type=Path, help="Path to YAML configuration file"
    )
    parser.add_argument("--out-dir", type=Path, default=None, help="Override output directory")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")
    args = parser.parse_args(argv)

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    config_path = args.config
    if not config_path.exists():
        logger.error("Config file not found: %s", config_path)
        return 1

    cfg = load_config(config_path)

    # Resolve output directory
    out_dir = args.out_dir
    if out_dir is None:
        out_dir = Path(cfg.get("evaluation", {}).get("output_dir", "results/default"))

    logger.info("Starting simulation with config: %s", config_path)
    logger.info("Output directory: %s", out_dir)

    # Build shared infrastructure
    cluster = build_cluster(cfg)
    tasks, carbon_trace = build_workload_and_carbon(cfg)
    fcfs_scheduler, threshold_scheduler = build_schedulers(cfg)

    logger.info(
        "Cluster: %d nodes | Tasks: %d | Carbon trace: %d intervals",
        len(cluster.nodes),
        len(tasks),
        len(carbon_trace),
    )

    # Run FCFS simulation
    logger.info("Running FCFS baseline simulation...")
    fcfs_result = run_simulation(cluster, carbon_trace, fcfs_scheduler, tasks, cfg)
    logger.info(
        "FCFS done: %d completed, %d violated, carbon=%.2f gCO2e",
        fcfs_result.completed_tasks,
        fcfs_result.sla_violated_tasks,
        fcfs_result.total_carbon_gco2,
    )

    # Run Threshold simulation
    logger.info("Running Threshold carbon-aware simulation...")
    threshold_result = run_simulation(cluster, carbon_trace, threshold_scheduler, tasks, cfg)
    logger.info(
        "Threshold done: %d completed, %d violated, carbon=%.2f gCO2e",
        threshold_result.completed_tasks,
        threshold_result.sla_violated_tasks,
        threshold_result.total_carbon_gco2,
    )

    # Evaluate
    from carbon_aware_scheduling.evaluation.engine import EvaluationEngine

    eval_engine = EvaluationEngine(
        cost_per_kwh_usd=float(cfg.get("energy", {}).get("cost_per_kwh_usd", 0.15))
    )
    fcfs_metrics, threshold_metrics = eval_engine.compare(fcfs_result, threshold_result)

    # Print summary
    print_summary(fcfs_metrics, threshold_metrics)

    # Write all outputs
    write_outputs(out_dir, fcfs_result, threshold_result, fcfs_metrics, threshold_metrics)

    logger.info("Simulation complete. Results written to: %s", out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
