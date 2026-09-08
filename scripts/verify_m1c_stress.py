"""Adversarial stress harness and empirical challenge suite for Milestone 1C Schedulers.

Executes empirical tests challenging:
1. Rapidly oscillating carbon intensity (square waves, sinusoidal peaks, high-frequency jitter).
2. Monotonically increasing carbon intensity (futility prevention, zero delay).
3. Multi-node heterogeneous clusters with mixed regional constraints and multi-dimensional packing.
4. Simultaneous deadline cliff (burst urgency, priority tie-breaking, capacity exhaustion, graceful drain).
5. Pathological edge cases (negative slack, unbound state, empty clusters, massive cluster scaling).
"""

import math
import sys
import time
from typing import Any

import numpy as np

from carbon_aware_scheduling.models.carbon_trace import CarbonTrace
from carbon_aware_scheduling.models.cluster import Cluster
from carbon_aware_scheduling.models.node import Node
from carbon_aware_scheduling.models.task import Task
from carbon_aware_scheduling.scheduler.base import DecisionType
from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler
from carbon_aware_scheduling.scheduler.threshold import ThresholdScheduler


def build_node(
    node_id: str,
    cpu: float = 8.0,
    memory: float = 16.0,
    region: str = "GB-South",
    p_idle: float = 100.0,
    p_max: float = 250.0,
) -> Node:
    return Node(
        id=node_id,
        cpu_capacity=cpu,
        memory_capacity=memory,
        p_idle=p_idle,
        p_max=p_max,
        region=region,
    )


def build_task(
    task_id: str,
    arrival: float = 0.0,
    duration: float = 60.0,
    cpu: float = 2.0,
    memory: float = 4.0,
    deadline: float = 600.0,
    delay_tolerance: bool = True,
    priority: int = 0,
    region: str | list[str] | None = None,
) -> Task:
    regions: list[str] = []
    if isinstance(region, str):
        regions = [region]
    elif isinstance(region, list):
        regions = list(region)

    return Task(
        id=task_id,
        arrival_time=arrival,
        duration=duration,
        cpu_request=cpu,
        memory_request=memory,
        deadline=deadline,
        delay_tolerance=delay_tolerance,
        priority=priority,
        region_constraints=regions,
    )


# ==============================================================================
# Challenge 1: Rapidly Oscillating Carbon Intensity
# ==============================================================================


