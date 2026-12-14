"""Comprehensive unit test suite for Milestone 1C Schedulers.

Verifies:
1. BaseScheduler contract, decision models, aliases, and lifecycle hooks.
2. FCFSScheduler FIFO arrival ordering, priority tie-breaking, capacity exhaustion,
   multi-resource packing, region filtering, and non-destructive scheduling.
3. ThresholdScheduler clean-grid dispatch, forecast search, lower-slot deferral,
   futility dispatch (rising/flat carbon), non-delay-tolerant bypass, FORCE_RUN
   urgency overrides, and autonomous wakeup calculations.
4. Boundary and edge conditions (empty queue, oversized tasks, cluster saturation,
   and floating-point tolerances).
"""

import numpy as np
import pytest

from carbon_aware_scheduling.models.carbon_trace import CarbonTrace
from carbon_aware_scheduling.models.cluster import Cluster
from carbon_aware_scheduling.models.node import Node
from carbon_aware_scheduling.models.task import Task, TaskStatus
from carbon_aware_scheduling.scheduler import (
    BaseScheduler,
    DecisionRecord,
    DecisionType,
    FCFSScheduler,
    SchedulingDecision,
    SchedulingDecisionRecord,
    ThresholdScheduler,
)


def create_mock_node(
    node_id: str = "node-1",
    cpu: float = 8.0,
    memory: float = 16.0,
    p_idle: float = 100.0,
    p_max: float = 250.0,
    region: str = "GB",
) -> Node:
    return Node(
        id=node_id,
        cpu_capacity=cpu,
        memory_capacity=memory,
        p_idle=p_idle,
        p_max=p_max,
        region=region,
    )


def create_mock_task(
    task_id: str = "task-1",
    arrival: float = 0.0,
    duration: float = 100.0,
    cpu: float = 2.0,
    memory: float = 4.0,
    deadline: float = 1000.0,
    delay_tolerance: bool = True,
    priority: int = 0,
    region: str = "GB",
) -> Task:
    return Task(
        id=task_id,
        arrival_time=arrival,
        duration=duration,
        cpu_request=cpu,
        memory_request=memory,
        deadline=deadline,
        delay_tolerance=delay_tolerance,
        priority=priority,
        region_constraints=[region],
    )


def create_mock_carbon_trace(
    timestamps: list[float] | None = None,
    intensities: list[float] | None = None,
) -> CarbonTrace:
    if timestamps is None:
        timestamps = [0.0, 1800.0, 3600.0, 5400.0, 7200.0]
    if intensities is None:
        intensities = [250.0, 150.0, 100.0, 300.0, 200.0]
    return CarbonTrace(
        timestamps=np.array(timestamps, dtype=np.float64),
        intensities=np.array(intensities, dtype=np.float64),
    )


# ==============================================================================
# 1. BaseScheduler & DecisionRecord Tests
# ==============================================================================


