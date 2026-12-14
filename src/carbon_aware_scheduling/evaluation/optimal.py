"""Offline lower bound on dynamic carbon: the best any scheduler could do.

Idle-node energy is policy-independent (all nodes stay on for the whole window), so
scheduling can only change *dynamic* carbon. For each task we find the start time in
``[arrival, latest_start]`` that minimises the carbon-intensity integral over its run, using
perfect knowledge of the trace. Capacity limits are ignored, so the sum over tasks is a valid
LOWER BOUND on dynamic carbon (no feasible schedule can beat it). It is tight when the
cluster is lightly loaded and loose when capacity forces tasks to overlap.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from carbon_aware_scheduling.models import CarbonTrace, Cluster, Task

_J_PER_KWH = 3_600_000.0


def _cumulative(trace: CarbonTrace, horizon: float) -> tuple[np.ndarray, np.ndarray]:
    """Breakpoints and cumulative CI integral (g*s/kWh) of the step trace up to ``horizon``."""
    ts = trace.timestamps
    knots = np.unique(np.concatenate(([ts[0]], ts[ts < horizon], [horizon])))
    ci = np.array([trace.get_intensity(t) for t in knots[:-1]])
    cum = np.concatenate(([0.0], np.cumsum(ci * np.diff(knots))))
    return knots, cum


def _integral(knots: np.ndarray, cum: np.ndarray, trace: CarbonTrace, a: float, b: float) -> float:
    def at(t: float) -> float:
        if t <= knots[0]:
            return trace.get_intensity(t) * (t - knots[0])
        i = int(np.searchsorted(knots, t, side="right")) - 1
        i = min(i, len(knots) - 2)
        return float(cum[i] + trace.get_intensity(knots[i]) * (t - knots[i]))

    return at(b) - at(a)


def dynamic_watts_per_cpu(cluster: Cluster) -> float:
    """Smallest dynamic watts per vCPU over nodes (keeps the bound a true lower bound)."""
    return min(
        (n.p_max - n.p_idle) / n.cpu_capacity for n in cluster.nodes.values() if n.cpu_capacity > 0
    )


def task_carbon_bounds(
    task: Task, trace: CarbonTrace, watts_per_cpu: float, horizon: float
) -> tuple[float, float]:
    """Return (carbon if run at arrival, minimum carbon over all feasible start times) in gCO2e.

    The optimum of a piecewise-constant integral over a sliding window is attained where a
    window edge sits on a trace breakpoint, or at a window-range endpoint, so only those
    candidates are evaluated (exact, no time discretisation).
    """
    latest = min(task.deadline, horizon) - task.duration
    earliest = task.arrival_time
    if latest < earliest:
        latest = earliest
    knots, cum = _cumulative(trace, max(horizon, earliest + task.duration))
    cands = {earliest, latest}
    for k in trace.timestamps:
        for s in (float(k), float(k) - task.duration):
            if earliest <= s <= latest:
                cands.add(s)
    kw = task.cpu_request * watts_per_cpu / _J_PER_KWH  # kWh per second per unit CI -> g
    carbons = [kw * _integral(knots, cum, trace, s, s + task.duration) for s in sorted(cands)]
    at_arrival = kw * _integral(knots, cum, trace, earliest, earliest + task.duration)
    return at_arrival, float(min(carbons))


@dataclass(frozen=True)
class OptimalityGap:
    """Dynamic-carbon comparison against the offline lower bound (gCO2e)."""

    run_at_arrival_gco2: float
    lower_bound_gco2: float
    achieved_gco2: float

    @property
    def max_possible_savings_pct(self) -> float:
        """Best-case saving vs. running every task at arrival (upper limit for any policy)."""
        if self.run_at_arrival_gco2 <= 0:
            return 0.0
        return 100.0 * (1.0 - self.lower_bound_gco2 / self.run_at_arrival_gco2)

    @property
    def achieved_savings_pct(self) -> float:
        if self.run_at_arrival_gco2 <= 0:
            return 0.0
        return 100.0 * (1.0 - self.achieved_gco2 / self.run_at_arrival_gco2)

    @property
    def fraction_of_potential_captured(self) -> float:
        """Share of the achievable saving the policy realised (1.0 = matches the bound)."""
        potential = self.run_at_arrival_gco2 - self.lower_bound_gco2
        if potential <= 1e-12:
            return 1.0
        return (self.run_at_arrival_gco2 - self.achieved_gco2) / potential


def optimality_gap(
    tasks: Sequence[Task],
    trace: CarbonTrace,
    cluster: Cluster,
    achieved_dynamic_gco2: float,
    horizon: float,
) -> OptimalityGap:
    """Compare a run's dynamic carbon with the no-shifting reference and the offline bound."""
    wpc = dynamic_watts_per_cpu(cluster)
    base = lb = 0.0
    for t in tasks:
        a, b = task_carbon_bounds(t, trace, wpc, horizon)
        base += a
        lb += b
    return OptimalityGap(base, lb, achieved_dynamic_gco2)