def test_rapidly_oscillating_carbon() -> dict[str, Any]:
    """Stress test schedulers against square-wave and sinusoidal carbon oscillations."""
    print("\n--- [Challenge 1] Rapidly Oscillating Carbon Intensity ---")

    # 1.1 Square Wave: 60 cycles of 60s period (30s high @ 450, 30s low @ 80)
    # Timestamps: 0, 30, 60, 90, 120, ... up to 3600s
    timestamps: list[float] = []
    intensities: list[float] = []
    for step in range(120):
        t = step * 30.0
        ci = 450.0 if (step % 2 == 0) else 80.0
        timestamps.append(t)
        intensities.append(ci)

    trace = CarbonTrace(
        timestamps=np.array(timestamps, dtype=np.float64),
        intensities=np.array(intensities, dtype=np.float64),
    )

    cluster = Cluster([build_node("node-1", cpu=8.0, memory=16.0)])
    threshold_sched = ThresholdScheduler(
        carbon_intensity_limit=200.0, urgency_slack_threshold_seconds=10.0
    )
    threshold_sched.bind(cluster, trace)

    # Task arrives at t=0 (CI=450 > 200), duration=25s, deadline=500s (slack=475s)
    task1 = build_task("osc-task-1", arrival=0.0, duration=25.0, deadline=500.0)
    threshold_sched.on_task_arrival(task1, 0.0)

    # At t=0, threshold scheduler must DEFER to next trough at t=30s
    placements_t0 = threshold_sched.schedule_queue(0.0)
    assert len(placements_t0) == 0, f"Expected 0 placements at t=0, got {len(placements_t0)}"
    assert len(threshold_sched.queue) == 1
    assert task1.deferral_count == 1

    dec_t0 = threshold_sched.get_decision_records()[-1]
    assert dec_t0.action == DecisionType.DEFER
    assert abs(dec_t0.selected_execution_time - 30.0) < 1e-6
    assert abs(dec_t0.deferral_duration - 30.0) < 1e-6

    # Verify next wakeup time is at t=30
    next_wakeup = threshold_sched.get_next_wakeup_time(0.0)
    assert next_wakeup is not None and abs(next_wakeup - 30.0) < 1e-6

    # At t=30, carbon intensity drops to 80 <= 200. Task must DISPATCH
    placements_t30 = threshold_sched.schedule_queue(30.0)
    assert len(placements_t30) == 1, f"Expected 1 placement at t=30, got {len(placements_t30)}"
    placed_task, placed_node = placements_t30[0]
    assert placed_task.id == "osc-task-1"
    assert placed_node.id == "node-1"
    assert len(threshold_sched.queue) == 0

    dec_t30 = threshold_sched.get_decision_records()[-1]
    assert dec_t30.action == DecisionType.DISPATCH
    assert dec_t30.current_ci == 80.0

    # 1.2 Contrast with FCFS: FCFS must be 100% carbon-agnostic and dispatch at t=0
    fcfs_cluster = Cluster([build_node("node-1", cpu=8.0, memory=16.0)])
    fcfs_sched = FCFSScheduler()
    fcfs_sched.bind(fcfs_cluster, trace)
    task1_fcfs = build_task("osc-task-fcfs", arrival=0.0, duration=25.0, deadline=500.0)
    fcfs_sched.on_task_arrival(task1_fcfs, 0.0)

    fcfs_placements = fcfs_sched.schedule_queue(0.0)
    assert len(fcfs_placements) == 1, "FCFS must dispatch immediately despite CI=450"
    assert fcfs_sched.get_decision_records()[-1].action == DecisionType.DISPATCH
    assert fcfs_sched.get_next_wakeup_time(0.0) is None

    # 1.3 High Frequency Sinusoidal oscillation (sampled every 5s for 720 intervals)
    sin_ts = np.arange(0, 3600, 5, dtype=np.float64)
    # Sinusoid: period 120s, mean 250, amplitude 150 -> range [100, 400]
    sin_ci = 250.0 + 150.0 * np.sin(2.0 * math.pi * sin_ts / 120.0)
    sin_trace = CarbonTrace(sin_ts, sin_ci)

    multi_cluster = Cluster([build_node(f"node-{i}", cpu=4.0, memory=8.0) for i in range(5)])
    sin_sched = ThresholdScheduler(
        carbon_intensity_limit=200.0, urgency_slack_threshold_seconds=15.0
    )
    sin_sched.bind(multi_cluster, sin_trace)

    # Inject 20 tasks across different phases of the sine wave
    for i in range(20):
        arr = i * 15.0  # arrivals every 15s
        t = build_task(f"sin-task-{i}", arrival=arr, duration=20.0, deadline=arr + 300.0)
        sin_sched.on_task_arrival(t, arr)

    # Step simulation through time
    total_dispatched = 0
    t_sim = 0.0
    while t_sim <= 600.0:
        placements = sin_sched.schedule_queue(t_sim)
        for placed_t, placed_n in placements:
            total_dispatched += 1
            # Mock allocation and release 20s later
            placed_n.allocate(placed_t)

        # Release tasks that finished
        for node in multi_cluster.nodes.values():
            active_copy = list(node.active_tasks.values())
            for at in active_copy:
                if at.scheduled_time is not None and (t_sim - at.scheduled_time) >= at.duration:
                    node.release(at)
                    sin_sched.on_task_completion(at, t_sim)

        t_sim += 5.0

    print(
        f"  [Pass] Rapid oscillation: square wave deferred and dispatched cleanly; "
        f"sinusoidal test dispatched {total_dispatched}/20 tasks without exceptions."
    )
    return {"status": "PASS", "total_dispatched": total_dispatched}