class TestBaseScheduler:
    """Tests for BaseScheduler contract, lifecycle hooks, and decision records."""

    def test_base_scheduler_cannot_instantiate_abstract(self) -> None:
        """Verify that BaseScheduler cannot be instantiated directly without implementing abstract methods."""
        with pytest.raises(TypeError, match="Can't instantiate abstract class"):
            BaseScheduler()  # type: ignore[abstract]

    def test_base_scheduler_bind_initializes_references(self) -> None:
        """Verify bind() attaches cluster, carbon trace, and trigger callback."""
        scheduler = FCFSScheduler()
        node = create_mock_node()
        cluster = Cluster([node])
        carbon = create_mock_carbon_trace()
        callback_called = False

        def mock_callback() -> None:
            nonlocal callback_called
            callback_called = True

        scheduler.bind(cluster, carbon, mock_callback)
        assert scheduler.cluster is cluster
        assert scheduler.carbon_trace is carbon
        assert scheduler.trigger_cb is mock_callback
        assert scheduler.trigger_dispatch_cb is mock_callback

        if scheduler.trigger_cb:
            scheduler.trigger_cb()
        assert callback_called is True

    def test_base_scheduler_on_task_arrival(self) -> None:
        """Verify on_task_arrival updates task status to QUEUED, appends to queue, and fires callback."""
        scheduler = FCFSScheduler()
        callback_fired = 0

        def trigger_hook() -> None:
            nonlocal callback_fired
            callback_fired += 1

        scheduler.bind(Cluster([create_mock_node()]), create_mock_carbon_trace(), trigger_hook)
        task = create_mock_task("t1")
        assert task.status == TaskStatus.SUBMITTED

        scheduler.on_task_arrival(task, current_time=10.0)
        assert task.status == TaskStatus.QUEUED
        assert task in scheduler.queue
        assert callback_fired == 1

        # Duplicate arrival should not duplicate in queue
        scheduler.on_task_arrival(task, current_time=12.0)
        assert len(scheduler.queue) == 1

    def test_base_scheduler_on_task_completion(self) -> None:
        """Verify on_task_completion removes task from queue and triggers callback."""
        scheduler = FCFSScheduler()
        callback_count = 0

        def trigger_hook() -> None:
            nonlocal callback_count
            callback_count += 1

        scheduler.bind(Cluster([create_mock_node()]), create_mock_carbon_trace(), trigger_hook)
        task = create_mock_task("t1")
        scheduler.on_task_arrival(task, current_time=0.0)
        assert len(scheduler.queue) == 1

        scheduler.on_task_completion(task, current_time=100.0)
        assert len(scheduler.queue) == 0
        assert callback_count == 2  # Once for arrival, once for completion

    def test_base_scheduler_select_node_sorting_and_region(self) -> None:
        """Verify select_node selects the lowest ID node and respects region constraints."""
        scheduler = FCFSScheduler()
        node_b = create_mock_node("node-b", cpu=8.0, region="GB")
        node_a = create_mock_node("node-a", cpu=8.0, region="GB")
        node_c = create_mock_node("node-c", cpu=8.0, region="US")
        cluster = Cluster([node_b, node_a, node_c])
        scheduler.bind(cluster, create_mock_carbon_trace())

        # GB task should pick node-a (lexicographical minimum between node-a and node-b)
        task_gb = create_mock_task("t-gb", cpu=2.0, region="GB")
        selected = scheduler.select_node(task_gb)
        assert selected is not None
        assert selected.id == "node-a"

        # US task should pick node-c
        task_us = create_mock_task("t-us", cpu=2.0, region="US")
        selected_us = scheduler.select_node(task_us)
        assert selected_us is not None
        assert selected_us.id == "node-c"

        # FR task has no matching candidate
        task_fr = create_mock_task("t-fr", cpu=2.0, region="FR")
        assert scheduler.select_node(task_fr) is None

    def test_base_scheduler_select_node_virtual_allocations(self) -> None:
        """Verify select_node honors virtual reservations without mutating physical nodes."""
        scheduler = FCFSScheduler()
        node1 = create_mock_node("node-1", cpu=4.0, memory=8.0)
        cluster = Cluster([node1])
        scheduler.bind(cluster, create_mock_carbon_trace())

        task1 = create_mock_task("t1", cpu=3.0, memory=4.0)
        assert scheduler.select_node(task1) is node1

        # With virtual allocation of 2.0 CPU, available is 4.0 - 2.0 = 2.0 < 3.0
        virtual_allocs = {"node-1": (2.0, 0.0)}
        assert scheduler.select_node(task1, virtual_allocations=virtual_allocs) is None

        # Physical node state remains 0.0
        assert node1.cpu_allocated == 0.0

    def test_scheduling_decision_fields_and_aliases(self) -> None:
        """Verify SchedulingDecision attributes, compatibility aliases, and representation."""
        record = SchedulingDecision(
            task_id="task-123",
            timestamp=150.0,
            action=DecisionType.DISPATCH,
            node_id="node-1",
            current_ci=180.0,
            threshold_ci=200.0,
            deadline=1000.0,
            remaining_slack=750.0,
            selected_execution_time=150.0,
            deferral_duration=0.0,
            reason="Clean grid immediate dispatch",
        )

        assert record.task_id == "task-123"
        assert record.timestamp == 150.0
        assert record.action == DecisionType.DISPATCH
        assert record.node_id == "node-1"
        assert record.assigned_node_id == "node-1"
        assert record.current_ci == 180.0
        assert record.threshold_ci == 200.0
        assert record.threshold == 200.0
        assert record.deadline == 1000.0
        assert record.remaining_slack == 750.0
        assert record.selected_execution_time == 150.0
        assert record.deferral_duration == 0.0
        assert record.reason == "Clean grid immediate dispatch"

        # Equality
        record_copy = SchedulingDecision(
            task_id="task-123",
            timestamp=150.0,
            action="DISPATCH",
            assigned_node_id="node-1",
            current_ci=180.0,
            threshold=200.0,
            deadline=1000.0,
            remaining_slack=750.0,
            selected_execution_time=150.0,
            deferral_duration=0.0,
            reason="Clean grid immediate dispatch",
        )
        assert record == record_copy

    def test_scheduling_decision_to_dict(self) -> None:
        """Verify SchedulingDecision to_dict contains all required fields for metrics and CSV export."""
        record = SchedulingDecision(
            task_id="t-1",
            timestamp=50.0,
            action=DecisionType.DEFER,
            node_id=None,
            current_ci=350.0,
            threshold_ci=200.0,
            deadline=500.0,
            remaining_slack=350.0,
            selected_execution_time=1800.0,
            deferral_duration=1750.0,
            reason="High carbon deferral",
        )
        d = record.to_dict()
        assert d["task_id"] == "t-1"
        assert d["timestamp"] == 50.0
        assert d["action"] == "DEFER"
        assert d["node_id"] is None
        assert d["assigned_node_id"] is None
        assert d["current_ci"] == 350.0
        assert d["threshold_ci"] == 200.0
        assert d["threshold"] == 200.0
        assert d["deadline"] == 500.0
        assert d["remaining_slack"] == 350.0
        assert d["selected_execution_time"] == 1800.0
        assert d["deferral_duration"] == 1750.0
        assert d["reason"] == "High carbon deferral"

    def test_decision_record_class_aliases(self) -> None:
        """Verify SchedulingDecisionRecord and DecisionRecord are exact aliases of SchedulingDecision."""
        assert SchedulingDecisionRecord is SchedulingDecision
        assert DecisionRecord is SchedulingDecision

    def test_decision_records_management(self) -> None:
        """Verify audit trail recording, retrieval, and clearing."""
        scheduler = FCFSScheduler()
        assert len(scheduler.get_decision_records()) == 0
        assert len(scheduler.decision_log) == 0

        dec = SchedulingDecision(
            task_id="t1",
            timestamp=0.0,
            action=DecisionType.WAIT_CAPACITY,
            reason="No capacity",
        )
        scheduler.record_decision(dec)
        assert len(scheduler.get_decision_records()) == 1
        assert len(scheduler.decision_log) == 1
        assert scheduler.decision_log[0] is dec

        scheduler.clear_decision_records()
        assert len(scheduler.get_decision_records()) == 0

    def test_decision_type_enum_members(self) -> None:
        """Verify DecisionType includes all canonical and compatibility actions."""
        assert DecisionType.DISPATCH.value == "DISPATCH"
        assert DecisionType.SCHEDULE.value == "SCHEDULE"
        assert DecisionType.DEFER.value == "DEFER"
        assert DecisionType.WAIT_CAPACITY.value == "WAIT_CAPACITY"
        assert DecisionType.WAIT_RESOURCES.value == "WAIT_RESOURCES"
        assert DecisionType.FORCE_RUN.value == "FORCE_RUN"


