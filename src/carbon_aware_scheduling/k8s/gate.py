"""Pure carbon-gate decision logic, reusing the simulator's scheduler rules.

The gate answers one question per suspended Job: release it now, or hold it. It builds a
`Task` and asks the same `ThresholdScheduler` / `ForecastMinScheduler` lookahead search the
simulator uses, so the cluster behaviour and the simulated behaviour cannot drift apart.
"""

from dataclasses import dataclass
from typing import Literal

from carbon_aware_scheduling.models import CarbonTrace, Task
from carbon_aware_scheduling.scheduler.forecast_min import ForecastMinScheduler
from carbon_aware_scheduling.scheduler.threshold import ThresholdScheduler

GateMode = Literal["threshold", "forecast_min"]


@dataclass(frozen=True)
class GateJob:
    """A gated Job in trace-relative seconds (0 = trace start)."""

    name: str
    arrival_s: float
    duration_s: float
    flex_s: float  # slack after arrival + duration; 0 means delay-intolerant


@dataclass(frozen=True)
class GateDecision:
    """Outcome for one job: release now or hold, with an auditable reason."""

    release: bool
    action: str  # RELEASE | HOLD | FORCE_RUN
    reason: str
    current_ci: float
    target_time_s: float | None = None


class CarbonGate:
    """Decide whether a suspended Job should start now, given a carbon trace."""

    def __init__(
        self,
        trace: CarbonTrace,
        *,
        mode: GateMode = "threshold",
        ci_limit: float = 200.0,
        urgency_margin_s: float = 1800.0,
    ) -> None:
        self.trace = trace
        self.mode = mode
        self.ci_limit = float(ci_limit)
        self.urgency_margin_s = float(urgency_margin_s)
        if mode == "forecast_min":
            self._sched: ThresholdScheduler = ForecastMinScheduler(
                urgency_slack_threshold_seconds=urgency_margin_s
            )
        else:
            self._sched = ThresholdScheduler(
                carbon_intensity_limit=ci_limit,
                urgency_slack_threshold_seconds=urgency_margin_s,
            )
        self._sched.carbon_trace = trace

    def decide(self, job: GateJob, now_s: float) -> GateDecision:
        """Return the release/hold decision for `job` at trace time `now_s`."""
        ci = self.trace.get_intensity(now_s)
        if job.flex_s <= 0.0:
            return GateDecision(True, "RELEASE", "delay-intolerant: no flexibility", ci)

        task = Task(
            id=job.name,
            arrival_time=job.arrival_s,
            duration=job.duration_s,
            cpu_request=1.0,
            memory_request=1.0,
            deadline=job.arrival_s + job.duration_s + job.flex_s,
            delay_tolerance=True,
        )
        slack = task.remaining_slack(now_s)
        if slack <= self.urgency_margin_s + 1e-6:
            return GateDecision(
                True, "FORCE_RUN", f"deadline protection: slack {slack:.0f}s <= margin", ci
            )
        if self.mode == "threshold" and ci <= self.ci_limit:
            return GateDecision(True, "RELEASE", f"CI {ci:.0f} <= limit {self.ci_limit:.0f}", ci)

        has_slot, target, target_ci = self._sched._find_lower_ci_slot(task, now_s, ci)
        if has_slot:
            return GateDecision(
                False,
                "HOLD",
                f"CI {ci:.0f}; better slot at t+{target - now_s:.0f}s (CI {target_ci:.0f})",
                ci,
                target,
            )
        return GateDecision(True, "RELEASE", f"CI {ci:.0f}; no better slot inside slack", ci)
