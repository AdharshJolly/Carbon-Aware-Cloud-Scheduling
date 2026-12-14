"""Hand-computed checks for the offline dynamic-carbon lower bound."""

import numpy as np
import pytest

from carbon_aware_scheduling.evaluation.optimal import (
    dynamic_watts_per_cpu,
    optimality_gap,
    task_carbon_bounds,
)
from carbon_aware_scheduling.models import CarbonTrace, Cluster, Node, Task
from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler
from carbon_aware_scheduling.scheduler.threshold import ThresholdScheduler
from carbon_aware_scheduling.simulation.engine import SimulationEngine

pytestmark = pytest.mark.regression
WPC = 10.0  # (200-100)/10 vCPU


def _cluster() -> Cluster:
    return Cluster([Node(id="n0", cpu_capacity=10, memory_capacity=100, p_idle=100, p_max=200)])


def _trace() -> CarbonTrace:
    # CI: 300 for [0,3600), 100 for [3600,7200), 300 after
    t = np.arange(0, 14401, 1800.0)
    ci = np.where((t >= 3600) & (t < 7200), 100.0, 300.0)
    return CarbonTrace(t, ci)


def _task(slack: float, arrival: float = 0.0) -> Task:
    return Task(
        id="a",
        arrival_time=arrival,
        duration=3600.0,
        cpu_request=5.0,
        memory_request=1.0,
        deadline=arrival + 3600.0 + slack,
    )


def test_no_slack_bound_equals_arrival_carbon():
    # 5 vCPU * 10 W = 50 W for 1 h at CI 300 -> 0.05 kWh * 300 = 15 g
    at_arrival, best = task_carbon_bounds(_task(0.0), _trace(), WPC, 14400.0)
    assert at_arrival == pytest.approx(15.0)
    assert best == pytest.approx(15.0)


def test_slack_lets_task_hit_clean_window():
    # with 1 h slack the task can run fully in the CI=100 window -> 0.05 * 100 = 5 g
    at_arrival, best = task_carbon_bounds(_task(3600.0), _trace(), WPC, 14400.0)
    assert at_arrival == pytest.approx(15.0)
    assert best == pytest.approx(5.0)


def test_partial_slack_gives_partial_saving():
    # 30 min slack: best start 1800 -> 30 min at 300 + 30 min at 100 -> 0.025*300+0.025*100=10 g
    _, best = task_carbon_bounds(_task(1800.0), _trace(), WPC, 14400.0)
    assert best == pytest.approx(10.0)


def test_horizon_caps_latest_start():
    _, best = task_carbon_bounds(_task(10_000.0), _trace(), WPC, 7200.0)
    assert best == pytest.approx(5.0)


def test_bound_never_exceeds_a_real_run():
    trace = _trace()
    tasks = [_task(7200.0, arrival=a) for a in (0.0, 600.0, 1200.0)]
    for i, t in enumerate(tasks):
        t.id = f"t{i}"
        t.cpu_request = 2.0
    for sched in (FCFSScheduler(), ThresholdScheduler(carbon_intensity_limit=150.0)):
        cluster = _cluster()
        res = SimulationEngine(cluster, trace, sched, tasks, 14400.0, "linear", 300.0, 42).run()
        gap = optimality_gap(tasks, trace, _cluster(), res.dynamic_carbon_gco2, 14400.0)
        assert gap.lower_bound_gco2 <= res.dynamic_carbon_gco2 + 1e-9
        assert gap.lower_bound_gco2 <= gap.run_at_arrival_gco2 + 1e-9
    assert dynamic_watts_per_cpu(_cluster()) == pytest.approx(WPC)
