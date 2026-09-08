"""Data ingestion, synthetic generation, and real-data pipeline utilities."""

from carbon_aware_scheduling.data.synthetic import (
    generate_synthetic_carbon_trace,
    generate_synthetic_workload,
)

__all__ = [
    "generate_synthetic_workload",
    "generate_synthetic_carbon_trace",
]
