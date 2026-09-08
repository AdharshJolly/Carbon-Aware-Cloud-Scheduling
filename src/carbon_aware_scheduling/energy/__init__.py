"""Energy consumption and carbon emission models."""

from carbon_aware_scheduling.energy.carbon_calc import (
    calculate_carbon_savings,
    calculate_cumulative_emissions,
    calculate_interval_emissions,
)
from carbon_aware_scheduling.energy.power_model import (
    JOULES_PER_KWH,
    SECONDS_PER_HOUR,
    calculate_cluster_power,
    calculate_interval_energy,
    calculate_interval_energy_joules,
    calculate_node_power,
    calculate_task_power,
    joules_to_kwh,
    kwh_to_joules,
)

__all__ = [
    "JOULES_PER_KWH",
    "SECONDS_PER_HOUR",
    "calculate_carbon_savings",
    "calculate_cluster_power",
    "calculate_cumulative_emissions",
    "calculate_interval_emissions",
    "calculate_interval_energy",
    "calculate_interval_energy_joules",
    "calculate_node_power",
    "calculate_task_power",
    "joules_to_kwh",
    "kwh_to_joules",
]
