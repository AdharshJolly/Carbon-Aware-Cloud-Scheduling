"""Carbon emissions calculations, cumulative integration, and relative savings."""

from collections.abc import Sequence
from typing import Any


def calculate_interval_emissions(energy_kwh: float, carbon_intensity_gco2_kwh: float) -> float:
    """Calculate operational carbon emissions over an interval in grams CO2e (gCO2e).

    Formulation:
        Emissions (gCO2e) = energy_kwh * carbon_intensity_gco2_kwh

    Args:
        energy_kwh: Electrical energy consumed over the interval in kWh (>= 0).
        carbon_intensity_gco2_kwh: Grid carbon intensity signal in gCO2e/kWh (>= 0).

    Returns:
        Emissions in grams CO2e (float >= 0.0).

    Raises:
        ValueError: If energy_kwh or carbon_intensity_gco2_kwh is negative.
    """
    energy_kwh = float(energy_kwh)
    carbon_intensity_gco2_kwh = float(carbon_intensity_gco2_kwh)

    if energy_kwh < 0.0:
        raise ValueError(f"energy_kwh must be non-negative (>= 0), got {energy_kwh}")
    if carbon_intensity_gco2_kwh < 0.0:
        raise ValueError(
            f"carbon_intensity_gco2_kwh must be non-negative (>= 0), got {carbon_intensity_gco2_kwh}"
        )

    return float(energy_kwh * carbon_intensity_gco2_kwh)


def calculate_cumulative_emissions(
    timeseries_records: Sequence[dict[str, Any]],
) -> float:
    """Sum interval carbon emissions across a sequence of simulation telemetry records.

    Inspects each record for pre-computed emissions keys:
    - "interval_carbon_gco2"
    - "carbon_emissions_gco2"
    - "interval_emissions"
    Alternatively, computes emissions on the fly if "interval_energy_kwh" and
    "carbon_intensity_gco2_kwh" are both present.

    Args:
        timeseries_records: Sequence of periodic monitor telemetry dictionaries.

    Returns:
        Total cumulative carbon emissions in grams CO2e (float >= 0.0).

    Raises:
        KeyError: If a telemetry record does not contain recognizable emission keys.
        ValueError: If any computed or recorded emission value is negative.
    """
    if len(timeseries_records) == 0:
        return 0.0

    total_emissions = 0.0
    for idx, record in enumerate(timeseries_records):
        val: float | None = None
        for key in ("interval_carbon_gco2", "carbon_emissions_gco2", "interval_emissions"):
            if key in record:
                val = float(record[key])
                break

        if val is None:
            if "interval_energy_kwh" in record and "carbon_intensity_gco2_kwh" in record:
                val = calculate_interval_emissions(
                    float(record["interval_energy_kwh"]),
                    float(record["carbon_intensity_gco2_kwh"]),
                )
            else:
                raise KeyError(
                    f"Record at index {idx} does not contain emission fields: {list(record.keys())}"
                )

        if val < 0.0:
            raise ValueError(f"Record at index {idx} has negative emissions: {val} gCO2e")

        total_emissions += val

    return float(total_emissions)


def calculate_carbon_savings(baseline_emissions: float, policy_emissions: float) -> float:
    """Calculate relative carbon emission reduction percentage achieved by a scheduling policy.

    Formulation:
        Savings (%) = ((baseline_emissions - policy_emissions) / baseline_emissions) * 100.0

    Handles edge cases:
    - If baseline_emissions == 0.0: returns 0.0% (avoids ZeroDivisionError; zero baseline provides no savings basis).
    - If policy_emissions == 0.0 and baseline_emissions > 0.0: returns 100.0% (complete carbon elimination).
    - If policy_emissions == baseline_emissions: returns 0.0%.
    - If policy_emissions > baseline_emissions: returns negative percentage (policy increased emissions).

    Args:
        baseline_emissions: Total emissions of the baseline policy (e.g. FCFS) in gCO2e (>= 0).
        policy_emissions: Total emissions of the evaluated policy (e.g. Threshold) in gCO2e (>= 0).

    Returns:
        Carbon reduction percentage (float).

    Raises:
        ValueError: If baseline_emissions or policy_emissions is negative.
    """
    baseline_emissions = float(baseline_emissions)
    policy_emissions = float(policy_emissions)

    if baseline_emissions < 0.0:
        raise ValueError(
            f"baseline_emissions must be non-negative (>= 0), got {baseline_emissions}"
        )
    if policy_emissions < 0.0:
        raise ValueError(f"policy_emissions must be non-negative (>= 0), got {policy_emissions}")

    if baseline_emissions == 0.0:
        return 0.0

    return float(((baseline_emissions - policy_emissions) / baseline_emissions) * 100.0)
