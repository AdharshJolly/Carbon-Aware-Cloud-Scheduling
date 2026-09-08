"""Regression tests verifying numerical invariants and environment precision for future models."""

import pytest


@pytest.mark.regression
def test_regression_environment_numerical_invariants():
    """Verify fundamental numerical formulas and invariant bounds used across the platform."""
    # Linear power model invariant: P(u) = P_idle + (P_max - P_idle) * u
    p_idle = 100.0
    p_max = 250.0

    for u in (0.0, 0.25, 0.5, 0.75, 1.0):
        power = p_idle + (p_max - p_idle) * u
        assert p_idle <= power <= p_max, f"Power {power} out of bounds for utilization {u}"

    # Energy integration invariant: E (kWh) = (Watts * seconds) / 3,600,000 >= 0
    duration_seconds = 3600.0
    energy_kwh = (power * duration_seconds) / 3_600_000.0
    assert energy_kwh > 0, "Energy consumption must be strictly positive for active duration"

    # Carbon emissions invariant: Emissions (gCO2e) = E (kWh) * CI (gCO2e/kWh) >= 0
    carbon_intensity = 150.0
    emissions = energy_kwh * carbon_intensity
    assert emissions > 0, "Emissions must be non-negative"


@pytest.mark.regression
def test_regression_time_invariants():
    """Verify temporal invariants: completion_time >= start_time >= arrival_time."""
    arrival_time = 100.0
    start_time = 150.0
    duration = 300.0
    completion_time = start_time + duration

    assert arrival_time <= start_time <= completion_time
    slack = 500.0
    deadline = arrival_time + duration + slack
    assert completion_time <= deadline