# ==============================================================================
# 2. FCFSScheduler Tests
# ==============================================================================


class TestFCFSScheduler:
    """Tests for First-Come, First-Served carbon-agnostic baseline policy."""

    def test_fcfs_strict_fifo_arrival_ordering(self) -> None:
        """Verify tasks are dispatched in strict FIFO arrival order."""
        scheduler = FCFSScheduler()
        node = create_mock_node("n1", cpu=16.0, memory=32.0)
        cluster = Cluster([node])
        scheduler.bind(cluster, create_mock_carbon_trace())

        # Submit tasks out of arrival order
        t3 = create_mock_task("t3", arrival=30.0)
        t1 = create_mock_task("t1", arrival=10.0)
        t2 = create_mock_task("t2", arrival=20.0)

        scheduler.on_task_arrival(t3, current_time=30.0)
        scheduler.on_task_arrival(t1, current_time=30.0)
        scheduler.on_task_arrival(t2, current_time=30.0)

        placements = scheduler.schedule_queue(current_time=30.0)
        assert len(placements) == 3
        placed_tasks = [p[0].id for p in placements]
        assert placed_tasks == ["t1", "t2", "t3"]
        assert len(scheduler.queue) == 0

    def test_fcfs_priority_tie_breaking(self) -> None:
        """Verify tasks with identical arrival time break ties by priority descending."""
        scheduler = FCFSScheduler()
        node = create_mock_node("n1", cpu=16.0, memory=32.0)
        cluster = Cluster([node])
        scheduler.bind(cluster, create_mock_carbon_trace())

        t_low = create_mock_task("t_low", arrival=10.0, priority=0)
        t_high = create_mock_task("t_high", arrival=10.0, priority=10)
        t_med = create_mock_task("t_med", arrival=10.0, priority=5)

        for t in [t_low, t_high, t_med]:
            scheduler.on_task_arrival(t, current_time=10.0)

        placements = scheduler.schedule_queue(current_time=10.0)
        placed_ids = [p[0].id for p in placements]
        assert placed_ids == ["t_high", "t_med", "t_low"]

    def test_fcfs_id_tie_breaking(self) -> None:
        """Verify tasks with identical arrival time and priority break ties by ID ascending."""
        scheduler = FCFSScheduler()
        node = create_mock_node("n1", cpu=16.0, memory=32.0)
        cluster = Cluster([node])
        scheduler.bind(cluster, create_mock_carbon_trace())

        t_c = create_mock_task("task_c", arrival=0.0, priority=0)
        t_a = create_mock_task("task_a", arrival=0.0, priority=0)
        t_b = create_mock_task("task_b", arrival=0.0, priority=0)

        for t in [t_c, t_a, t_b]:
            scheduler.on_task_arrival(t, current_time=0.0)

        placements = scheduler.schedule_queue(current_time=0.0)
        placed_ids = [p[0].id for p in placements]
        assert placed_ids == ["task_a", "task_b", "task_c"]

    def test_fcfs_carbon_agnostic_dispatch(self) -> None:
        """Verify FCFS dispatches during peak carbon intensity without deferral."""
        scheduler = FCFSScheduler()
        node = create_mock_node("n1", cpu=8.0, memory=16.0)
        cluster = Cluster([node])
        # Very high carbon intensity (800 gCO2e/kWh)
        trace = create_mock_carbon_trace([0.0], [800.0])
        scheduler.bind(cluster, trace)

        task = create_mock_task("t1", arrival=0.0, delay_tolerance=True)
        scheduler.on_task_arrival(task, current_time=0.0)

        placements = scheduler.schedule_queue(current_time=0.0)
        assert len(placements) == 1
        assert placements[0][0].id == "t1"
        assert len(scheduler.decision_records) == 1
        dec = scheduler.decision_records[0]
        assert dec.action == DecisionType.DISPATCH
        assert dec.current_ci == 800.0
        assert dec.threshold_ci is None

    def test_fcfs_queueing_under_capacity_exhaustion(self) -> None:
        """Verify tasks queue with WAIT_CAPACITY when cluster capacity is exhausted."""
        scheduler = FCFSScheduler()
        node = create_mock_node("n1", cpu=4.0, memory=8.0)
        cluster = Cluster([node])
        scheduler.bind(cluster, create_mock_carbon_trace())

        t1 = create_mock_task("t1", arrival=0.0, cpu=4.0, memory=8.0)
        t2 = create_mock_task("t2", arrival=5.0, cpu=2.0, memory=4.0)

        scheduler.on_task_arrival(t1, current_time=0.0)
        scheduler.on_task_arrival(t2, current_time=5.0)

        placements = scheduler.schedule_queue(current_time=5.0)
        assert len(placements) == 1
        assert placements[0][0].id == "t1"
        assert len(scheduler.queue) == 1
        assert scheduler.queue[0].id == "t2"

        records = scheduler.get_decision_records()
        assert len(records) == 2
        assert records[0].task_id == "t1"
        assert records[0].action == DecisionType.DISPATCH
        assert records[1].task_id == "t2"
        assert records[1].action == DecisionType.WAIT_CAPACITY

    def test_fcfs_multi_resource_packing(self) -> None:
        """Verify FCFS checks both CPU and Memory constraints simultaneously."""
        scheduler = FCFSScheduler()
        node = create_mock_node("n1", cpu=8.0, memory=8.0)
        cluster = Cluster([node])
        scheduler.bind(cluster, create_mock_carbon_trace())

        t1 = create_mock_task("t1", arrival=0.0, cpu=2.0, memory=6.0)
        t2 = create_mock_task("t2", arrival=1.0, cpu=2.0, memory=4.0)

        scheduler.on_task_arrival(t1, current_time=1.0)
        scheduler.on_task_arrival(t2, current_time=1.0)

        placements = scheduler.schedule_queue(current_time=1.0)
        assert len(placements) == 1
        assert placements[0][0].id == "t1"
        assert len(scheduler.queue) == 1
        assert scheduler.queue[0].id == "t2"

    def test_fcfs_non_destructive_queue_scheduling(self) -> None:
        """Verify schedule_queue does NOT mutate physical node allocation state."""
        scheduler = FCFSScheduler()
        node = create_mock_node("n1", cpu=8.0, memory=16.0)
        cluster = Cluster([node])
        scheduler.bind(cluster, create_mock_carbon_trace())

        task = create_mock_task("t1", arrival=0.0, cpu=4.0, memory=8.0)
        scheduler.on_task_arrival(task, current_time=0.0)

        assert node.cpu_allocated == 0.0
        assert node.memory_allocated == 0.0
        assert len(node.active_tasks) == 0

        placements = scheduler.schedule_queue(current_time=0.0)
        assert len(placements) == 1

        # Physical node allocations must remain strictly pristine (0.0)
        assert node.cpu_allocated == 0.0
        assert node.memory_allocated == 0.0
        assert len(node.active_tasks) == 0

    def test_fcfs_get_next_wakeup_time_always_none(self) -> None:
        """Verify FCFS scheduler returns None for wakeup time regardless of queue state."""
        scheduler = FCFSScheduler()
        scheduler.bind(Cluster([create_mock_node()]), create_mock_carbon_trace())
        assert scheduler.get_next_wakeup_time(0.0) is None

        task = create_mock_task("t1", arrival=0.0)
        scheduler.on_task_arrival(task, current_time=0.0)
        assert scheduler.get_next_wakeup_time(0.0) is None

    def test_fcfs_oversized_task_retained_in_queue_work_conserving(self) -> None:
        """Verify an oversized task stays in queue while smaller subsequent tasks schedule."""
        scheduler = FCFSScheduler()
        node = create_mock_node("n1", cpu=4.0, memory=8.0)
        cluster = Cluster([node])
        scheduler.bind(cluster, create_mock_carbon_trace())

        oversized = create_mock_task("t_huge", arrival=0.0, cpu=16.0, memory=32.0)
        normal = create_mock_task("t_normal", arrival=1.0, cpu=2.0, memory=4.0)

        scheduler.on_task_arrival(oversized, current_time=1.0)
        scheduler.on_task_arrival(normal, current_time=1.0)

        placements = scheduler.schedule_queue(current_time=1.0)
        assert len(placements) == 1
        assert placements[0][0].id == "t_normal"
        assert len(scheduler.queue) == 1
        assert scheduler.queue[0].id == "t_huge"


