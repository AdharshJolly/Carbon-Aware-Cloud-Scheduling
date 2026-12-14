"""Tier 4: Real-World Application Scenario E2E Tests."""

import copy

import numpy as np
import pytest

from carbon_aware_scheduling.evaluation.engine import EvaluationEngine
from carbon_aware_scheduling.models import CarbonTrace, Cluster, Node, Task
from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler
from carbon_aware_scheduling.scheduler.threshold import ThresholdScheduler
from carbon_aware_scheduling.simulation.engine import SimulationEngine


@pytest.fixture
def base_cluster():
    return Cluster(
        [
            Node(
                id=f"n{i}",
                cpu_capacity=32.0,
                memory_capacity=128.0,
                p_idle=150.0,
                p_max=400.0,
                region="GB",
            )
            for i in range(4)
        ]
    )


@pytest.mark.e2e
@pytest.mark.tier4
class TestRealWorldApplicationScenarios:
    def test_scenario_overnight_batch_analytics_etl(self, base_cluster):
        """Scenario 1: Overnight Batch Analytics ETL Workload."""
        # 50 heavy ETL tasks submitted in evening (hours 18-22, which is 64800 to 79200 seconds)
        tasks = []
        for i in range(50):
            tasks.append(
                Task(
                    id=f"etl-{i}",
                    arrival_time=64800.0 + (i * 200),
                    duration=3600.0,
                    cpu_request=8.0,
                    memory_request=32.0,
                    deadline=64800.0 + (i * 200) + 3600.0 + 36000.0,  # 10 hours slack
                    delay_tolerance=True,
                    region_constraints=["GB"],
                )
            )

        # Carbon trace: High evening (300) -> Low overnight (130)
        times = np.arange(0, 100000, 1800.0)
        intensities = np.where((times >= 64800) & (times <= 75600), 300.0, 130.0)
        trace = CarbonTrace(timestamps=times, intensities=intensities)

        # FCFS Baseline
        fcfs = FCFSScheduler()
        engine_fcfs = SimulationEngine(
            copy.deepcopy(base_cluster), trace, fcfs, tasks, 100000.0, "linear", 300.0, 42
        )
        res_fcfs = engine_fcfs.run()

        # Threshold (limit 150)
        threshold = ThresholdScheduler(carbon_intensity_limit=150.0)
        engine_thresh = SimulationEngine(
            copy.deepcopy(base_cluster), trace, threshold, tasks, 100000.0, "linear", 300.0, 42
        )
        res_thresh = engine_thresh.run()

        eval_engine = EvaluationEngine()
        metrics_fcfs, metrics_thresh = eval_engine.compare(res_fcfs, res_thresh)

        assert metrics_thresh.sla_violation_rate_pct == 0.0
        # Totals include unavoidable idle-node energy (accounting fix), so savings are
        # smaller than the old task-only figure (~14.8% now vs. an inflated >15%).
        assert metrics_thresh.carbon_savings_pct > 10.0

    def test_scenario_daytime_interactive_web_burst_peak(self, base_cluster):
        """Scenario 2: Daytime Interactive Web & Microservice Burst."""
        tasks = []
        for i in range(40):
            tasks.append(
                Task(
                    id=f"web-{i}",
                    arrival_time=43200.0 + (i * 100),
                    duration=300.0,
                    cpu_request=2.0,
                    memory_request=8.0,
                    deadline=43200.0 + (i * 100) + 300.0,  # ZERO SLACK
                    delay_tolerance=False,  # INTOLERANT
                    region_constraints=["GB"],
                )
            )

        # Grid: High carbon
        times = np.arange(0, 100000, 1800.0)
        intensities = np.full_like(times, 300.0)
        trace = CarbonTrace(timestamps=times, intensities=intensities)

        fcfs = FCFSScheduler()
        engine_fcfs = SimulationEngine(
            copy.deepcopy(base_cluster), trace, fcfs, tasks, 100000.0, "linear", 300.0, 42
        )
        res_fcfs = engine_fcfs.run()

        threshold = ThresholdScheduler(carbon_intensity_limit=100.0)  # threshold is lower than grid
        engine_thresh = SimulationEngine(
            copy.deepcopy(base_cluster), trace, threshold, tasks, 100000.0, "linear", 300.0, 42
        )
        res_thresh = engine_thresh.run()

        assert res_thresh.sla_violated_tasks == 0
        assert res_thresh.total_carbon_gco2 == pytest.approx(res_fcfs.total_carbon_gco2)

    def test_scenario_mixed_multitenant_cloud_datacenter(self, base_cluster):
        """Scenario 3: Mixed Multi-Tenant Cloud Datacenter."""
        tasks = []
        # Interactive
        for i in range(40):
            tasks.append(
                Task(
                    id=f"i-{i}",
                    arrival_time=i * 500,
                    duration=300,
                    cpu_request=4,
                    memory_request=16,
                    deadline=i * 500 + 300,
                    delay_tolerance=False,
                    region_constraints=["GB"],
                )
            )
        # ML
        for i in range(40):
            tasks.append(
                Task(
                    id=f"ml-{i}",
                    arrival_time=i * 500,
                    duration=3600,
                    cpu_request=8,
                    memory_request=32,
                    deadline=i * 500 + 3600 + 21600,
                    delay_tolerance=True,
                    region_constraints=["GB"],
                )
            )
        # Backup
        for i in range(20):
            tasks.append(
                Task(
                    id=f"bk-{i}",
                    arrival_time=i * 1000,
                    duration=7200,
                    cpu_request=2,
                    memory_request=8,
                    deadline=i * 1000 + 7200 + 43200,
                    delay_tolerance=True,
                    region_constraints=["GB"],
                )
            )

        times = np.arange(0, 100000, 1800.0)
        intensities = 200 + 100 * np.sin(times / 86400 * 2 * np.pi)
        trace = CarbonTrace(timestamps=times, intensities=intensities)

        fcfs = FCFSScheduler()
        engine_fcfs = SimulationEngine(
            copy.deepcopy(base_cluster), trace, fcfs, tasks, 100000.0, "linear", 300.0, 42
        )
        res_fcfs = engine_fcfs.run()

        threshold = ThresholdScheduler(carbon_intensity_limit=200.0)
        engine_thresh = SimulationEngine(
            copy.deepcopy(base_cluster), trace, threshold, tasks, 100000.0, "linear", 300.0, 42
        )
        res_thresh = engine_thresh.run()

        eval_engine = EvaluationEngine()
        metrics_fcfs, metrics_thresh = eval_engine.compare(res_fcfs, res_thresh)
        assert metrics_thresh.carbon_savings_pct > 0.0

    def test_scenario_grid_carbon_anomaly_spike_crisis(self, base_cluster):
        """Scenario 4: Grid Renewable Lull / Carbon Spike Crisis."""
        tasks = [
            Task(
                id=f"t-{i}",
                arrival_time=0.0,
                duration=3600.0,
                cpu_request=4.0,
                memory_request=16.0,
                deadline=3600.0 + 7200.0,
                delay_tolerance=True,
                region_constraints=["GB"],
            )
            for i in range(30)
        ]
        times = np.arange(0, 86400, 1800.0)
        # Spike stays high forever (from 120 -> 420)
        intensities = np.where(times < 3600, 120.0, 420.0)
        trace = CarbonTrace(timestamps=times, intensities=intensities)

        threshold = ThresholdScheduler(carbon_intensity_limit=150.0)
        engine_thresh = SimulationEngine(
            copy.deepcopy(base_cluster), trace, threshold, tasks, 86400.0, "linear", 300.0, 42
        )
        res_thresh = engine_thresh.run()

        # All tasks force run, no SLA violations, scheduler log captures force runs
        assert res_thresh.sla_violated_tasks == 0
        assert res_thresh.completed_tasks == 30

    def test_scenario_72hour_continuous_enterprise_simulation(self, base_cluster):
        """Scenario 5: 72-Hour Continuous Multi-Day Enterprise Run."""
        tasks = [
            Task(
                id=f"t-{i}",
                arrival_time=i * 1700.0,
                duration=3600.0,
                cpu_request=4.0,
                memory_request=16.0,
                deadline=i * 1700.0 + 3600.0 + 10800.0,
                delay_tolerance=True,
                region_constraints=["GB"],
            )
            for i in range(150)
        ]

        dur = 72 * 3600.0
        times = np.arange(0, dur + 3600, 1800.0)
        intensities = 200 + 100 * np.sin(times / 86400 * 2 * np.pi)
        trace = CarbonTrace(timestamps=times, intensities=intensities)

        threshold = ThresholdScheduler(carbon_intensity_limit=200.0)
        engine_thresh = SimulationEngine(
            copy.deepcopy(base_cluster), trace, threshold, tasks, dur, "linear", 300.0, 42
        )
        res_thresh = engine_thresh.run()

        assert res_thresh.completed_tasks == 150
