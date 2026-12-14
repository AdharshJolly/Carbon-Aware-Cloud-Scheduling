"""Regression tests pinning energy/carbon accounting to hand-computed values.

Reference setup: one node, 10 vCPU, P_idle=100 W, P_max=200 W (so 10 W per vCPU dynamic).
These values are derived by hand from P(u) = P_idle + (P_max - P_idle) * u and
E[kWh] = P[W] * t[s] / 3.6e6, integrated over every carbon-intensity interval.
"""

import numpy as np
import pytest

from carbon_aware_scheduling.models import CarbonTrace, Cluster, Node, Task
from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler
from carbon_aware_scheduling.simulation.engine import SimulationEngine

SIM = 7200.0


def _cluster(n_nodes: int = 1) -> Cluster:
    return Cluster(
        [
            Node(id=f"n{i}", cpu_capacity=10.0, memory_capacity=100.0, p_idle=100.0, p_max=200.0)
            for i in range(n_nodes)
        ]
    )


def _task(tid: str, arrival: float = 0.0, cpu: float = 5.0, duration: float = 3600.0) -> Task:
    return Task(
        id=tid,
        arrival_time=arrival,
        duration=duration,
        cpu_request=cpu,
        memory_request=1.0,
        deadline=arrival + duration + 10_000.0,
    )


def _flat(ci: float) -> CarbonTrace:
    times = np.arange(0, SIM + 1, 1800.0)
    return CarbonTrace(times, np.full_like(times, ci))


def _run(tasks, trace, n_nodes: int = 1):
    eng = SimulationEngine(_cluster(n_nodes), trace, FCFSScheduler(), tasks, SIM, "linear", 300.0)
    return eng.run()


@pytest.mark.regression
def test_idle_only_cluster_still_consumes_energy() -> None:
    """No tasks: 2 nodes x 100 W x 2 h = 0.4 kWh; at 200 g/kWh = 80 g."""
    res = _run([], _flat(200.0), n_nodes=2)
    assert res.total_energy_kwh == pytest.approx(0.4)
    assert res.total_carbon_gco2 == pytest.approx(80.0)
    assert res.idle_energy_kwh == pytest.approx(0.4)
    assert res.dynamic_energy_kwh == pytest.approx(0.0)


@pytest.mark.regression
def test_single_task_total_and_attribution() -> None:
    """idle 0.2 kWh + dynamic (50 W x 1 h = 0.05 kWh) = 0.25 kWh -> 50 g at 200 g/kWh."""
    res = _run([_task("a")], _flat(200.0))
    assert res.total_energy_kwh == pytest.approx(0.25)
    assert res.total_carbon_gco2 == pytest.approx(50.0)
    t = res.tasks[0]
    assert t.energy_consumed_kwh == pytest.approx(0.05)
    assert t.carbon_emissions_gco2 == pytest.approx(10.0)


@pytest.mark.regression
def test_colocated_tasks_are_not_double_charged() -> None:
    """Two 5-vCPU tasks share a node: node draws 200 W for 1 h. Total = 0.2 + 0.1 kWh."""
    res = _run([_task("a"), _task("b")], _flat(200.0))
    assert res.total_energy_kwh == pytest.approx(0.30)
    for t in res.tasks:
        assert t.energy_consumed_kwh == pytest.approx(0.05)
    assert sum(t.energy_consumed_kwh for t in res.tasks) == pytest.approx(res.dynamic_energy_kwh)


@pytest.mark.regression
def test_carbon_is_integrated_across_intensity_intervals() -> None:
    """Task runs [0, 3600). CI is 100 for the first half hour then 300.

    Dynamic: 50 W -> 0.025 kWh * 100 + 0.025 kWh * 300 = 10 g (not 5 g, not 15 g).
    Idle: 100 W -> 0.05 kWh*100 + 0.15 kWh*300 = 50 g.
    """
    times = np.arange(0, SIM + 1, 1800.0)
    ci = np.where(times < 1800.0, 100.0, 300.0)
    res = _run([_task("a")], CarbonTrace(times, ci))
    assert res.tasks[0].carbon_emissions_gco2 == pytest.approx(10.0)
    assert res.dynamic_carbon_gco2 == pytest.approx(10.0)
    assert res.idle_carbon_gco2 == pytest.approx(50.0)
    assert res.total_carbon_gco2 == pytest.approx(60.0)


@pytest.mark.regression
def test_same_work_costs_same_energy_regardless_of_start_time() -> None:
    """Under flat CI, shifting a job in time must not change energy (old bug: it did)."""
    early = _run([_task("a", arrival=0.0)], _flat(200.0))
    late = _run([_task("a", arrival=3000.0)], _flat(200.0))
    assert early.total_energy_kwh == pytest.approx(late.total_energy_kwh)
    assert early.total_carbon_gco2 == pytest.approx(late.total_carbon_gco2)


@pytest.mark.regression
def test_totals_equal_sum_of_parts_and_telemetry() -> None:
    """total == idle + dynamic, and the telemetry monitor agrees with the integrator."""
    res = _run([_task("a"), _task("b", arrival=900.0, cpu=3.0, duration=1800.0)], _flat(150.0))
    assert res.total_energy_kwh == pytest.approx(res.idle_energy_kwh + res.dynamic_energy_kwh)
    assert res.total_carbon_gco2 == pytest.approx(res.idle_carbon_gco2 + res.dynamic_carbon_gco2)
    tele_kwh = sum(r.interval_energy_kwh for r in res.telemetry)
    assert tele_kwh == pytest.approx(res.total_energy_kwh, rel=1e-6)