# ==============================================================================
# 3. ThresholdScheduler Tests
# ==============================================================================


class TestThresholdScheduler:
    """Tests for Threshold carbon-aware scheduling policy."""

    def test_threshold_clean_grid_immediate_dispatch(self) -> None:
        """Verify immediate dispatch when current carbon intensity <= threshold limit."""
        scheduler = ThresholdScheduler(carbon_intensity_limit=200.0)
        node = create_mock_node("n1", cpu=8.0, memory=16.0)
        cluster = Cluster([node])
        trace = create_mock_carbon_trace([0.0], [150.0])  # 150 <= 200
        scheduler.bind(cluster, trace)

        task = create_mock_task("t1", arrival=0.0, delay_tolerance=True)
        scheduler.on_task_arrival(task, current_time=0.0)

        placements = scheduler.schedule_queue(current_time=0.0)
        assert len(placements) == 1
        assert placements[0][0].id == "t1"
        assert len(scheduler.queue) == 0

        dec = scheduler.decision_records[0]
        assert dec.action == DecisionType.DISPATCH
        assert dec.current_ci == 150.0
        assert dec.threshold_ci == 200.0
        assert dec.deferral_duration == 0.0

    def test_deferral_counted_once_per_episode(self) -> None:
        """Re-evaluating a waiting task must not inflate its deferral count."""
        scheduler = ThresholdScheduler(carbon_intensity_limit=200.0)
        cluster = Cluster([create_mock_node("n1", cpu=8.0, memory=16.0)])
        trace = create_mock_carbon_trace([0.0, 1800.0, 3600.0], [350.0, 120.0, 250.0])
        scheduler.bind(cluster, trace)
        task = create_mock_task(
            "t1", arrival=0.0, duration=100.0, deadline=5000.0, delay_tolerance=True
        )
        scheduler.on_task_arrival(task, current_time=0.0)

        for t in (0.0, 300.0, 600.0, 900.0):
            assert scheduler.schedule_queue(current_time=t) == []
        assert task.deferral_count == 1

    def test_threshold_high_carbon_deferral_with_cleaner_slot(self) -> None:
        """Verify task deferral when current CI > threshold and cleaner slot exists in forecast."""
        scheduler = ThresholdScheduler(carbon_intensity_limit=200.0)
        node = create_mock_node("n1", cpu=8.0, memory=16.0)
        cluster = Cluster([node])
        # t=0 -> 350.0 (dirty), t=1800 -> 120.0 (clean), t=3600 -> 250.0
        trace = create_mock_carbon_trace([0.0, 1800.0, 3600.0], [350.0, 120.0, 250.0])
        scheduler.bind(cluster, trace)

        task = create_mock_task(
            "t1", arrival=0.0, duration=100.0, deadline=5000.0, delay_tolerance=True
        )
        scheduler.on_task_arrival(task, current_time=0.0)

        placements = scheduler.schedule_queue(current_time=0.0)
        assert len(placements) == 0
        assert len(scheduler.queue) == 1
        assert task.deferral_count == 1

        dec = scheduler.decision_records[0]
        assert dec.action == DecisionType.DEFER
        assert dec.current_ci == 350.0
        assert dec.selected_execution_time == 1800.0
        assert dec.deferral_duration == 1800.0

    def test_threshold_deferral_selects_lowest_carbon_slot(self) -> None:
        """Verify scheduler selects the lowest CI slot across all candidate forecast windows."""
        scheduler = ThresholdScheduler(carbon_intensity_limit=200.0)
        node = create_mock_node("n1", cpu=8.0, memory=16.0)
        cluster = Cluster([node])
        # t=0: 400, t=1800: 250 (cleaner than 400), t=3600: 100 (cleanest)
        trace = create_mock_carbon_trace([0.0, 1800.0, 3600.0], [400.0, 250.0, 100.0])
        scheduler.bind(cluster, trace)

        task = create_mock_task("t1", arrival=0.0, duration=100.0, deadline=6000.0)
        scheduler.on_task_arrival(task, current_time=0.0)

        placements = scheduler.schedule_queue(current_time=0.0)
        assert len(placements) == 0
        dec = scheduler.decision_records[0]
        assert dec.action == DecisionType.DEFER
        assert dec.selected_execution_time == 3600.0

    def test_threshold_monotonically_rising_carbon_no_futile_delay(self) -> None:
        """Verify immediate dispatch when CI > threshold but forecast strictly rises."""
        scheduler = ThresholdScheduler(carbon_intensity_limit=200.0)
        node = create_mock_node("n1", cpu=8.0, memory=16.0)
        cluster = Cluster([node])
        # t=0: 250 (dirty), t=1800: 300, t=3600: 400 (strictly rising)
        trace = create_mock_carbon_trace([0.0, 1800.0, 3600.0], [250.0, 300.0, 400.0])
        scheduler.bind(cluster, trace)

        task = create_mock_task("t1", arrival=0.0, duration=100.0, deadline=5000.0)
        scheduler.on_task_arrival(task, current_time=0.0)

        placements = scheduler.schedule_queue(current_time=0.0)
        assert len(placements) == 1
        assert placements[0][0].id == "t1"
        assert task.deferral_count == 0

        dec = scheduler.decision_records[0]
        assert dec.action == DecisionType.DISPATCH
        assert "no cleaner window" in dec.reason

    def test_threshold_flat_carbon_above_threshold_no_futile_delay(self) -> None:
        """Verify immediate dispatch when CI > threshold but forecast is completely flat."""
        scheduler = ThresholdScheduler(carbon_intensity_limit=200.0)
        node = create_mock_node("n1", cpu=8.0, memory=16.0)
        cluster = Cluster([node])
        # t=0: 250, t=1800: 250, t=3600: 250 (flat)
        trace = create_mock_carbon_trace([0.0, 1800.0, 3600.0], [250.0, 250.0, 250.0])
        scheduler.bind(cluster, trace)

        task = create_mock_task("t1", arrival=0.0, duration=100.0, deadline=5000.0)
        scheduler.on_task_arrival(task, current_time=0.0)

        placements = scheduler.schedule_queue(current_time=0.0)
        assert len(placements) == 1
        assert placements[0][0].id == "t1"
        dec = scheduler.decision_records[0]
        assert dec.action == DecisionType.DISPATCH

    def test_threshold_non_delay_tolerant_bypass(self) -> None:
        """Verify tasks with delay_tolerance=False bypass carbon threshold checks."""
        scheduler = ThresholdScheduler(carbon_intensity_limit=100.0)
        node = create_mock_node("n1", cpu=8.0, memory=16.0)
        cluster = Cluster([node])
        # Peak carbon 600 gCO2e/kWh
        trace = create_mock_carbon_trace([0.0, 1800.0], [600.0, 50.0])
        scheduler.bind(cluster, trace)

        task = create_mock_task("t_interactive", arrival=0.0, delay_tolerance=False)
        scheduler.on_task_arrival(task, current_time=0.0)

        placements = scheduler.schedule_queue(current_time=0.0)
        assert len(placements) == 1
        assert placements[0][0].id == "t_interactive"
        dec = scheduler.decision_records[0]
        assert dec.action == DecisionType.DISPATCH
        assert "delay-intolerant" in dec.reason

    def test_threshold_force_run_at_zero_slack(self) -> None:
        """Verify FORCE_RUN urgency override triggers when remaining slack is zero."""
        scheduler = ThresholdScheduler(
            carbon_intensity_limit=200.0, urgency_slack_threshold_seconds=0.0
        )
        node = create_mock_node("n1", cpu=8.0, memory=16.0)
        cluster = Cluster([node])
        trace = create_mock_carbon_trace([0.0, 1800.0], [500.0, 50.0])
        scheduler.bind(cluster, trace)

        urgent_task = create_mock_task("t_urgent", arrival=0.0, duration=100.0, deadline=100.0)
        scheduler.on_task_arrival(urgent_task, current_time=0.0)

        placements = scheduler.schedule_queue(current_time=0.0)
        assert len(placements) == 1
        assert placements[0][0].id == "t_urgent"

        dec = scheduler.decision_records[0]
        assert dec.action == DecisionType.FORCE_RUN
        assert "FORCE_RUN" in dec.reason

    def test_threshold_force_run_with_positive_urgency_slack_threshold(self) -> None:
        """Verify FORCE_RUN triggers when remaining slack <= urgency_slack_threshold_seconds."""
        scheduler = ThresholdScheduler(
            carbon_intensity_limit=200.0,
            urgency_slack_threshold_seconds=300.0,
        )
        node = create_mock_node("n1", cpu=8.0, memory=16.0)
        cluster = Cluster([node])
        trace = create_mock_carbon_trace([0.0, 1800.0], [500.0, 50.0])
        scheduler.bind(cluster, trace)

        task = create_mock_task("t_near_deadline", arrival=0.0, duration=300.0, deadline=500.0)
        scheduler.on_task_arrival(task, current_time=0.0)

        placements = scheduler.schedule_queue(current_time=0.0)
        assert len(placements) == 1
        assert placements[0][0].id == "t_near_deadline"
        dec = scheduler.decision_records[0]
        assert dec.action == DecisionType.FORCE_RUN

    def test_threshold_force_run_negative_slack(self) -> None:
        """Verify FORCE_RUN triggers on negative slack (task already overdue)."""
        scheduler = ThresholdScheduler(carbon_intensity_limit=200.0)
        node = create_mock_node("n1", cpu=8.0, memory=16.0)
        cluster = Cluster([node])
        trace = create_mock_carbon_trace([0.0], [450.0])
        scheduler.bind(cluster, trace)

        task = create_mock_task("t_late", arrival=0.0, duration=100.0, deadline=150.0)
        scheduler.on_task_arrival(task, current_time=200.0)

        placements = scheduler.schedule_queue(current_time=200.0)
        assert len(placements) == 1
        dec = scheduler.decision_records[0]
        assert dec.action == DecisionType.FORCE_RUN

    def test_threshold_resource_contention_during_force_run(self) -> None:
        """Verify urgent task records WAIT_CAPACITY when cluster is fully saturated."""
        scheduler = ThresholdScheduler(carbon_intensity_limit=200.0)
        node = create_mock_node("n1", cpu=2.0, memory=4.0)
        cluster = Cluster([node])
        trace = create_mock_carbon_trace([0.0], [500.0])
        scheduler.bind(cluster, trace)

        urgent_task = create_mock_task(
            "t_urgent", arrival=0.0, duration=100.0, deadline=100.0, cpu=4.0
        )
        scheduler.on_task_arrival(urgent_task, current_time=0.0)

        placements = scheduler.schedule_queue(current_time=0.0)
        assert len(placements) == 0
        assert len(scheduler.queue) == 1

        dec = scheduler.decision_records[0]
        assert dec.action == DecisionType.WAIT_CAPACITY
        assert "FORCE_RUN pending" in dec.reason

    def test_threshold_queue_prioritization_tiers(self) -> None:
        """Verify urgent tasks evaluate first, followed by delay-intolerant, then normal tasks."""
        scheduler = ThresholdScheduler(carbon_intensity_limit=200.0)
        node = create_mock_node("n1", cpu=4.0, memory=8.0)
        cluster = Cluster([node])
        trace = create_mock_carbon_trace([0.0], [150.0])  # clean grid
        scheduler.bind(cluster, trace)

        t_normal = create_mock_task(
            "t_normal", arrival=0.0, duration=100.0, deadline=5000.0, cpu=4.0
        )
        t_urgent = create_mock_task(
            "t_urgent", arrival=10.0, duration=100.0, deadline=110.0, cpu=4.0
        )
        t_interactive = create_mock_task("t_inter", arrival=5.0, delay_tolerance=False, cpu=4.0)

        scheduler.on_task_arrival(t_normal, current_time=10.0)
        scheduler.on_task_arrival(t_urgent, current_time=10.0)
        scheduler.on_task_arrival(t_interactive, current_time=10.0)

        placements = scheduler.schedule_queue(current_time=10.0)
        assert len(placements) == 1
        assert placements[0][0].id == "t_urgent"

    def test_threshold_wakeup_at_next_carbon_change(self) -> None:
        """Verify get_next_wakeup_time returns next carbon change when tasks are deferred."""
        scheduler = ThresholdScheduler(carbon_intensity_limit=200.0)
        node = create_mock_node("n1", cpu=8.0, memory=16.0)
        cluster = Cluster([node])
        trace = create_mock_carbon_trace([0.0, 1800.0, 3600.0], [300.0, 150.0, 100.0])
        scheduler.bind(cluster, trace)

        task = create_mock_task("t1", arrival=0.0, duration=100.0, deadline=10000.0)
        scheduler.on_task_arrival(task, current_time=0.0)
        scheduler.schedule_queue(current_time=0.0)

        wakeup = scheduler.get_next_wakeup_time(current_time=0.0)
        assert wakeup == 1800.0

    def test_threshold_wakeup_at_task_urgency_deadline(self) -> None:
        """Verify get_next_wakeup_time returns t_force when it precedes next carbon change."""
        scheduler = ThresholdScheduler(
            carbon_intensity_limit=200.0,
            urgency_slack_threshold_seconds=0.0,
        )
        # Node has 1 CPU, task requires 2 CPU -> task cannot fit, must wait in queue
        node = create_mock_node("n1", cpu=1.0, memory=16.0)
        cluster = Cluster([node])
        trace = create_mock_carbon_trace([0.0, 7200.0], [300.0, 100.0])
        scheduler.bind(cluster, trace)

        # t_force = deadline - duration = 1500 - 500 = 1000.0 < 7200.0
        task = create_mock_task("t1", arrival=0.0, duration=500.0, deadline=1500.0, cpu=2.0)
        scheduler.on_task_arrival(task, current_time=0.0)
        placements = scheduler.schedule_queue(current_time=0.0)
        assert len(placements) == 0
        assert len(scheduler.queue) == 1

        wakeup = scheduler.get_next_wakeup_time(current_time=0.0)
        assert wakeup == 1000.0

    def test_threshold_wakeup_none_when_queue_empty(self) -> None:
        """Verify get_next_wakeup_time returns None when queue is empty."""
        scheduler = ThresholdScheduler()
        scheduler.bind(Cluster([create_mock_node()]), create_mock_carbon_trace())
        assert scheduler.get_next_wakeup_time(0.0) is None

    def test_threshold_parameter_aliases(self) -> None:
        """Verify compatibility aliases for threshold constructor parameters."""
        sched = ThresholdScheduler(
            carbon_threshold=180.0,
            safety_margin_seconds=120.0,
            forecast_horizon_seconds=3600.0,
        )
        assert sched.carbon_intensity_limit == 180.0
        assert sched.carbon_threshold == 180.0
        assert sched.urgency_slack_threshold_seconds == 120.0
        assert sched.safety_margin_seconds == 120.0
        assert sched.max_deferral_seconds == 3600.0


