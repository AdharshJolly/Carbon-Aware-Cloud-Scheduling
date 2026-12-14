"""Replay a usage window under several policies and report carbon savings."""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass

import numpy as np

from carbon_aware_scheduling.advisor.coefficients import vcpu_watts
from carbon_aware_scheduling.advisor.usage import UsageWindow
from carbon_aware_scheduling.evaluation.optimal import optimality_gap
from carbon_aware_scheduling.models import CarbonTrace, Cluster, Node
from carbon_aware_scheduling.models.forecast import make_forecaster
from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler
from carbon_aware_scheduling.scheduler.forecast_min import ForecastMinScheduler
from carbon_aware_scheduling.scheduler.threshold import ThresholdScheduler
from carbon_aware_scheduling.simulation.engine import SimulationEngine


@dataclass(frozen=True)
class PolicyOutcome:
    name: str
    dynamic_gco2: float
    idle_gco2: float
    savings_pct: float  # dynamic-carbon saving vs the as-run baseline
    sla_violation_rate: float
    mean_delay_hours: float


@dataclass(frozen=True)
class AdvisorReport:
    provider: str
    zone: str
    n_jobs: int
    n_nodes: int
    outcomes: list[PolicyOutcome]
    bound_savings_pct: float  # offline upper limit on dynamic savings (capacity ignored)
    mean_ci: float

    def to_markdown(self) -> str:
        lines = [
            f"# Carbon advisor report ({self.provider.upper()}, grid {self.zone})",
            "",
            f"{self.n_jobs} jobs replayed on {self.n_nodes} nodes; mean grid intensity "
            f"{self.mean_ci:.0f} gCO2e/kWh.",
            "",
            "| Policy | Dynamic gCO2e | Savings vs as-run | SLA violations | Mean delay (h) |",
            "|---|---|---|---|---|",
        ]
        for o in self.outcomes:
            lines.append(
                f"| {o.name} | {o.dynamic_gco2:,.0f} | {o.savings_pct:.1f}% | "
                f"{o.sla_violation_rate:.1%} | {o.mean_delay_hours:.2f} |"
            )
        lines += [
            "",
            f"Theoretical ceiling for time-shifting with your stated flexibility: "
            f"{self.bound_savings_pct:.1f}% of dynamic carbon.",
            "",
            "Notes: power is estimated from Cloud Carbon Footprint per-vCPU coefficients, not "
            "metered. Savings cover dynamic (workload) energy only; idle energy "
            f"({self.outcomes[0].idle_gco2:,.0f} g, identical for every policy) is unchanged "
            "unless unused capacity is switched off. Flexibility (`flex_hours`) is "
            "user-supplied. 'Oracle' rows use hindsight carbon data and are an upper "
            "estimate; 'diurnal' rows use yesterday's pattern as the forecast.",
        ]
        return "\n".join(lines)


def _build_cluster(
    window: UsageWindow, zone: str, provider: str, node_vcpus: int, headroom: float, pue: float
) -> Cluster:
    lo, hi = vcpu_watts(provider)
    n = max(1, math.ceil(window.peak_vcpus * headroom / node_vcpus))
    mem_per_vcpu = max(4.0, max(t.memory_request / t.cpu_request for t in window.tasks))
    return Cluster(
        [
            Node(
                id=f"n{i:03d}",
                cpu_capacity=float(node_vcpus),
                memory_capacity=node_vcpus * mem_per_vcpu,
                p_idle=node_vcpus * lo * pue,
                p_max=node_vcpus * hi * pue,
                region=zone,
            )
            for i in range(n)
        ]
    )


def run_advisor(
    window: UsageWindow,
    trace: CarbonTrace,
    *,
    provider: str = "aws",
    zone: str = "GB",
    node_vcpus: int = 32,
    headroom: float = 1.25,
    pue: float = 1.0,
) -> AdvisorReport:
    """Replay ``window`` as-run (FCFS) and under Threshold/ForecastMin, with the bound."""
    max_flex = max(t.deadline - t.arrival_time - t.duration for t in window.tasks)
    median_ci = float(np.median(trace.intensities))
    horizon = window.horizon_seconds

    def threshold() -> ThresholdScheduler:
        return ThresholdScheduler(
            carbon_threshold=median_ci,
            max_deferral_seconds=max_flex,
            urgency_slack_threshold_seconds=1800.0,
        )

    def fmin() -> ForecastMinScheduler:
        return ForecastMinScheduler(
            urgency_slack_threshold_seconds=1800.0, max_deferral_seconds=max_flex
        )

    plans = [
        ("As-run (FCFS, no shifting)", FCFSScheduler, None),
        ("Threshold (median CI), oracle", threshold, "perfect"),
        ("Forecast-min, oracle", fmin, "perfect"),
        ("Forecast-min, diurnal forecast", fmin, "diurnal"),
    ]
    outcomes: list[PolicyOutcome] = []
    base_dyn = 0.0
    bound = 0.0
    for name, make, fc in plans:
        cluster = _build_cluster(window, zone, provider, node_vcpus, headroom, pue)
        forecaster = make_forecaster(fc, seed=42) if fc else None
        res = SimulationEngine(
            cluster, trace, make(), copy.deepcopy(window.tasks), horizon,
            forecaster=forecaster,
        ).run()  # fmt: skip
        if not outcomes:
            base_dyn = res.dynamic_carbon_gco2
            gap = optimality_gap(window.tasks, trace, cluster, res.dynamic_carbon_gco2, horizon)
            bound = gap.max_possible_savings_pct
        started = [t for t in res.tasks if t.start_time is not None]
        delay = sum(t.start_time - t.arrival_time for t in started) / max(1, len(started))
        outcomes.append(
            PolicyOutcome(
                name=name,
                dynamic_gco2=res.dynamic_carbon_gco2,
                idle_gco2=res.idle_carbon_gco2,
                savings_pct=100.0 * (1.0 - res.dynamic_carbon_gco2 / base_dyn) if base_dyn else 0.0,
                sla_violation_rate=res.sla_violation_rate,
                mean_delay_hours=delay / 3600.0,
            )
        )
    return AdvisorReport(
        provider=provider,
        zone=zone,
        n_jobs=len(window.tasks),
        n_nodes=len(cluster.nodes),
        outcomes=outcomes,
        bound_savings_pct=bound,
        mean_ci=float(np.mean(trace.intensities)),
    )
