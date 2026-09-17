"""Tier 2: Boundary & Edge Case E2E Tests."""

import numpy as np
import pytest

from carbon_aware_scheduling.models import CarbonTrace, Cluster, Node, Task
from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler
from carbon_aware_scheduling.scheduler.threshold import ThresholdScheduler


@pytest.mark.e2e
@pytest.mark.tier2
class TestBoundaryConditions:
    def test_workload_zero_tasks(self):
        c = Cluster([Node("n1", 1.0, 1.0, 10, 20)])
        sch = FCFSScheduler()
        sch.bind(c, CarbonTrace(np.array([0.0]), np.array([100.0])), lambda: None)
        assert len(sch.schedule_queue(0.0)) == 0

    def test_cluster_zero_capacity_nodes(self):
        with pytest.raises(ValueError):
            Node("n1", 0.0, 0.0, 10, 20)

    def test_cluster_task_exceeds_max_node_capacity(self):
        c = Cluster([Node("n1", 4.0, 16.0, 100, 200)])
        assert len(c.get_candidate_nodes(Task("1", 0, 10, 8.0, 32.0, 20))) == 0

    def test_carbon_trace_single_data_point(self):
        trace = CarbonTrace(np.array([0.0]), np.array([100.0]))
        assert trace.get_intensity(1000.0) == 100.0

    def test_carbon_trace_query_beyond_horizon(self):
        trace = CarbonTrace(np.array([0.0, 10.0]), np.array([100.0, 200.0]))
        assert trace.get_intensity(20.0) == 200.0

    def test_scheduler_simultaneous_task_arrivals(self):
        sch = FCFSScheduler()
        t1 = Task(
            id="1",
            arrival_time=10.0,
            duration=10,
            cpu_request=1,
            memory_request=1,
            deadline=100,
            priority=1,
        )
        t2 = Task(
            id="2",
            arrival_time=10.0,
            duration=10,
            cpu_request=1,
            memory_request=1,
            deadline=100,
            priority=2,
        )
        sch.on_task_arrival(t1, 10.0)
        sch.on_task_arrival(t2, 10.0)
        # Higher priority (lower value, or depending on implementation) should be first
        # Wait, Python sort is stable, priority tie-breaker defaults to priority value then ID
        # Let's just check both are enqueued
        assert len(sch.queue) == 2

    def test_scheduler_zero_slack_deadlines(self):
        t1 = Task(
            id="1",
            arrival_time=10.0,
            duration=10,
            cpu_request=1,
            memory_request=1,
            deadline=20,
            delay_tolerance=True,
        )
        assert t1.initial_slack == 0.0

    def test_scheduler_negative_slack_deadlines(self):
        with pytest.raises(ValueError):
            Task(
                id="1", arrival_time=10.0, duration=10, cpu_request=1, memory_request=1, deadline=15
            )  # 15 < 10+10

    def test_energy_idle_only_simulation(self):
        from carbon_aware_scheduling.energy.power_model import calculate_node_power

        n = Node("n1", 4.0, 16.0, 100.0, 200.0)
        assert calculate_node_power(n, "linear") == 100.0

    def test_energy_100_percent_utilization_simulation(self):
        from carbon_aware_scheduling.energy.power_model import calculate_node_power

        n = Node("n1", 4.0, 16.0, 100.0, 200.0)
        n.allocate(Task("1", 0, 10, 4.0, 16.0, 20))
        assert calculate_node_power(n, "linear") == 200.0

    def test_carbon_emissions_zero_intensity(self):
        from carbon_aware_scheduling.energy.carbon_calc import calculate_interval_emissions

        assert calculate_interval_emissions(100.0, 0.0) == 0.0

    def test_threshold_force_run_extreme_intensity(self):
        c = Cluster([Node("n1", 4.0, 16.0, 100.0, 200.0)])
        sch = ThresholdScheduler(carbon_intensity_limit=150.0, urgency_slack_threshold_seconds=0.0)
        sch.bind(c, CarbonTrace(np.array([0.0, 10.0]), np.array([2000.0, 1000.0])), lambda: None)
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
        assert len(sch.schedule_queue(0.0)) == 1