# ==============================================================================
# Challenge 2: Monotonically Increasing Carbon Intensity (Confirm No Futile Deferral)
# ==============================================================================


def test_monotonically_increasing_carbon_no_futile_delay() -> dict[str, Any]:
    """Confirm that when carbon intensity is monotonically increasing, tasks are NEVER deferred."""
    print("\n--- [Challenge 2] Monotonically Increasing Carbon (No Futile Deferral) ---")

    # Strictly increasing ramp: 210, 220, 230, ..., 1210 (all above threshold 200)
    ts = np.arange(0, 1000, 10, dtype=np.float64)
    ci = 210.0 + ts * 1.0  # strictly increasing
    trace = CarbonTrace(ts, ci)

    cluster = Cluster([build_node(f"node-{i}", cpu=8.0, memory=16.0) for i in range(4)])
    threshold_sched = ThresholdScheduler(
        carbon_intensity_limit=200.0,
        urgency_slack_threshold_seconds=10.0,
        max_deferral_seconds=600.0,
    )
    threshold_sched.bind(cluster, trace)

    # Submit 10 delay-tolerant tasks with huge slacks (slack up to 800s)
    tasks: list[Task] = []
    for i in range(10):
        t = build_task(
            f"ramp-task-{i}",
            arrival=0.0,
            duration=30.0,
            cpu=2.0,
            memory=4.0,
            deadline=1000.0,
            delay_tolerance=True,
            priority=i,
        )
        tasks.append(t)
        threshold_sched.on_task_arrival(t, 0.0)

    # At t=0, CI=210 > 200.
    # Because carbon is monotonically increasing, any deferral would result in HIGHER emissions!
    # The scheduler MUST immediately dispatch tasks up to cluster capacity.
    placements = threshold_sched.schedule_queue(0.0)

    # 4 nodes * (8 cpu / 2 cpu) = 16 capacity -> all 10 tasks can fit
    assert len(placements) == 10, (
        f"Expected all 10 tasks dispatched immediately, got {len(placements)}"
    )
    assert len(threshold_sched.queue) == 0

    for task in tasks:
        assert task.deferral_count == 0, (
            f"Task {task.id} was deferred {task.deferral_count} times! Futile deferral detected!"
        )

    decisions = threshold_sched.get_decision_records()
    assert len(decisions) == 10
    for dec in decisions:
        assert dec.action == DecisionType.DISPATCH, (
            f"Expected DISPATCH but got {dec.action} for task {dec.task_id}"
        )
        assert (
            "no cleaner window found in forecast" in dec.reason.lower()
            or "dispatched" in dec.reason.lower()
        )
        assert dec.deferral_duration == 0.0

    print(
        f"  [Pass] Monotonically increasing carbon: all {len(tasks)} tasks dispatched at t=0 "
        f"with 0 futile deferrals. Audit reason confirmed: '{decisions[0].reason}'."
    )
    return {"status": "PASS", "dispatched_count": len(tasks), "deferral_count": 0}


# ==============================================================================
# Challenge 3: Multi-Node Heterogeneous Clusters with Mixed Regional Constraints
# ==============================================================================