# ==============================================================================
# 4. Edge Cases & Boundary Invariants
# ==============================================================================


class TestSchedulerEdgeCases:
    """Boundary invariants and exceptional conditions across schedulers."""

    def test_empty_queue_evaluation_returns_empty(self) -> None:
        """Verify evaluating an empty queue returns an empty placement list and no records."""
        for sched in [FCFSScheduler(), ThresholdScheduler()]:
            sched.bind(Cluster([create_mock_node()]), create_mock_carbon_trace())
            placements = sched.schedule_queue(current_time=100.0)
            assert placements == []
            assert sched.get_next_wakeup_time(100.0) is None
            assert len(sched.decision_records) == 0

    def test_unbound_scheduler_graceful_handling(self) -> None:
        """Verify schedulers handle un-bound clusters gracefully without crashing."""
        for sched in [FCFSScheduler(), ThresholdScheduler()]:
            task = create_mock_task("t1")
            sched.on_task_arrival(task, current_time=0.0)
            assert sched.schedule_queue(0.0) == []
            assert sched.select_node(task) is None

    def test_simultaneous_force_run_deterministic_ordering(self) -> None:
        """Verify multiple simultaneous force-run tasks break ties by priority, slack, arrival, id."""
        scheduler = ThresholdScheduler(carbon_intensity_limit=200.0)
        node = create_mock_node("n1", cpu=4.0, memory=8.0)
        cluster = Cluster([node])
        trace = create_mock_carbon_trace([0.0], [500.0])
        scheduler.bind(cluster, trace)

        t1 = create_mock_task(
            "t1", arrival=0.0, duration=100.0, deadline=100.0, cpu=2.0, priority=0
        )
        t2 = create_mock_task(
            "t2", arrival=0.0, duration=100.0, deadline=100.0, cpu=2.0, priority=10
        )
        t3 = create_mock_task(
            "t3", arrival=0.0, duration=100.0, deadline=100.0, cpu=2.0, priority=5
        )

        for t in [t1, t2, t3]:
            scheduler.on_task_arrival(t, current_time=0.0)

        placements = scheduler.schedule_queue(current_time=0.0)
        assert len(placements) == 2
        assert placements[0][0].id == "t2"  # Priority 10
        assert placements[1][0].id == "t3"  # Priority 5
        assert len(scheduler.queue) == 1
        assert scheduler.queue[0].id == "t1"  # Priority 0

    def test_max_deferral_horizon_bounding(self) -> None:
        """Verify max_deferral_seconds caps the lookahead forecast search horizon."""
        scheduler = ThresholdScheduler(carbon_intensity_limit=200.0, max_deferral_seconds=1800.0)
        node = create_mock_node("n1", cpu=8.0, memory=16.0)
        cluster = Cluster([node])
        # t=0: 300, t=1800: 300 (flat within horizon), t=3600: 100 (cleaner, but outside 1800s horizon)
        trace = create_mock_carbon_trace([0.0, 1800.0, 3600.0], [300.0, 300.0, 100.0])
        scheduler.bind(cluster, trace)

        task = create_mock_task("t1", arrival=0.0, duration=100.0, deadline=10000.0)
        scheduler.on_task_arrival(task, current_time=0.0)

        placements = scheduler.schedule_queue(current_time=0.0)
        assert len(placements) == 1
        assert placements[0][0].id == "t1"
        assert scheduler.decision_records[0].action == DecisionType.DISPATCH

    def test_float_epsilon_boundary_at_urgency_threshold(self) -> None:
        """Verify floating-point tolerance at urgency slack threshold boundary."""
        scheduler = ThresholdScheduler(
            carbon_intensity_limit=200.0,
            urgency_slack_threshold_seconds=100.0,
        )
        node = create_mock_node("n1", cpu=8.0, memory=16.0)
        cluster = Cluster([node])
        trace = create_mock_carbon_trace([0.0], [500.0])
        scheduler.bind(cluster, trace)

        # remaining_slack = 100.00000001 (slightly above 100.0 by 1e-8, within 1e-6 epsilon)
        deadline = 0.0 + 50.0 + 100.0 + 1e-8
        task = create_mock_task("t_eps", arrival=0.0, duration=50.0, deadline=deadline)
        scheduler.on_task_arrival(task, current_time=0.0)

        placements = scheduler.schedule_queue(current_time=0.0)
        assert len(placements) == 1
        assert scheduler.decision_records[0].action == DecisionType.FORCE_RUN
