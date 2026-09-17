"""Tier 3: Policy & Configuration Combination E2E Tests."""

import numpy as np
import pytest

from carbon_aware_scheduling.models import CarbonTrace, Cluster, Node, Task
from carbon_aware_scheduling.scheduler.threshold import ThresholdScheduler
from carbon_aware_scheduling.simulation.engine import SimulationEngine


@pytest.mark.e2e
@pytest.mark.tier3
class TestPolicyCombinations:
    def test_fcfs_vs_threshold_flat_carbon_profile(self):
        # With flat carbon, Threshold should perform identical to FCFS
        tasks = [
            Task(
                id="1",
                arrival_time=0.0,
                duration=10,
                cpu_request=1,
                memory_request=1,
                deadline=100,
                delay_tolerance=True,
            )
        ]
        c1 = Cluster([Node("n1", 4.0, 16.0, 100, 200)])
        c2 = Cluster([Node("n1", 4.0, 16.0, 100, 200)])
        trace = CarbonTrace(np.array([0.0]), np.array([200.0]))

        from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler

        e1 = SimulationEngine(c1, trace, FCFSScheduler(), tasks, 100.0, "linear", 10.0, 42)
        r1 = e1.run()

        e2 = SimulationEngine(
            c2,
            trace,
            ThresholdScheduler(carbon_intensity_limit=150.0),
            tasks,
            100.0,
            "linear",
            10.0,
            42,
        )
        r2 = e2.run()

        # Both complete
        assert r1.completed_tasks == r2.completed_tasks == 1
        assert r1.total_carbon_gco2 == r2.total_carbon_gco2

    def test_threshold_extreme_low_limit_forces_deadline_runs(self):
        tasks = [
            Task(
                id="1",
                arrival_time=0.0,
                duration=10,
                cpu_request=1,
                memory_request=1,
                deadline=20,
                delay_tolerance=True,
            )
        ]
        c = Cluster([Node("n1", 4.0, 16.0, 100, 200)])
        trace = CarbonTrace(np.array([0.0, 10.0]), np.array([500.0, 400.0]))
        # Limit is 10, trace is 500/400. It will force run at t=10
        sch = ThresholdScheduler(carbon_intensity_limit=10.0, urgency_slack_threshold_seconds=0.0)
        e = SimulationEngine(c, trace, sch, tasks, 100.0, "linear", 10.0, 42)
        r = e.run()

        assert r.completed_tasks == 1
        assert r.sla_violated_tasks == 0

    def test_threshold_extreme_high_limit_behaves_like_fcfs(self):
        tasks = [
            Task(
                id="1",
                arrival_time=0.0,
                duration=10,
                cpu_request=1,
                memory_request=1,
                deadline=20,
                delay_tolerance=True,
            )
        ]
        c = Cluster([Node("n1", 4.0, 16.0, 100, 200)])
        trace = CarbonTrace(np.array([0.0, 10.0]), np.array([100.0, 200.0]))
        sch = ThresholdScheduler(carbon_intensity_limit=1000.0)
        e = SimulationEngine(c, trace, sch, tasks, 100.0, "linear", 10.0, 42)
        r = e.run()

        assert r.completed_tasks == 1
        assert sch.decision_records[0].action.name == "DISPATCH"
        assert (
            sch.decision_records[0].reason
            == "Clean grid: current CI 100.0 <= threshold 1000.0; dispatched"
        )