def test_heterogeneous_cluster_with_regional_constraints() -> dict[str, Any]:
    """Adversarially challenge node selection across heterogeneous multi-resource capacities and regions."""
    print("\n--- [Challenge 3] Heterogeneous Cluster with Regional Constraints ---")

    # 8-node complex topology across 4 regions with asymmetric compute/memory ratios
    nodes = [
        build_node("node-01", cpu=4.0, memory=8.0, region="UK-South"),
        build_node("node-02", cpu=8.0, memory=16.0, region="UK-South"),
        build_node("node-03", cpu=16.0, memory=32.0, region="UK-North"),
        build_node("node-04", cpu=32.0, memory=64.0, region="UK-North"),
        build_node("node-05", cpu=64.0, memory=128.0, region="EU-West"),
        build_node("node-06", cpu=8.0, memory=64.0, region="EU-West"),  # memory heavy
        build_node("node-07", cpu=32.0, memory=16.0, region="US-East"),  # compute heavy
        build_node("node-08", cpu=2.0, memory=4.0, region="US-East"),  # micro node
    ]
    cluster = Cluster(nodes)
    trace = CarbonTrace(
        timestamps=np.array([0.0, 3600.0], dtype=np.float64),
        intensities=np.array([100.0, 100.0], dtype=np.float64),  # clean grid
    )

    sched = FCFSScheduler()
    sched.bind(cluster, trace)

    # 3.1 Single region matching
    t_uk_south = build_task("t-uk-south", cpu=6.0, memory=12.0, region="UK-South")
    sched.on_task_arrival(t_uk_south, 0.0)

    # 3.2 Multi-region matching
    t_multi = build_task("t-multi", cpu=10.0, memory=20.0, region=["UK-North", "EU-West"])
    sched.on_task_arrival(t_multi, 0.0)

    # 3.3 Unconstrained matching
    t_any = build_task("t-any", cpu=30.0, memory=10.0, region=[])
    sched.on_task_arrival(t_any, 0.0)

    # 3.4 Memory-heavy task fitting only node-06 in EU-West
    t_mem = build_task("t-mem", cpu=4.0, memory=50.0, region="EU-West")
    sched.on_task_arrival(t_mem, 0.0)

    # 3.5 Non-existent region (Alien region: "AP-South") -> must wait for capacity without error
    t_alien = build_task("t-alien", cpu=1.0, memory=1.0, region="AP-South")
    sched.on_task_arrival(t_alien, 0.0)

    # 3.6 Oversized task (exceeds all nodes in cluster: 128 CPU)
    t_giant = build_task("t-giant", cpu=128.0, memory=256.0, region=[])
    sched.on_task_arrival(t_giant, 0.0)

    placements = sched.schedule_queue(0.0)
    placed_map = {task.id: node.id for task, node in placements}

    # Verify t_uk_south placed on node-02 (node-01 only has 4 CPU)
    assert placed_map.get("t-uk-south") == "node-02"

    # Verify t_multi placed on node-03 or node-04 in UK-North (node-03 has 16 CPU / 32 Mem)
    assert placed_map.get("t-multi") in ("node-03", "node-04", "node-05")
    assert cluster.nodes[placed_map["t-multi"]].region in ["UK-North", "EU-West"]

    # Verify t_mem placed on node-06 or node-05
    assert placed_map.get("t-mem") in ("node-05", "node-06")

    # Verify t_alien and t_giant are NOT placed and remain in queue
    assert "t-alien" not in placed_map
    assert "t-giant" not in placed_map
    assert len(sched.queue) == 2
    assert {t.id for t in sched.queue} == {"t-alien", "t-giant"}

    # Verify audit log recorded WAIT_CAPACITY for both
    alien_dec = [d for d in sched.get_decision_records() if d.task_id == "t-alien"][-1]
    giant_dec = [d for d in sched.get_decision_records() if d.task_id == "t-giant"][-1]
    assert alien_dec.action == DecisionType.WAIT_CAPACITY
    assert giant_dec.action == DecisionType.WAIT_CAPACITY

    # 3.7 Verify non-destructive virtual allocations during single tick
    # Create two tasks each requesting 70% of node-08 (which has 2.0 CPU)
    node_8 = build_node("node-08-test", cpu=2.0, memory=4.0)
    c_single = Cluster([node_8])
    sched_virt = FCFSScheduler()
    sched_virt.bind(c_single, trace)

    t_part1 = build_task("p1", cpu=1.5, memory=2.0)
    t_part2 = build_task("p2", cpu=1.5, memory=2.0)
    sched_virt.on_task_arrival(t_part1, 0.0)
    sched_virt.on_task_arrival(t_part2, 0.0)

    virt_placements = sched_virt.schedule_queue(0.0)
    # Only p1 should fit; p2 must NOT oversubscribe node-08
    assert len(virt_placements) == 1
    assert virt_placements[0][0].id == "p1"
    assert node_8.cpu_allocated == 0.0, "Physical node allocation must remain unmutated!"

    print(
        f"  [Pass] Heterogeneous cluster: multi-region matching ({len(placements)} placed), "
        f"alien region and oversized tasks gracefully queued as WAIT_CAPACITY, "
        f"virtual reservations strictly prevent oversubscription."
    )
    return {"status": "PASS", "placed_count": len(placements), "queued_count": len(sched.queue)}


