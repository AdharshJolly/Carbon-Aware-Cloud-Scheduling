"""Hand-computed checks for node sleep/wake accounting.

Node: 10 vCPU, P_idle=100 W, P_max=200 W, sleep 10 W. Timeout 600 s, wake 120 s, flat CI 200.
"""

import numpy as np
import pytest

from carbon_aware_scheduling.models import CarbonTrace, Cluster, Node, Task
from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler
from carbon_aware_scheduling.simulation.engine import PowerManagement, SimulationEngine

pytestmark = pytest.mark.regression
SIM = 7200.0
PM = PowerManagement(idle_timeout_seconds=600.0, wake_seconds=120.0, p_sleep_watts=10.0)


def _run(tasks, pm=PM):
    t = np.arange(0, SIM + 1, 1800.0)
    trace = CarbonTrace(t, np.full_like(t, 200.0))
    cluster = Cluster([Node(id="n0", cpu_capacity=10, memory_capacity=100, p_idle=100, p_max=200)])
    eng = SimulationEngine(
        cluster, trace, FCFSScheduler(), tasks, SIM, "linear", 300.0, 42, power_management=pm
    )
    return eng.run()


def _task(arrival: float, duration: float = 1000.0) -> Task:
    return Task(
        id="a",
        arrival_time=arrival,
        duration=duration,
        cpu_request=5.0,
        memory_request=1.0,
        deadline=arrival + duration + 10_000.0,
    )


def test_idle_cluster_sleeps_after_timeout():
    res = _run([])
    # 100 W * 600 s + 10 W * 6600 s = 126000 J
    assert res.total_energy_kwh == pytest.approx(126000 / 3.6e6)
    assert res.total_carbon_gco2 == pytest.approx(126000 / 3.6e6 * 200)
    assert res.wake_count == 0


def test_task_wakes_sleeping_node_and_starts_late():
    res = _run([_task(3000.0)])
    # 60000 + 24000 (asleep) + 18000 (wake, 150 W) + 150000 (run) + 60000 (idle) + 24800 = 336800 J
    assert res.total_energy_kwh == pytest.approx(336800 / 3.6e6)
    assert res.wake_count == 1
    assert res.tasks[0].start_time == pytest.approx(3120.0)
    assert res.total_energy_kwh == pytest.approx(res.idle_energy_kwh + res.dynamic_energy_kwh)


def test_task_before_timeout_does_not_wake():
    res = _run([_task(300.0)])
    assert res.wake_count == 0
    assert res.tasks[0].start_time == pytest.approx(300.0)


def test_sleep_reduces_energy_for_sparse_load():
    asleep = _run([_task(3000.0)]).total_energy_kwh
    always_on = _run([_task(3000.0)], pm=None).total_energy_kwh
    assert asleep < always_on
