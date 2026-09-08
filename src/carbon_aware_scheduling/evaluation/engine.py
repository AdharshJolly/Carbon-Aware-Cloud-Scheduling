"""Common policy-independent evaluation engine.

All scheduling policies MUST be evaluated through this engine.
Metrics must not be calculated differently per-policy.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from carbon_aware_scheduling.energy.carbon_calc import calculate_carbon_savings
from carbon_aware_scheduling.models.task import TaskStatus

if TYPE_CHECKING:
    from carbon_aware_scheduling.simulation.engine import SimulationResult


@dataclass
class PolicyMetrics:
    """Aggregated evaluation metrics for a single scheduling policy run."""

    policy_name: str

    # Carbon metrics
    total_carbon_gco2: float = 0.0
    total_energy_kwh: float = 0.0
    carbon_savings_pct: float = 0.0  # vs baseline; 0.0 if this IS the baseline
    carbon_savings_gco2: float = 0.0

    # Performance metrics
    num_tasks: int = 0
    completed_tasks: int = 0
    sla_violated_tasks: int = 0
    sla_violation_rate_pct: float = 0.0
    avg_wait_time_seconds: float = 0.0
    avg_deferral_count: float = 0.0
    makespan_seconds: float = 0.0

    # Cost proxy (energy * cost_per_kwh)
    compute_cost_usd: float = 0.0
    cost_per_kwh_usd: float = 0.15

    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "policy_name": self.policy_name,
            "total_carbon_gco2": round(self.total_carbon_gco2, 4),
            "total_energy_kwh": round(self.total_energy_kwh, 6),
            "carbon_savings_pct": round(self.carbon_savings_pct, 2),
            "carbon_savings_gco2": round(self.carbon_savings_gco2, 4),
            "num_tasks": self.num_tasks,
            "completed_tasks": self.completed_tasks,
            "sla_violated_tasks": self.sla_violated_tasks,
            "sla_violation_rate_pct": round(self.sla_violation_rate_pct, 2),
            "avg_wait_time_seconds": round(self.avg_wait_time_seconds, 2),
            "avg_deferral_count": round(self.avg_deferral_count, 3),
            "makespan_seconds": round(self.makespan_seconds, 1),
            "compute_cost_usd": round(self.compute_cost_usd, 4),
        }


class EvaluationEngine:
    """Common evaluation engine for comparing scheduling policies.

    Evaluates ALL policies using identical metric formulas.
    Never computes metrics differently per-policy.
    """

    def __init__(self, cost_per_kwh_usd: float = 0.15) -> None:
        self.cost_per_kwh_usd = float(cost_per_kwh_usd)

    def evaluate(
        self, result: SimulationResult, baseline_carbon_gco2: float | None = None
    ) -> PolicyMetrics:
        """Evaluate a single simulation result and return PolicyMetrics.

        Args:
            result: SimulationResult from SimulationEngine.run().
            baseline_carbon_gco2: Total carbon of the baseline policy for savings calculation.
                                   Pass None or the policy''s own carbon for the baseline itself.

        Returns:
            PolicyMetrics with all computed metrics.
        """
        tasks = result.tasks
        num_tasks = len(tasks)

        # Carbon & energy
        total_carbon = result.total_carbon_gco2
        total_energy = result.total_energy_kwh

        # Carbon savings vs baseline
        if baseline_carbon_gco2 is not None and baseline_carbon_gco2 > 0.0:
            savings_pct = calculate_carbon_savings(baseline_carbon_gco2, total_carbon)
            savings_gco2 = max(0.0, baseline_carbon_gco2 - total_carbon)
        else:
            savings_pct = 0.0
            savings_gco2 = 0.0

        # Performance: SLA violations
        completed = sum(1 for t in tasks if t.status == TaskStatus.COMPLETED)
        violated = sum(1 for t in tasks if t.status == TaskStatus.SLA_VIOLATED)
        violation_rate_pct = (violated / num_tasks * 100.0) if num_tasks > 0 else 0.0

        # Wait time (time from arrival to start)
        started = [t for t in tasks if t.start_time is not None]
        avg_wait = (
            sum(max(0.0, t.start_time - t.arrival_time) for t in started) / len(started)
            if started
            else 0.0
        )

        # Deferral count
        avg_deferral = sum(t.deferral_count for t in tasks) / num_tasks if num_tasks > 0 else 0.0

        # Makespan
        completion_times = [t.completion_time for t in tasks if t.completion_time is not None]
        makespan = max(completion_times) if completion_times else 0.0

        # Cost proxy
        compute_cost = total_energy * self.cost_per_kwh_usd

        return PolicyMetrics(
            policy_name=result.policy_name,
            total_carbon_gco2=total_carbon,
            total_energy_kwh=total_energy,
            carbon_savings_pct=savings_pct,
            carbon_savings_gco2=savings_gco2,
            num_tasks=num_tasks,
            completed_tasks=completed,
            sla_violated_tasks=violated,
            sla_violation_rate_pct=violation_rate_pct,
            avg_wait_time_seconds=avg_wait,
            avg_deferral_count=avg_deferral,
            makespan_seconds=makespan,
            compute_cost_usd=compute_cost,
            cost_per_kwh_usd=self.cost_per_kwh_usd,
            metadata=result.metadata,
        )

    def compare(
        self, baseline_result: SimulationResult, policy_result: SimulationResult
    ) -> tuple[PolicyMetrics, PolicyMetrics]:
        """Evaluate both baseline and policy, computing savings relative to baseline.

        Returns:
            Tuple of (baseline_metrics, policy_metrics).
        """
        baseline_metrics = self.evaluate(baseline_result, baseline_carbon_gco2=None)
        policy_metrics = self.evaluate(
            policy_result, baseline_carbon_gco2=baseline_result.total_carbon_gco2
        )
        return baseline_metrics, policy_metrics
