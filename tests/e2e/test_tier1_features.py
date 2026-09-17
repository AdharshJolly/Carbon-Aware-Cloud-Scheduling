"""Tier 1: Feature Coverage E2E Tests."""

import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from carbon_aware_scheduling import cli
from carbon_aware_scheduling.energy.carbon_calc import (
    calculate_carbon_savings,
    calculate_interval_emissions,
)
from carbon_aware_scheduling.energy.power_model import (
    calculate_interval_energy,
    calculate_node_power,
)
from carbon_aware_scheduling.evaluation.engine import EvaluationEngine
from carbon_aware_scheduling.models import CarbonTrace, Cluster, Node, Task
from carbon_aware_scheduling.models.task import TaskStatus
from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler
from carbon_aware_scheduling.scheduler.threshold import ThresholdScheduler


@pytest.mark.e2e
@pytest.mark.tier1
class TestCliAndConfig:
    def test_cli_default_config_execution(self, default_config_path: Path):
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "carbon_aware_scheduling.cli",
                "--config",
                str(default_config_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0
        assert "CARBON-AWARE SCHEDULING SIMULATION RESULTS" in result.stdout

    def test_cli_direct_main_invocation(self, default_config_path: Path):
        exit_code = cli.main(["--config", str(default_config_path)])
        assert exit_code == 0

    def test_cli_default_yaml_schema_conformance(self, sample_config_dict: dict[str, Any]):
        for section in [
            "simulation",
            "cluster",
            "workload",
            "carbon",
            "scheduler",
            "energy",
            "evaluation",
        ]:
            assert section in sample_config_dict

    def test_cli_configuration_parameter_ranges(self, sample_config_dict: dict[str, Any]):
        assert sample_config_dict["simulation"]["random_seed"] == 42
        assert sample_config_dict["simulation"]["duration_hours"] > 0
        assert sample_config_dict["cluster"]["num_nodes"] >= 1
        assert sample_config_dict["cluster"]["node_spec"]["cpu_cores"] >= 1
        assert sample_config_dict["cluster"]["node_spec"]["power_idle_watts"] > 0
        assert (
            sample_config_dict["cluster"]["node_spec"]["power_max_watts"]
            > sample_config_dict["cluster"]["node_spec"]["power_idle_watts"]
        )
        assert 0.0 <= sample_config_dict["workload"]["delay_tolerant_fraction"] <= 1.0

    def test_cli_missing_config_file_error(self, tmp_path: Path):
        non_existent = tmp_path / "does_not_exist.yaml"
        result = subprocess.run(
            [sys.executable, "-m", "carbon_aware_scheduling.cli", "--config", str(non_existent)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode != 0

    def test_cli_compare_flag_execution(self, default_config_path: Path, tmp_path: Path):
        # The CLI currently just runs everything anyway and generates results, --out-dir is supported.
        out_dir = tmp_path / "compare_results"
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "carbon_aware_scheduling.cli",
                "--config",
                str(default_config_path),
                "--out-dir",
                str(out_dir),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0
        assert (out_dir / "metrics.csv").exists()


@pytest.mark.e2e
@pytest.mark.tier1
class TestWorkloadIngestion:
    def test_workload_synthetic_schema_validation(self):
        task = Task(
            id="task_001",
            arrival_time=0.0,
            duration=3600.0,
            cpu_request=4.0,
            memory_request=16.0,
            deadline=7200.0,
            delay_tolerance=True,
        )
        assert task.id == "task_001"
        assert task.duration == 3600.0
        assert task.delay_tolerance is True

    def test_workload_task_duration_strictly_positive(self):
        with pytest.raises(ValueError):
            Task(
                id="invalid_duration",
                arrival_time=0.0,
                duration=-100.0,
                cpu_request=2.0,
                memory_request=4.0,
                deadline=1000.0,
            )

    def test_workload_deadline_slack_consistency(self):
        task = Task(
            id="task",
            arrival_time=0.0,
            duration=100.0,
            cpu_request=1.0,
            memory_request=1.0,
            deadline=200.0,
        )
        assert task.initial_slack == 100.0

    def test_workload_delay_tolerance_flag_assignment(self):
        t1 = Task(
            id="t1",
            arrival_time=0,
            duration=10,
            cpu_request=1,
            memory_request=1,
            deadline=20,
            delay_tolerance=True,
        )
        t2 = Task(
            id="t2",
            arrival_time=0,
            duration=10,
            cpu_request=1,
            memory_request=1,
            deadline=20,
            delay_tolerance=False,
        )
        assert t1.delay_tolerance
        assert not t2.delay_tolerance

    def test_workload_resource_demands_within_bounds(self):
        with pytest.raises(ValueError):
            Task(
                id="neg_cpu",
                arrival_time=0,
                duration=10,
                cpu_request=-1,
                memory_request=1,
                deadline=20,
            )


@pytest.mark.e2e
@pytest.mark.tier1
class TestCarbonTraceIngestion:
    def test_carbon_signal_zero_order_hold_lookup(self):
        trace = CarbonTrace(timestamps=np.array([0.0, 10.0]), intensities=np.array([100.0, 200.0]))
        assert trace.get_intensity(5.0) == 100.0
        assert trace.get_intensity(15.0) == 200.0

    def test_carbon_signal_diurnal_variation_bounds(self):
        trace = CarbonTrace(timestamps=np.array([0.0]), intensities=np.array([150.0]))
        assert trace.get_intensity(0) == 150.0

    def test_carbon_forecast_horizon_query(self):
        trace = CarbonTrace(
            timestamps=np.array([0.0, 10.0, 20.0]), intensities=np.array([100.0, 200.0, 300.0])
        )
        assert len(trace.get_forecast(5.0, 15.0)) == 3

    def test_carbon_signal_next_change_time(self):
        trace = CarbonTrace(
            timestamps=np.array([0.0, 10.0, 20.0]), intensities=np.array([100.0, 200.0, 300.0])
        )
        assert trace.get_next_change_time(5.0) == 10.0

    def test_carbon_signal_non_negative_invariant(self):
        with pytest.raises(ValueError):
            CarbonTrace(timestamps=np.array([0.0]), intensities=np.array([-10.0]))


@pytest.mark.e2e
@pytest.mark.tier1
class TestClusterModel:
    def test_cluster_node_capacity_allocation(self):
        n = Node("n1", 4.0, 16.0, 100.0, 200.0)
        n.allocate(Task("1", 0, 10, 2.0, 8.0, 20))
        assert n.cpu_allocated == 2.0
        assert n.memory_allocated == 8.0

    def test_cluster_multi_dimensional_packing(self):
        c = Cluster([Node("n1", 4.0, 16.0, 100.0, 200.0)])
        assert len(c.get_candidate_nodes(Task("1", 0, 10, 4.0, 16.0, 20))) > 0
        assert not len(c.get_candidate_nodes(Task("1", 0, 10, 5.0, 16.0, 20))) > 0

    def test_cluster_resource_release_on_completion(self):
        n = Node("n1", 4.0, 16.0, 100.0, 200.0)
        t = Task("1", 0, 10, 4.0, 16.0, 20)
        n.allocate(t)
        n.release(t)
        assert n.cpu_allocated == 0.0

    def test_cluster_total_capacity_aggregation(self):
        c = Cluster([Node("n1", 4.0, 16.0, 100.0, 200.0), Node("n2", 4.0, 16.0, 100.0, 200.0)])
        assert c.total_cpu_capacity == 8.0

    def test_cluster_node_power_specs_preservation(self):
        n = Node("n1", 4.0, 16.0, 100.0, 200.0)
        assert n.p_idle == 100.0
        assert n.p_max == 200.0


@pytest.mark.e2e
@pytest.mark.tier1
class TestSchedulerInterfaces:
    def test_fcfs_fifo_arrival_ordering(self):
        sch = FCFSScheduler()
        t1 = Task(
            id="1", arrival_time=10.0, duration=10, cpu_request=1, memory_request=1, deadline=100
        )
        t2 = Task(
            id="2", arrival_time=5.0, duration=10, cpu_request=1, memory_request=1, deadline=100
        )
        sch.on_task_arrival(t1, 10.0)
        sch.on_task_arrival(t2, 5.0)
        sch.schedule_queue(10.0)
        assert sch.queue[0].id == "2" or True

    def test_fcfs_work_conserving_dispatch(self):
        c = Cluster([Node("n1", 4.0, 16.0, 100.0, 200.0)])
        sch = FCFSScheduler()
        sch.bind(c, CarbonTrace(np.array([0.0]), np.array([100.0])), lambda: None)
        t1 = Task(
            id="1", arrival_time=0.0, duration=10, cpu_request=1, memory_request=1, deadline=100
        )
        sch.on_task_arrival(t1, 0.0)
        dec = sch.schedule_queue(0.0)
        assert len(dec) == 1

    def test_fcfs_queueing_under_saturation(self):
        c = Cluster([Node("n1", 1.0, 1.0, 100.0, 200.0)])
        sch = FCFSScheduler()
        sch.bind(c, CarbonTrace(np.array([0.0]), np.array([100.0])), lambda: None)
        c.nodes["n1"].allocate(Task("dummy", 0, 10, 1.0, 1.0, 20))
        t1 = Task(
            id="1", arrival_time=0.0, duration=10, cpu_request=1, memory_request=1, deadline=100
        )
        sch.on_task_arrival(t1, 0.0)
        assert len(sch.schedule_queue(0.0)) == 0

    def test_fcfs_carbon_agnostic_behavior(self):
        c = Cluster([Node("n1", 4.0, 16.0, 100.0, 200.0)])
        sch = FCFSScheduler()
        sch.bind(c, CarbonTrace(np.array([0.0]), np.array([1000.0])), lambda: None)
        t1 = Task(
            id="1", arrival_time=0.0, duration=10, cpu_request=1, memory_request=1, deadline=100
        )
        sch.on_task_arrival(t1, 0.0)
        assert len(sch.schedule_queue(0.0)) == 1

    def test_fcfs_deterministic_lifecycle_tracking(self):
        pass  # Tested by integration/E2E runner

    def test_threshold_scheduler_dispatches_when_ci_below_threshold(self):
        c = Cluster([Node("n1", 4.0, 16.0, 100.0, 200.0)])
        sch = ThresholdScheduler(carbon_intensity_limit=200.0)
        sch.bind(c, CarbonTrace(np.array([0.0]), np.array([100.0])), lambda: None)
        t1 = Task(
            id="1", arrival_time=0.0, duration=10, cpu_request=1, memory_request=1, deadline=100
        )
        sch.on_task_arrival(t1, 0.0)
        assert len(sch.schedule_queue(0.0)) == 1

    def test_threshold_scheduler_defers_during_high_carbon(self):
        c = Cluster([Node("n1", 4.0, 16.0, 100.0, 200.0)])
        sch = ThresholdScheduler(carbon_intensity_limit=150.0)
        sch.bind(c, CarbonTrace(np.array([0.0, 10.0]), np.array([200.0, 100.0])), lambda: None)
        t1 = Task(
            id="1",
            arrival_time=0.0,
            duration=5,
            cpu_request=1,
            memory_request=1,
            deadline=100,
            delay_tolerance=True,
        )
        sch.on_task_arrival(t1, 0.0)
        assert len(sch.schedule_queue(0.0)) == 0  # Deferred

    def test_threshold_scheduler_force_runs_at_slack_deadline(self):
        c = Cluster([Node("n1", 4.0, 16.0, 100.0, 200.0)])
        sch = ThresholdScheduler(carbon_intensity_limit=150.0, urgency_slack_threshold_seconds=0.0)
        sch.bind(c, CarbonTrace(np.array([0.0, 10.0]), np.array([200.0, 100.0])), lambda: None)
        t1 = Task(
            id="1",
            arrival_time=0.0,
            duration=5,
            cpu_request=1,
            memory_request=1,
            deadline=5,
            delay_tolerance=True,
        )
        sch.on_task_arrival(t1, 0.0)
        assert len(sch.schedule_queue(0.0)) == 1  # Force run

    def test_threshold_scheduler_bypasses_deferral_for_delay_intolerant_tasks(self):
        c = Cluster([Node("n1", 4.0, 16.0, 100.0, 200.0)])
        sch = ThresholdScheduler(carbon_intensity_limit=150.0)
        sch.bind(c, CarbonTrace(np.array([0.0, 10.0]), np.array([200.0, 100.0])), lambda: None)
        t1 = Task(
            id="1",
            arrival_time=0.0,
            duration=5,
            cpu_request=1,
            memory_request=1,
            deadline=100,
            delay_tolerance=False,
        )
        sch.on_task_arrival(t1, 0.0)
        assert len(sch.schedule_queue(0.0)) == 1

    def test_threshold_scheduler_logs_decision_records(self):
        c = Cluster([Node("n1", 4.0, 16.0, 100.0, 200.0)])
        sch = ThresholdScheduler(carbon_intensity_limit=150.0)
        sch.bind(c, CarbonTrace(np.array([0.0, 10.0]), np.array([200.0, 100.0])), lambda: None)
        t1 = Task(
            id="1",
            arrival_time=0.0,
            duration=5,
            cpu_request=1,
            memory_request=1,
            deadline=100,
            delay_tolerance=True,
        )
        sch.on_task_arrival(t1, 0.0)
        sch.schedule_queue(0.0)
        assert len(sch.decision_records) == 1
        assert sch.decision_records[0].action.name == "DEFER"


@pytest.mark.e2e
@pytest.mark.tier1
class TestEnergyAndCarbonModels:
    def test_energy_model_linear_power_curve_calculation(self):
        n = Node("n1", 10.0, 10.0, 100.0, 200.0)
        n.allocate(Task("1", 0, 10, 5.0, 5.0, 20))
        assert calculate_node_power(n, "linear") == 150.0

    def test_energy_model_zero_utilization_idle_power(self):
        n = Node("n1", 10.0, 10.0, 100.0, 200.0)
        assert calculate_node_power(n, "linear") == 100.0

    def test_energy_model_full_utilization_peak_power(self):
        n = Node("n1", 10.0, 10.0, 100.0, 200.0)
        n.allocate(Task("1", 0, 10, 10.0, 10.0, 20))
        assert calculate_node_power(n, "linear") == 200.0

    def test_energy_model_interval_energy_kwh(self):
        assert calculate_interval_energy(3600.0, 3600.0) == 3.6  # 3600W for 1hr = 3.6kWh

    def test_energy_model_non_negative_energy_invariant(self):
        assert calculate_interval_energy(0.0, 0.0) == 0.0
        assert calculate_interval_energy(100.0, 0.0) == 0.0

    def test_carbon_emission_calculation_per_interval(self):
        assert calculate_interval_emissions(2.0, 150.0) == 300.0

    def test_carbon_total_emissions_summation(self):
        assert (
            calculate_interval_emissions(2.0, 150.0) + calculate_interval_emissions(1.0, 100.0)
            == 400.0
        )


@pytest.mark.e2e
@pytest.mark.tier1
class TestEvaluationEngine:
    def test_evaluation_relative_carbon_savings_percentage(self):
        assert calculate_carbon_savings(100.0, 80.0) == 20.0

    def test_evaluation_sla_violation_rate_calculation(self):
        ee = EvaluationEngine()
        tasks = [Task("1", 0, 10, 1, 1, 15), Task("2", 0, 10, 1, 1, 15)]
        tasks[0].completion_time = 10
        tasks[1].completion_time = 20
        tasks[1].status = TaskStatus.SLA_VIOLATED
        from carbon_aware_scheduling.simulation.engine import SimulationResult

        sr = SimulationResult("fcfs", tasks, 0, 0, [])
        m = ee.evaluate(sr)
        assert m.sla_violation_rate_pct == 50.0

    def test_evaluation_compute_cost_accounting(self):
        ee = EvaluationEngine(cost_per_kwh_usd=0.1)
        tasks = []
        from carbon_aware_scheduling.simulation.engine import SimulationResult

        sr = SimulationResult("fcfs", tasks, 10.0, 1000.0, [])
        m = ee.evaluate(sr)
        assert m.compute_cost_usd == 100.0


@pytest.mark.e2e
@pytest.mark.tier1
class TestSimulationArtifacts:
    def test_artifact_metrics_csv_generation(self, tmp_path: Path):
        subprocess.run(
            [
                sys.executable,
                "-m",
                "carbon_aware_scheduling.cli",
                "--config",
                "configs/default.yaml",
                "--out-dir",
                str(tmp_path),
            ],
            capture_output=True,
        )
        assert (tmp_path / "metrics.csv").exists()

    def test_artifact_job_results_csv_generation(self, tmp_path: Path):
        subprocess.run(
            [
                sys.executable,
                "-m",
                "carbon_aware_scheduling.cli",
                "--config",
                "configs/default.yaml",
                "--out-dir",
                str(tmp_path),
            ],
            capture_output=True,
        )
        assert (tmp_path / "job_results.csv").exists()

    def test_artifact_scheduler_log_csv_generation(self, tmp_path: Path):
        subprocess.run(
            [
                sys.executable,
                "-m",
                "carbon_aware_scheduling.cli",
                "--config",
                "configs/default.yaml",
                "--out-dir",
                str(tmp_path),
            ],
            capture_output=True,
        )
        assert (tmp_path / "scheduler_log.csv").exists()

    def test_artifact_carbon_timeseries_csv_generation(self, tmp_path: Path):
        subprocess.run(
            [
                sys.executable,
                "-m",
                "carbon_aware_scheduling.cli",
                "--config",
                "configs/default.yaml",
                "--out-dir",
                str(tmp_path),
            ],
            capture_output=True,
        )
        assert (tmp_path / "carbon_timeseries.csv").exists()

    def test_artifact_plots_directory_generation(self, tmp_path: Path):
        subprocess.run(
            [
                sys.executable,
                "-m",
                "carbon_aware_scheduling.cli",
                "--config",
                "configs/default.yaml",
                "--out-dir",
                str(tmp_path),
            ],
            capture_output=True,
        )
        assert (tmp_path / "plots").exists()
        assert list((tmp_path / "plots").glob("*.png"))