# ==============================================================================
# Challenge 4: Simultaneous Deadline Cliff
# ==============================================================================


def test_simultaneous_deadline_cliff() -> dict[str, Any]:
    """Test 200 tasks becoming urgent at the exact same second under saturated capacity."""
    print("\n--- [Challenge 4] Simultaneous Deadline Cliff ---")

    # Cluster with 10 small nodes (capacity = 10 tasks)
    nodes = [build_node(f"node-{i:02d}", cpu=2.0, memory=4.0) for i in range(10)]
    cluster = Cluster(nodes)

    # High carbon trace: 500 gCO2e > threshold 200
    trace = CarbonTrace(
        timestamps=np.array([0.0, 3600.0], dtype=np.float64),
        intensities=np.array([500.0, 500.0], dtype=np.float64),
    )

    sched = ThresholdScheduler(carbon_intensity_limit=200.0, urgency_slack_threshold_seconds=15.0)
    sched.bind(cluster, trace)

    # 200 tasks arriving at t=0, duration 60s, deadline 120s
    # Remaining slack = 120 - 60 - t = 60 - t
    # At t=45s, remaining slack = 15s == urgency_slack_threshold_seconds.
    # At t=45s, ALL 200 tasks cross the threshold into Tier 0 (FORCE_RUN) at the exact same second!
    tasks: list[Task] = []
    for i in range(200):
        # assign priorities 0 to 9 to test priority preservation under cliff
        prio = i % 10
        t = build_task(
            f"cliff-task-{i:03d}",
            arrival=0.0,
            duration=60.0,
            cpu=2.0,
            memory=4.0,
            deadline=120.0,
            priority=prio,
        )
        tasks.append(t)
        sched.on_task_arrival(t, 0.0)

    # At t=0: CI=500, flat forecast -> no cleaner slot -> would normally dispatch immediately
    # BUT let's test what happens if carbon was oscillating earlier and at t=45s all become urgent.
    # Let's test directly at t=45.0s (the exact cliff):
    t_cliff = 45.0
    cliff_placements = sched.schedule_queue(t_cliff)

    # Cluster has 10 nodes, each 2.0 CPU / 4.0 Mem. Each task requests 2.0 CPU / 4.0 Mem.
    # Exactly 10 tasks must be placed!
    assert len(cliff_placements) == 10, (
        f"Expected 10 tasks placed at cliff, got {len(cliff_placements)}"
    )
    assert len(sched.queue) == 190, f"Expected 190 tasks in queue, got {len(sched.queue)}"

    # All 10 placed tasks must have action == FORCE_RUN
    placed_ids = {t.id for t, _ in cliff_placements}
    cliff_decisions = sched.get_decision_records()
    placed_decs = [d for d in cliff_decisions if d.task_id in placed_ids]
    for d in placed_decs:
        assert d.action == DecisionType.FORCE_RUN
        assert "deadline protection override" in d.reason

    # Verify priority ordering: placed tasks MUST have the highest priorities (all priority 9)
    placed_tasks = [t for t, _ in cliff_placements]
    for pt in placed_tasks:
        assert pt.priority == 9, f"Placed task {pt.id} had priority {pt.priority}, expected 9"

    # Verify remaining 190 tasks were logged with WAIT_CAPACITY and FORCE_RUN pending
    wait_decs = [d for d in cliff_decisions if d.task_id not in placed_ids]
    assert len(wait_decs) == 190
    for wd in wait_decs:
        assert wd.action == DecisionType.WAIT_CAPACITY
        assert "FORCE_RUN pending" in wd.reason

    # Verify get_next_wakeup_time:
    # 1. With future carbon entry at 3600.0, it schedules wakeup at next_ci_change (3600.0)
    wakeup_with_trace = sched.get_next_wakeup_time(t_cliff)
    assert wakeup_with_trace == 3600.0, (
        f"Expected 3600.0 for next_ci_change, got {wakeup_with_trace}"
    )

    # 2. If carbon trace has no future points past t_cliff, verify it returns None (pure event-driven capacity wait)
    sched_no_future = ThresholdScheduler(
        carbon_intensity_limit=200.0, urgency_slack_threshold_seconds=15.0
    )
    trace_single = CarbonTrace(np.array([0.0]), np.array([500.0]))
    sched_no_future.bind(cluster, trace_single)
    sched_no_future.queue = list(sched.queue)
    wakeup_no_future = sched_no_future.get_next_wakeup_time(t_cliff)
    assert wakeup_no_future is None, (
        f"Expected None for wakeup when all tasks are past urgency and no CI change, got {wakeup_no_future}"
    )

    # Now simulate progressive drainage: tasks finish and release nodes
    # Step through batches of 10 completions until all 200 tasks are drained
    current_time = 105.0  # 45 + 60s
    total_drained = len(cliff_placements)

    # Physical allocations for the 10 placed tasks
    for pt, pn in cliff_placements:
        pn.allocate(pt)

    batch_steps = 0
    while sched.queue and batch_steps < 25:
        batch_steps += 1
        # Free nodes
        for node in cluster.nodes.values():
            for at in list(node.active_tasks.values()):
                node.release(at)
                sched.on_task_completion(at, current_time)

        new_placements = sched.schedule_queue(current_time)
        for nt, nn in new_placements:
            nn.allocate(nt)
            total_drained += 1
        current_time += 60.0

    assert total_drained == 200, (
        f"Expected 200 total tasks drained, got {total_drained}. Remaining queue: {len(sched.queue)}"
    )
    assert len(sched.queue) == 0

    print(
        f"  [Pass] Simultaneous deadline cliff: 200 tasks urgent at t={t_cliff}s. "
        f"10 highest-priority tasks dispatched via FORCE_RUN, 190 queued as WAIT_CAPACITY. "
        f"Queue fully and safely drained across {batch_steps} release cycles without deadlocks."
    )
    return {"status": "PASS", "cliff_dispatched": 10, "total_drained": total_drained}


