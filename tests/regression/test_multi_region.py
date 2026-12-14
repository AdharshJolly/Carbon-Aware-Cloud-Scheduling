"""Multi-region accounting and spatial placement, pinned to hand-computed values.

Setup: node n0 in GB (flat 300 g/kWh) and node n1 in FR (flat 50 g/kWh); each 10 vCPU,
P_idle=100 W, P_max=200 W; 2 h horizon. One task: 5 vCPU for 1 h -> 50 W dynamic = 0.05 kWh.
Idle: 100 W x 2 h = 0.2 kWh per node.
"""

import numpy as np
import pytest

from carbon_aware_scheduling.models import CarbonTrace, Cluster, Node, Task
from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler
from carbon_aware_scheduling.scheduler.spatial import LowestCarbonRegionScheduler
from carbon_aware_scheduling.simulation.engine import SimulationEngine

SIM = 7200.0


def _cluster() -> Cluster:
    return Cluster(
        [
            Node("n0", 10.0, 100.0, 100.0, 200.0, region="GB"),
            Node("n1", 10.0, 100.0, 100.0, 200.0, region="FR"),
        ]
    )


def _flat(ci: float) -> CarbonTrace:
    times = np.arange(0, SIM + 1, 1800.0)
    return CarbonTrace(times, np.full_like(times, ci))


def _task(regions: list[str]) -> Task:
    return Task(
        id="t",
        arrival_time=0.0,
        duration=3600.0,
        cpu_request=5.0,
        memory_request=1.0,
        deadline=50_000.0,
        region_constraints=regions,
    )


def _run(scheduler, regions: list[str]):
    traces = {"GB": _flat(300.0), "FR": _flat(50.0)}
    eng = SimulationEngine(
        _cluster(), traces["GB"], scheduler, [_task(regions)], SIM, "linear", 300.0,
        region_traces=traces,
    )  # fmt: skip
    return eng.run()


@pytest.mark.regression
def test_first_fit_uses_gb_and_charges_gb_intensity() -> None:
    """FCFS first-fit -> n0 (GB). idle 60 + 10 (FR idle) + dynamic 0.05 x 300 = 15 -> 85 g."""
    res = _run(FCFSScheduler(), ["GB", "FR"])
    assert res.total_carbon_gco2 == pytest.approx(85.0)
    assert res.carbon_by_region["GB"] == pytest.approx(75.0)
    assert res.carbon_by_region["FR"] == pytest.approx(10.0)


@pytest.mark.regression
def test_lowest_carbon_region_moves_task_to_fr() -> None:
    """Task on FR: dynamic 0.05 x 50 = 2.5 g -> total 60 + 10 + 2.5 = 72.5 g."""
    res = _run(LowestCarbonRegionScheduler(), ["GB", "FR"])
    assert res.total_carbon_gco2 == pytest.approx(72.5)
    assert res.carbon_by_region["GB"] == pytest.approx(60.0)
    assert res.carbon_by_region["FR"] == pytest.approx(12.5)
    assert res.tasks[0].assigned_node_id == "n1"


@pytest.mark.regression
def test_region_constraint_is_respected() -> None:
    """A GB-only task must stay in GB even though FR is cleaner."""
    res = _run(LowestCarbonRegionScheduler(), ["GB"])
    assert res.tasks[0].assigned_node_id == "n0"
    assert res.total_carbon_gco2 == pytest.approx(85.0)


@pytest.mark.regression
def test_region_breakdown_sums_to_total() -> None:
    res = _run(LowestCarbonRegionScheduler(), ["GB", "FR"])
    assert sum(res.carbon_by_region.values()) == pytest.approx(res.total_carbon_gco2)
    assert sum(res.energy_by_region.values()) == pytest.approx(res.total_energy_kwh)


@pytest.mark.regression
def test_single_trace_behaviour_unchanged() -> None:
    """Without region_traces every node uses the one trace (200 g/kWh): 0.45 kWh -> 90 g."""
    eng = SimulationEngine(_cluster(), _flat(200.0), FCFSScheduler(), [_task(["GB"])], SIM)
    res = eng.run()
    assert res.total_carbon_gco2 == pytest.approx(0.45 * 200.0)
