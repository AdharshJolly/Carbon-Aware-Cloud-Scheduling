"""ForecastMinScheduler: hand-computed window choice."""

from carbon_aware_scheduling.models.carbon_trace import CarbonTrace
from carbon_aware_scheduling.models.cluster import Cluster
from carbon_aware_scheduling.models.node import Node
from carbon_aware_scheduling.models.task import Task
from carbon_aware_scheduling.scheduler import DecisionType, ForecastMinScheduler


def _setup(ci: list[float], duration: float, deadline: float, **kw: float):
    trace = CarbonTrace([i * 1800.0 for i in range(len(ci))], ci)
    node = Node(id="n", cpu_capacity=8, memory_capacity=16, p_idle=100, p_max=200, region="GB")
    cluster = Cluster([node])
    sched = ForecastMinScheduler(urgency_slack_threshold_seconds=0.0, **kw)
    sched.bind(cluster, trace)
    task = Task(
        id="t",
        arrival_time=0.0,
        duration=duration,
        cpu_request=2,
        memory_request=4,
        deadline=deadline,
        delay_tolerance=True,
        priority=0,
        region_constraints=["GB"],
    )
    sched.queue.append(task)
    return sched, task


def test_defers_to_cheapest_window_not_cheapest_point() -> None:
    # 1800 s task, 1800 s steps: window means start 0 -> 250, 1800 -> 175, 3600 -> 150.
    sched, task = _setup([300, 200, 150, 150, 400], 1800.0, deadline=7200.0)
    assert sched.schedule_queue(0.0) == []
    d = sched.decision_log[-1] if hasattr(sched, "decision_log") else None
    assert sched._target_wakeups["t"] == 3600.0  # first of the two 150 intervals
    assert d is None or d.action == DecisionType.DEFER


def test_dispatches_now_when_now_is_cheapest() -> None:
    sched, _ = _setup([100, 200, 300, 400, 500], 1800.0, deadline=9000.0)
    placements = sched.schedule_queue(0.0)
    assert len(placements) == 1


def test_respects_deadline() -> None:
    # Cheapest window starts at 5400 but latest feasible start is 1800 (deadline 3600).
    sched, _ = _setup([300, 250, 200, 100, 100], 1800.0, deadline=3600.0)
    sched.schedule_queue(0.0)
    assert sched._target_wakeups["t"] == 1800.0


def test_min_improvement_blocks_marginal_deferral() -> None:
    sched, _ = _setup([100, 99, 300, 300, 300], 1800.0, deadline=9000.0, min_improvement=0.05)
    assert len(sched.schedule_queue(0.0)) == 1