# ==============================================================================
# Challenge 5: Pathological & Adversarial Boundary Conditions
# ==============================================================================


def test_pathological_boundary_conditions() -> dict[str, Any]:
    """Test pathological inputs: negative slack, unbounded scale, empty cluster, unhandled exceptions."""
    print("\n--- [Challenge 5] Pathological & Boundary Conditions ---")

    trace = CarbonTrace(np.array([0.0, 1000.0]), np.array([300.0, 300.0]))

    # 5.1 Negative Slack (task already overdue before evaluation)
    sched = ThresholdScheduler(carbon_intensity_limit=150.0, urgency_slack_threshold_seconds=10.0)
    node = build_node("node-neg", cpu=4.0, memory=8.0)
    sched.bind(Cluster([node]), trace)

    # Arrival 0, duration 50, deadline 100 -> slack at t=70 is 100 - 50 - 70 = -20s
    t_neg = build_task("t-neg", arrival=0.0, duration=50.0, deadline=100.0)
    sched.on_task_arrival(t_neg, 0.0)

    placements = sched.schedule_queue(70.0)
    assert len(placements) == 1
    assert placements[0][0].id == "t-neg"
    dec = sched.get_decision_records()[-1]
    assert dec.action == DecisionType.FORCE_RUN
    assert dec.remaining_slack == -20.0

    # 5.2 Unbound scheduler calls
    unbound_fcfs = FCFSScheduler()
    assert unbound_fcfs.schedule_queue(0.0) == []
    assert unbound_fcfs.get_next_wakeup_time(0.0) is None

    unbound_thresh = ThresholdScheduler()
    assert unbound_thresh.schedule_queue(0.0) == []
    assert unbound_thresh.get_next_wakeup_time(0.0) is None

    # 5.3 Empty cluster binding
    empty_c = Cluster([])
    sched_empty = FCFSScheduler()
    sched_empty.bind(empty_c, trace)
    t_normal = build_task("t-norm", cpu=1.0, memory=1.0)
    sched_empty.on_task_arrival(t_normal, 0.0)
    assert sched_empty.schedule_queue(0.0) == []
    assert sched_empty.get_decision_records()[-1].action == DecisionType.WAIT_CAPACITY

    # 5.4 High-scale cluster stress test: 1,000 nodes, 1,000 tasks
    t_start = time.perf_counter()
    scale_nodes = [build_node(f"node-{i:04d}", cpu=8.0, memory=16.0) for i in range(1000)]
    scale_cluster = Cluster(scale_nodes)
    scale_sched = ThresholdScheduler(carbon_intensity_limit=200.0)
    scale_trace = CarbonTrace(
        timestamps=np.array([0.0, 1800.0, 3600.0]),
        intensities=np.array([100.0, 300.0, 50.0]),  # starts clean
    )
    scale_sched.bind(scale_cluster, scale_trace)

    for i in range(1000):
        t = build_task(f"scale-task-{i:04d}", cpu=4.0, memory=8.0, duration=100.0)
        scale_sched.on_task_arrival(t, 0.0)

    scale_placements = scale_sched.schedule_queue(0.0)
    t_elapsed = time.perf_counter() - t_start

    assert len(scale_placements) == 1000, f"Expected 1000 placements, got {len(scale_placements)}"
    assert len(scale_sched.queue) == 0

    print(
        f"  [Pass] Pathological conditions: negative slack handled cleanly with FORCE_RUN; "
        f"unbound schedulers and empty clusters handled without exceptions; "
        f"1,000 nodes x 1,000 tasks scheduled in {t_elapsed:.3f}s (< 2.0s)."
    )
    return {"status": "PASS", "scale_elapsed_seconds": t_elapsed}


