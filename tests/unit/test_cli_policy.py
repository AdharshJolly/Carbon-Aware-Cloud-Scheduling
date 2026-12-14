"""scheduler.policy selects the carbon-aware scheduler built by the CLI."""

import pytest

from carbon_aware_scheduling.cli import build_schedulers, resolve_policy
from carbon_aware_scheduling.scheduler.forecast_min import ForecastMinScheduler
from carbon_aware_scheduling.scheduler.threshold import ThresholdScheduler


def _cfg(policy: str | None) -> dict:
    sched: dict = {
        "threshold": {
            "carbon_intensity_limit": 200.0,
            "max_deferral_hours": 6.0,
            "urgency_slack_threshold_seconds": 900.0,
        }
    }
    if policy is not None:
        sched["policy"] = policy
    return {"scheduler": sched}


def test_forecast_min_policy_builds_forecast_min_with_shared_settings() -> None:
    _, sched = build_schedulers(_cfg("forecast_min"))
    assert isinstance(sched, ForecastMinScheduler)
    assert sched.name == "forecast_min"
    assert sched.max_deferral_seconds == 6.0 * 3600.0
    assert sched.urgency_slack_threshold_seconds == 900.0


@pytest.mark.parametrize("policy", ["threshold", "fcfs", None, "THRESHOLD"])
def test_default_and_legacy_values_build_threshold(policy: str | None) -> None:
    _, sched = build_schedulers(_cfg(policy))
    assert type(sched) is ThresholdScheduler
    assert sched.carbon_intensity_limit == 200.0


def test_unknown_policy_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unknown scheduler.policy"):
        resolve_policy(_cfg("greedy"))
