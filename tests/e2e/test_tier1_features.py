"""Tier 1: Feature Coverage E2E Tests (>=5 tests per core feature).

Derives tests strictly from specifications in ORIGINAL_REQUEST.md, PROJECT.md,
and Carbon_Aware_Scheduling.docx. Tests target public entry points and interfaces.
Tests for features pending implementation in M1B-M1E are annotated with descriptive
pytest skips.
"""

import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from carbon_aware_scheduling import cli
from carbon_aware_scheduling.models import CarbonTrace, Cluster, Node, Task


# ==============================================================================
# Feature 1: CLI & Configuration Engine (SSOT §10.1, PROJECT.md Feature 18)
# ==============================================================================
@pytest.mark.e2e
@pytest.mark.tier1
class TestCliAndConfig:
    """Requirement-driven tests for CLI invocation and YAML configuration parsing."""

    def test_cli_default_config_execution(self, default_config_path: Path):
        """Verify CLI entry point runs cleanly with default.yaml configuration."""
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
        assert result.returncode == 0, f"CLI execution failed: {result.stderr}"
        assert "CARBON-AWARE SCHEDULING SIMULATION RESULTS" in result.stdout

    def test_cli_direct_main_invocation(self, default_config_path: Path):
        """Verify direct Python main() function invocation returns exit code 0."""
        exit_code = cli.main(["--config", str(default_config_path)])
        assert exit_code == 0

    def test_cli_default_yaml_schema_conformance(self, sample_config_dict: dict[str, Any]):
        """Verify default.yaml contains all 7 mandatory configuration sections."""
        required_sections = [
            "simulation",
            "cluster",
            "workload",
            "carbon",
            "scheduler",
            "energy",
            "evaluation",
        ]
        for section in required_sections:
            assert section in sample_config_dict, f"Missing mandatory config section: {section}"

    def test_cli_configuration_parameter_ranges(self, sample_config_dict: dict[str, Any]):
        """Verify parameter bounds in default configuration adhere to specification."""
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

    @pytest.mark.skip(
        reason="Pending M1E: CLI argument parsing for non-existent config file handling"
    )
    def test_cli_missing_config_file_error(self, tmp_path: Path):
        """Verify CLI reports non-zero error when non-existent config path is passed."""
        non_existent = tmp_path / "does_not_exist.yaml"
        result = subprocess.run(
            [sys.executable, "-m", "carbon_aware_scheduling.cli", "--config", str(non_existent)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode != 0

    @pytest.mark.skip(reason="Pending M1E: CLI --compare argument implementation")
    def test_cli_compare_flag_execution(self, default_config_path: Path, tmp_path: Path):
        """Verify CLI supports --compare flag for comparative evaluation."""
        out_dir = tmp_path / "compare_results"
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "carbon_aware_scheduling.cli",
                "--compare",
                str(default_config_path),
                str(default_config_path),
                "--out-dir",
                str(out_dir),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0


# ==============================================================================
# Feature 2: Workload Ingestion & Schema Alignment (SSOT §5.3, §6.1)
# ==============================================================================
@pytest.mark.e2e
@pytest.mark.tier1
class TestWorkloadIngestion:
    """Requirement-driven tests for Task domain model and synthetic workload schema."""

    def test_workload_synthetic_schema_validation(self):
        """Verify synthetic workload generator creates tasks with all canonical fields."""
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
        assert task.initial_slack == 3600.0
        assert task.delay_tolerance is True

    def test_workload_task_duration_strictly_positive(self):
        """Verify Task schema rejects non-positive duration (duration <= 0)."""
        with pytest.raises(ValueError, match="duration"):
            Task(
                id="invalid_duration",
                arrival_time=0.0,
                duration=-100.0,
                cpu_request=2.0,
                memory_request=4.0,
                deadline=1000.0,
            )

    def test_workload_deadline_slack_consistency(self):
        """Verify Task schema rejects deadline earlier than arrival_time + duration."""
        with pytest.raises(ValueError, match="deadline"):
            Task(
                id="invalid_deadline",
                arrival_time=100.0,
                duration=500.0,
                cpu_request=2.0,
                memory_request=4.0,
                deadline=550.0,  # 550 < 100 + 500 = 600
            )

    def test_workload_delay_tolerance_flag_assignment(self):
        """Verify delay_tolerance correctly controls remaining slack calculation."""
        batch_task = Task(
            id="batch_01",
            arrival_time=0.0,
            duration=1800.0,
            cpu_request=2.0,
            memory_request=4.0,
            deadline=5400.0,
            delay_tolerance=True,
        )
        assert batch_task.remaining_slack(current_time=1000.0) == 2600.0

    def test_workload_resource_demands_within_bounds(self):
        """Verify Task rejects zero or negative CPU core requests."""
        with pytest.raises(ValueError, match="cpu_request"):
            Task(
                id="zero_cpu",
                arrival_time=0.0,
                duration=1800.0,
                cpu_request=0.0,
                memory_request=4.0,
                deadline=3600.0,
            )


# ==============================================================================
# Feature 3: Carbon Signal & Forecast Engine (SSOT §5.2, PROJECT.md Feature 6)
# ==============================================================================
@pytest.mark.e2e
@pytest.mark.tier1
class TestCarbonSignalEngine:
    """Requirement-driven tests for CarbonTrace lookup, bounds, and forecasts."""

    def test_carbon_signal_zero_order_hold_lookup(self):
        """Verify step-wise constant lookup maintains intensity within half-hour intervals."""
        times = np.array([0.0, 1800.0, 3600.0])
        intensities = np.array([150.0, 220.0, 180.0])
        trace = CarbonTrace(timestamps=times, intensities=intensities)

        assert trace.get_intensity(0.0) == 150.0
        assert trace.get_intensity(900.0) == 150.0
        assert trace.get_intensity(1799.0) == 150.0
        assert trace.get_intensity(1800.0) == 220.0

    def test_carbon_signal_diurnal_variation_bounds(self):
        """Verify min and max intensities match configured bounds."""
        times = np.array([0.0, 1800.0, 3600.0])
        intensities = np.array([120.0, 320.0, 200.0])
        trace = CarbonTrace(timestamps=times, intensities=intensities)

        assert trace.min_intensity() == 120.0
        assert trace.max_intensity() == 320.0

    def test_carbon_forecast_horizon_query(self):
        """Verify get_forecast returns future (time, intensity) pairs within horizon."""
        times = np.array([0.0, 1800.0, 3600.0, 5400.0])
        intensities = np.array([150.0, 200.0, 250.0, 180.0])
        trace = CarbonTrace(timestamps=times, intensities=intensities)

        forecast = trace.get_forecast(current_time=1000.0, horizon_seconds=3600.0)
        assert len(forecast) >= 1
        assert forecast[0] == (0.0, 150.0)
        assert (1800.0, 200.0) in forecast
        assert (3600.0, 250.0) in forecast

    def test_carbon_signal_next_change_time(self):
        """Verify get_next_change_time accurately returns next interval boundary."""
        times = np.array([0.0, 1800.0, 3600.0])
        intensities = np.array([150.0, 200.0, 250.0])
        trace = CarbonTrace(timestamps=times, intensities=intensities)

        assert trace.get_next_change_time(current_time=500.0) == 1800.0
        assert trace.get_next_change_time(current_time=1800.0) == 3600.0

    def test_carbon_signal_non_negative_invariant(self):
        """Verify carbon intensity invariant CI >= 0 is enforced."""
        times = np.array([0.0, 1800.0])
        intensities = np.array([-50.0, 100.0])
        with pytest.raises(ValueError, match="negative"):
            CarbonTrace(timestamps=times, intensities=intensities)


# ==============================================================================
# Feature 4: Cluster Resource Model & Allocation (SSOT §3, §6.1)
# ==============================================================================
@pytest.mark.e2e
@pytest.mark.tier1
class TestClusterResourceModel:
    """Requirement-driven tests for Node and Cluster multi-dimensional packing."""

    def test_cluster_node_capacity_allocation(self):
        """Verify node accommodates task and updates allocated resources."""
        node = Node(id="node_1", cpu_capacity=16.0, memory_capacity=64.0, p_idle=100.0, p_max=250.0)
        task = Task(
            id="t1",
            arrival_time=0.0,
            duration=100.0,
            cpu_request=4.0,
            memory_request=16.0,
            deadline=200.0,
        )

        assert node.can_accommodate(task) is True
        node.allocate(task)
        assert node.cpu_allocated == 4.0
        assert node.memory_allocated == 16.0
        assert node.cpu_utilization == 0.25

    def test_cluster_multi_dimensional_packing(self):
        """Verify node rejects task if memory is insufficient even if CPU is available."""
        node = Node(id="node_1", cpu_capacity=16.0, memory_capacity=16.0, p_idle=100.0, p_max=250.0)
        task = Task(
            id="t_mem_heavy",
            arrival_time=0.0,
            duration=100.0,
            cpu_request=2.0,
            memory_request=32.0,
            deadline=200.0,
        )

        assert node.can_accommodate(task) is False

    def test_cluster_resource_release_on_completion(self):
        """Verify node restores capacity when task is released."""
        node = Node(id="node_1", cpu_capacity=16.0, memory_capacity=64.0, p_idle=100.0, p_max=250.0)
        task = Task(
            id="t1",
            arrival_time=0.0,
            duration=100.0,
            cpu_request=8.0,
            memory_request=32.0,
            deadline=200.0,
        )

        node.allocate(task)
        assert node.cpu_allocated == 8.0
        node.release(task)
        assert node.cpu_allocated == 0.0
        assert node.memory_allocated == 0.0

    def test_cluster_total_capacity_aggregation(self):
        """Verify cluster correctly sums total capacity across all member nodes."""
        n1 = Node(id="n1", cpu_capacity=16.0, memory_capacity=64.0, p_idle=100.0, p_max=250.0)
        n2 = Node(id="n2", cpu_capacity=32.0, memory_capacity=128.0, p_idle=150.0, p_max=400.0)
        cluster = Cluster(nodes={"n1": n1, "n2": n2})

        assert cluster.total_cpu_capacity == 48.0
        assert cluster.total_memory_capacity == 192.0

    def test_cluster_node_power_specs_preservation(self):
        """Verify node preserves idle and peak power specifications."""
        node = Node(
            id="n1",
            cpu_capacity=16.0,
            memory_capacity=64.0,
            p_idle=100.0,
            p_max=250.0,
            region="UK-South",
        )
        assert node.p_idle == 100.0
        assert node.p_max == 250.0
        assert node.region == "UK-South"


# ==============================================================================
# Feature 5: FCFS Baseline Scheduler (SSOT §7.1, Table 62)
# ==============================================================================
@pytest.mark.e2e
@pytest.mark.tier1
class TestFCFSScheduler:
    """Requirement-driven tests for FCFS carbon-agnostic baseline policy."""

    @pytest.mark.skip(reason="Pending M1C: FCFSScheduler implementation")
    def test_fcfs_fifo_arrival_ordering(self):
        """Verify FCFS dispatches tasks strictly in FIFO arrival order."""
        pass

    @pytest.mark.skip(reason="Pending M1C: FCFSScheduler implementation")
    def test_fcfs_work_conserving_dispatch(self):
        """Verify FCFS dispatches immediately when cluster capacity is available."""
        pass

    @pytest.mark.skip(reason="Pending M1C: FCFSScheduler implementation")
    def test_fcfs_queueing_under_saturation(self):
        """Verify FCFS queues tasks when cluster capacity is fully exhausted."""
        pass

    @pytest.mark.skip(reason="Pending M1C: FCFSScheduler implementation")
    def test_fcfs_carbon_agnostic_behavior(self):
        """Verify FCFS dispatches during peak carbon intensity without deferral."""
        pass

    @pytest.mark.skip(reason="Pending M1C: FCFSScheduler implementation")
    def test_fcfs_deterministic_lifecycle_tracking(self):
        """Verify completed tasks satisfy arrival_time <= start_time <= completion_time."""
        pass


# ==============================================================================
# Feature 6: Threshold Carbon-Aware Scheduler (SSOT §7.2, Table 62)
# ==============================================================================
@pytest.mark.e2e
@pytest.mark.tier1
class TestThresholdScheduler:
    """Requirement-driven tests for Threshold carbon-aware scheduling policy."""

    @pytest.mark.skip(reason="Pending M1C: ThresholdScheduler implementation")
    def test_threshold_scheduler_dispatches_when_ci_below_threshold(self):
        """Verify immediate dispatch when current CI <= threshold theta."""
        pass

    @pytest.mark.skip(reason="Pending M1C: ThresholdScheduler implementation")
    def test_threshold_scheduler_defers_during_high_carbon(self):
        """Verify deferral when current CI > threshold theta and lower slot exists."""
        pass

    @pytest.mark.skip(reason="Pending M1C: ThresholdScheduler implementation")
    def test_threshold_scheduler_force_runs_at_slack_deadline(self):
        """Verify force-run dispatch occurs at t_force = deadline - duration."""
        pass

    @pytest.mark.skip(reason="Pending M1C: ThresholdScheduler implementation")
    def test_threshold_scheduler_bypasses_deferral_for_delay_intolerant_tasks(self):
        """Verify tasks with delay_tolerance=False are dispatched immediately."""
        pass

    @pytest.mark.skip(reason="Pending M1C: ThresholdScheduler implementation")
    def test_threshold_scheduler_logs_decision_records(self):
        """Verify all scheduling decisions (DEFER, FORCE_RUN, DISPATCH) are logged."""
        pass


# ==============================================================================
# Feature 7: Energy Model & Power Curves (SSOT §6.1, PROJECT.md Feature 7-8)
# ==============================================================================
@pytest.mark.e2e
@pytest.mark.tier1
class TestEnergyModel:
    """Requirement-driven tests for server power curves and energy integration."""

    @pytest.mark.skip(reason="Pending M1B: Energy model implementation")
    def test_energy_model_linear_power_curve_calculation(self):
        """Verify linear power formula P(u) = P_idle + (P_max - P_idle) * u."""
        pass

    @pytest.mark.skip(reason="Pending M1B: Energy model implementation")
    def test_energy_model_zero_utilization_idle_power(self):
        """Verify server draws exactly P_idle when utilization is 0.0."""
        pass

    @pytest.mark.skip(reason="Pending M1B: Energy model implementation")
    def test_energy_model_full_utilization_peak_power(self):
        """Verify server draws exactly P_max when utilization is 1.0."""
        pass

    @pytest.mark.skip(reason="Pending M1B: Energy model implementation")
    def test_energy_model_interval_energy_kwh(self):
        """Verify energy formula E = (P * delta_t) / 3,600,000 kWh."""
        pass

    @pytest.mark.skip(reason="Pending M1B: Energy model implementation")
    def test_energy_model_non_negative_energy_invariant(self):
        """Verify energy is strictly non-negative under all valid inputs."""
        pass


# ==============================================================================
# Feature 8: Carbon Emission & Evaluation Engine (SSOT §6.2, §9)
# ==============================================================================
@pytest.mark.e2e
@pytest.mark.tier1
class TestCarbonEmissionModel:
    """Requirement-driven tests for carbon calculation and multi-objective metrics."""

    @pytest.mark.skip(reason="Pending M1B: Carbon model implementation")
    def test_carbon_emission_calculation_per_interval(self):
        """Verify emissions formula CO2e = E * CI in gCO2e."""
        pass

    @pytest.mark.skip(reason="Pending M1B: Carbon model implementation")
    def test_carbon_total_emissions_summation(self):
        """Verify total cluster emissions equals sum of interval emissions."""
        pass

    @pytest.mark.skip(reason="Pending M1E: EvaluationEngine implementation")
    def test_evaluation_relative_carbon_savings_percentage(self):
        """Verify savings % = (Emissions_FCFS - Emissions_pi) / Emissions_FCFS * 100%."""
        pass

    @pytest.mark.skip(reason="Pending M1E: EvaluationEngine implementation")
    def test_evaluation_sla_violation_rate_calculation(self):
        """Verify SLA violation rate equals fraction of tasks with completion > deadline."""
        pass

    @pytest.mark.skip(reason="Pending M1E: EvaluationEngine implementation")
    def test_evaluation_compute_cost_accounting(self):
        """Verify compute core-hours and dollar cost proxies."""
        pass


# ==============================================================================
# Feature 9: Artifact Export & Visualizations (SSOT §10.2, PROJECT.md Feature 17)
# ==============================================================================
@pytest.mark.e2e
@pytest.mark.tier1
class TestArtifactsAndPlots:
    """Requirement-driven tests for result artifacts and headless Matplotlib plots."""

    @pytest.mark.skip(reason="Pending M1E: Simulation runner artifact export")
    def test_artifact_metrics_csv_generation(self, tmp_path: Path):
        """Verify metrics.csv is exported with all required summary columns."""
        pass

    @pytest.mark.skip(reason="Pending M1E: Simulation runner artifact export")
    def test_artifact_job_results_csv_generation(self, tmp_path: Path):
        """Verify job_results.csv records granular per-task lifecycle records."""
        pass

    @pytest.mark.skip(reason="Pending M1E: Simulation runner artifact export")
    def test_artifact_scheduler_log_csv_generation(self, tmp_path: Path):
        """Verify scheduler_log.csv records all scheduling decision audit events."""
        pass

    @pytest.mark.skip(reason="Pending M1E: Simulation runner artifact export")
    def test_artifact_carbon_timeseries_csv_generation(self, tmp_path: Path):
        """Verify carbon_timeseries.csv records aligned time-series telemetry."""
        pass

    @pytest.mark.skip(reason="Pending M1E: Visualization suite implementation")
    def test_artifact_plots_directory_generation(self, tmp_path: Path):
        """Verify headless Matplotlib plot generation produces valid PNG figures."""
        pass