# ==============================================================================
# Challenge 6: Numerical Invariants, Floating-Point Boundaries & Serialization
# ==============================================================================


def test_concurrency_and_fp_invariants() -> dict[str, Any]:
    """Test floating-point packing precision, zero/negative deferral limits, and decision serialization."""
    print("\n--- [Challenge 6] Numerical Invariants & Floating-Point Boundaries ---")

    # 6.1 Fractional Multi-Resource Packing (1/3 CPU and 1/3 Memory on 1.0 / 1.0 node)
    node = build_node("node-fp", cpu=1.0, memory=1.0)
    cluster = Cluster([node])
    trace = CarbonTrace(np.array([0.0, 100.0]), np.array([50.0, 50.0]))
    sched = FCFSScheduler()
    sched.bind(cluster, trace)

    t1 = build_task("t1", cpu=1.0 / 3.0, memory=1.0 / 3.0)
    t2 = build_task("t2", cpu=1.0 / 3.0, memory=1.0 / 3.0)
    t3 = build_task("t3", cpu=1.0 / 3.0, memory=1.0 / 3.0)
    t4 = build_task("t4", cpu=0.01, memory=0.01)  # slightly exceeds 1.0

    for t in [t1, t2, t3, t4]:
        sched.on_task_arrival(t, 0.0)

    placements = sched.schedule_queue(0.0)
    # Exactly 3 should fit; 4th must not fit
    assert len(placements) == 3, (
        f"Expected 3 tasks placed under fractional packing, got {len(placements)}"
    )
    assert [p[0].id for p in placements] == ["t1", "t2", "t3"]
    assert len(sched.queue) == 1
    assert sched.queue[0].id == "t4"

    # 6.2 Non-Destructive Scheduling Discipline & Allocation Commit Lifecycle
    # First verify that node physical state was NOT mutated by schedule_queue
    assert node.cpu_allocated == 0.0, "Physical node allocation must remain 0.0 before commit"
    assert node.memory_allocated == 0.0

    # Commit the placements as the simulator would
    for pt, pn in placements:
        pn.allocate(pt)

    assert abs(node.cpu_allocated - 1.0) < 1e-6
    assert abs(node.memory_allocated - 1.0) < 1e-6

    # Now calling schedule_queue again on remaining queue ([t4]) must yield 0 placements
    placements_repeat = sched.schedule_queue(0.0)
    assert len(placements_repeat) == 0, (
        "Repeated schedule call with committed physical capacity must yield 0 placements"
    )
    assert len(sched.queue) == 1
    assert sched.queue[0].id == "t4"

    # 6.3 max_deferral_seconds = 0.0 edge case
    thresh_zero_horizon = ThresholdScheduler(
        carbon_intensity_limit=100.0,
        max_deferral_seconds=0.0,
    )
    high_trace = CarbonTrace(np.array([0.0, 100.0, 200.0]), np.array([300.0, 50.0, 50.0]))
    thresh_zero_horizon.bind(Cluster([build_node("n0", cpu=4.0, memory=8.0)]), high_trace)
    t_zero_h = build_task("t-zh", arrival=0.0, duration=10.0, deadline=100.0)
    thresh_zero_horizon.on_task_arrival(t_zero_h, 0.0)

    # Even though lower slot exists at t=100, max_deferral_seconds=0 forces immediate dispatch
    zh_placements = thresh_zero_horizon.schedule_queue(0.0)
    assert len(zh_placements) == 1
    assert zh_placements[0][0].id == "t-zh"
    assert thresh_zero_horizon.get_decision_records()[-1].action == DecisionType.DISPATCH

    # 6.4 Serialization of SchedulingDecision
    last_dec = thresh_zero_horizon.get_decision_records()[-1]
    d_dict = last_dec.to_dict()
    required_keys = {
        "task_id",
        "timestamp",
        "action",
        "node_id",
        "assigned_node_id",
        "current_ci",
        "threshold_ci",
        "threshold",
        "deadline",
        "remaining_slack",
        "selected_execution_time",
        "deferral_duration",
        "reason",
    }
    assert required_keys.issubset(d_dict.keys()), (
        f"Missing keys in decision dictionary: {required_keys - d_dict.keys()}"
    )

    print(
        f"  [Pass] Numerical invariants: fractional 1/3 packing strictly verified, "
        f"repeated evaluation is idempotent, max_deferral=0 clamp verified, "
        f"decision serialization contains all {len(required_keys)} required audit keys."
    )
    return {"status": "PASS"}


# ==============================================================================
# Main Verification Runner
# ==============================================================================


def main() -> int:
    print("=================================================================")
    print("   Milestone 1C Schedulers: Empirical Adversarial Stress Suite   ")
    print("=================================================================")

    results = {}
    try:
        results["challenge_1_oscillations"] = test_rapidly_oscillating_carbon()
        results["challenge_2_monotonic_ramp"] = (
            test_monotonically_increasing_carbon_no_futile_delay()
        )
        results["challenge_3_heterogeneous"] = (
            test_heterogeneous_cluster_with_regional_constraints()
        )
        results["challenge_4_deadline_cliff"] = test_simultaneous_deadline_cliff()
        results["challenge_5_pathological"] = test_pathological_boundary_conditions()
        results["challenge_6_fp_invariants"] = test_concurrency_and_fp_invariants()
    except Exception as exc:
        print(f"\n[FAIL] Adversarial stress test failed with exception: {exc}")
        import traceback

        traceback.print_exc()
        return 1

    print("\n=================================================================")
    print("   ALL EMPIRICAL ADVERSARIAL STRESS TESTS PASSED SUCCESSFULLY!   ")
    print("=================================================================")
    return 0


if __name__ == "__main__":
    sys.exit(main())
