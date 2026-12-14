"""Wake-aware Threshold: prefers awake nodes and reserves the wake delay in its urgency margin."""

import numpy as np

from carbon_aware_scheduling.models.carbon_trace import CarbonTrace
from carbon_aware_scheduling.models.cluster import Cluster
from carbon_aware_scheduling.models.node import Node
from carbon_aware_scheduling.models.task import Task
from carbon_aware_scheduling.scheduler.threshold import ThresholdScheduler


def _node(node_id: str) -> Node:
    return Node(
        id=node_id, cpu_capacity=8.0, memory_capacity=16.0, p_idle=100.0, p_max=250.0, region="GB"
    )


def create_mock_task(task_id: str, arrival: float, duration: float, deadline: float) -> Task:
    return Task(
        id=task_id,
        arrival_time=arrival,
        duration=duration,
        cpu_request=2.0,
        memory_request=4.0,
        deadline=deadline,
        delay_tolerance=True,
        priority=0,
        region_constraints=["GB"],
    )


def _bound(wake_aware: bool, asleep: set[str], wake_seconds: float = 120.0) -> ThresholdScheduler:
    sched = ThresholdScheduler(
        carbon_intensity_limit=200.0, urgency_slack_threshold_seconds=300.0, wake_aware=wake_aware
    )
    cluster = Cluster([_node("n1"), _node("n2")])
    sched.bind(
        cluster,
        CarbonTrace(timestamps=np.array([0.0, 3600.0]), intensities=np.array([100.0, 100.0])),
    )
    sched.asleep_nodes = asleep
    sched.wake_seconds = wake_seconds
    return sched


def test_prefers_awake_node_over_lower_id_sleeping_node() -> None:
    sched = _bound(True, {"n1"})
    task = create_mock_task("t1", arrival=0.0, duration=100.0, deadline=5000.0)
    sched.on_task_arrival(task, 0.0)
    ((placed, node),) = sched.schedule_queue(0.0)
    assert node.id == "n2"


def test_default_ignores_sleep_state() -> None:
    sched = _bound(False, {"n1"})
    task = create_mock_task("t1", arrival=0.0, duration=100.0, deadline=5000.0)
    sched.on_task_arrival(task, 0.0)
    ((placed, node),) = sched.schedule_queue(0.0)
    assert node.id == "n1"


def test_falls_back_to_sleeping_node_when_all_asleep() -> None:
    sched = _bound(True, {"n1", "n2"})
    task = create_mock_task("t1", arrival=0.0, duration=100.0, deadline=5000.0)
    sched.on_task_arrival(task, 0.0)
    ((placed, node),) = sched.schedule_queue(0.0)
    assert node.id == "n1"


def test_urgency_margin_includes_wake_delay() -> None:
    assert _bound(True, set()).urgency_margin_seconds == 420.0
    assert _bound(False, set()).urgency_margin_seconds == 300.0
