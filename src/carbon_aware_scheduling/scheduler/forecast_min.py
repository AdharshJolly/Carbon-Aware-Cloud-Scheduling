"""Forecast-minimum scheduler: start each delay-tolerant task in its cheapest feasible window.

Unlike ThresholdScheduler there is no fixed CI limit. For every delay-tolerant task the
scheduler scores each candidate start (now, and every forecast step boundary up to the
slack limit) by the mean forecast CI over [start, start + duration], and defers to the
best one if it beats starting now by `min_improvement`. Capacity is handled by the
inherited queue logic (FORCE_RUN override, WAIT_CAPACITY).
"""

from typing import TYPE_CHECKING

from carbon_aware_scheduling.scheduler.threshold import ThresholdScheduler

if TYPE_CHECKING:
    from carbon_aware_scheduling.models.task import Task


def _window_mean(points: list[tuple[float, float]], start: float, end: float) -> float:
    """Mean of a zero-order-hold step series over [start, end]."""
    total = 0.0
    for i, (t, ci) in enumerate(points):
        seg_start = max(start, t)
        seg_end = min(end, points[i + 1][0] if i + 1 < len(points) else end)
        if seg_end > seg_start:
            total += ci * (seg_end - seg_start)
    return total / (end - start) if end > start else points[0][1]


class ForecastMinScheduler(ThresholdScheduler):
    """Defer delay-tolerant tasks to the lowest-mean-forecast-CI window inside their slack."""

    def __init__(
        self,
        urgency_slack_threshold_seconds: float = 1800.0,
        max_deferral_seconds: float | None = None,
        min_improvement: float = 0.02,
        *,
        name: str = "forecast_min",
        wake_aware: bool = False,
    ) -> None:
        # A negative limit routes every delay-tolerant task through the forecast search.
        super().__init__(
            carbon_intensity_limit=-1.0,
            urgency_slack_threshold_seconds=urgency_slack_threshold_seconds,
            max_deferral_seconds=max_deferral_seconds,
            name=name,
            wake_aware=wake_aware,
        )
        self.min_improvement = float(min_improvement)

    def _find_lower_ci_slot(
        self, task: "Task", current_time: float, current_ci: float
    ) -> tuple[bool, float, float]:
        if self.carbon_trace is None:
            return False, current_time, current_ci
        horizon = task.remaining_slack(current_time) - self.urgency_margin_seconds
        if self.max_deferral_seconds is not None:
            horizon = min(horizon, self.max_deferral_seconds)
        if horizon <= 1e-6:
            return False, current_time, current_ci

        points = self.carbon_trace.get_forecast(current_time, horizon + task.duration)
        if not points:
            return False, current_time, current_ci

        dur = task.duration
        now_cost = _window_mean(points, current_time, current_time + dur)
        best_t, best_cost = current_time, now_cost
        for t, _ in points:
            if current_time + 1e-6 < t <= current_time + horizon + 1e-6:
                cost = _window_mean(points, t, t + dur)
                if cost < best_cost - 1e-9:
                    best_t, best_cost = t, cost
        if best_t > current_time + 1e-6 and best_cost < now_cost * (1.0 - self.min_improvement):
            return True, best_t, best_cost
        return False, current_time, current_ci
