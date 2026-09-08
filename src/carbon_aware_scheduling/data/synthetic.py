"""Deterministic synthetic workload and carbon intensity trace generators.

ALL generated data is explicitly synthetic/demo data.
Synthetic deadlines are NOT observed SLA data - they are generated from
a configurable distribution and must be treated as such.
"""

from __future__ import annotations

import math
import random

import numpy as np

from carbon_aware_scheduling.models.carbon_trace import CarbonTrace
from carbon_aware_scheduling.models.task import Task


def generate_synthetic_workload(
    num_tasks: int = 30,
    sim_duration_seconds: float = 86400.0,
    seed: int = 42,
    arrival_rate_lambda: float = 1.5,
    delay_tolerant_fraction: float = 0.6,
    cpu_min: float = 1.0,
    cpu_max: float = 8.0,
    mem_min_gb: float = 2.0,
    mem_max_gb: float = 32.0,
    duration_min_seconds: float = 300.0,
    duration_max_seconds: float = 7200.0,
    deadline_slack_min_seconds: float = 1800.0,
    deadline_slack_max_seconds: float = 21600.0,
    region: str = "GB",
) -> list[Task]:
    """Generate a deterministic synthetic workload of cloud batch tasks.

    Note: All deadlines are SYNTHETIC - generated from the slack distribution.
    They do NOT represent observed SLA deadlines from any real dataset.

    Args:
        num_tasks: Number of tasks to generate.
        sim_duration_seconds: Total simulation duration (tasks arrive before 80% of this).
        seed: Random seed for full reproducibility.
        arrival_rate_lambda: Poisson process rate for inter-arrival gaps (tasks/hour).
        delay_tolerant_fraction: Fraction of tasks that are batch/deferrable.
        cpu_min/cpu_max: vCPU request range.
        mem_min_gb/mem_max_gb: Memory request range in GB.
        duration_min/max_seconds: Task execution duration range.
        deadline_slack_min/max_seconds: Additional time beyond (arrival+duration) for deadline.
        region: Region constraint for all tasks.

    Returns:
        List of Task objects sorted by arrival_time.
    """
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    # Generate inter-arrival times via exponential distribution (Poisson process)
    # arrival_rate_lambda is tasks per hour -> convert to per-second
    rate_per_second = arrival_rate_lambda / 3600.0
    inter_arrivals = np_rng.exponential(1.0 / rate_per_second, size=num_tasks)
    arrival_times = np.cumsum(inter_arrivals)

    # Clamp arrivals to 80% of sim duration so tasks have time to run
    max_arrival = 0.8 * sim_duration_seconds
    arrival_times = arrival_times * (max_arrival / max(arrival_times[-1], 1.0))

    tasks: list[Task] = []
    for i in range(num_tasks):
        arrival = float(arrival_times[i])
        duration = float(rng.uniform(duration_min_seconds, duration_max_seconds))
        cpu = float(rng.choice([1.0, 2.0, 4.0, 8.0]))
        cpu = max(cpu_min, min(cpu_max, cpu))
        mem = float(rng.uniform(mem_min_gb, mem_max_gb))
        mem = max(mem_min_gb, min(mem_max_gb, mem))

        # SYNTHETIC deadline: arrival + duration + slack
        # Explicitly labelled as synthetic - not from any real SLA measurement
        slack = float(rng.uniform(deadline_slack_min_seconds, deadline_slack_max_seconds))
        deadline = arrival + duration + slack

        is_delay_tolerant = rng.random() < delay_tolerant_fraction
        priority = rng.randint(0, 5)

        task = Task(
            id=f"task-{i:04d}",
            arrival_time=arrival,
            duration=duration,
            cpu_request=cpu,
            memory_request=mem,
            deadline=deadline,
            delay_tolerance=is_delay_tolerant,
            priority=priority,
            region_constraints=[region],
        )
        tasks.append(task)

    tasks.sort(key=lambda t: t.arrival_time)
    return tasks


def generate_synthetic_carbon_trace(
    sim_duration_seconds: float = 86400.0,
    interval_seconds: float = 1800.0,
    seed: int = 42,
    base_ci: float = 200.0,
    diurnal_amplitude: float = 80.0,
    noise_fraction: float = 0.05,
    min_ci: float = 50.0,
    max_ci: float = 500.0,
) -> CarbonTrace:
    """Generate a deterministic synthetic carbon intensity timeseries.

    Uses a sinusoidal diurnal pattern with configurable noise to simulate
    real-world grid carbon intensity variation over a day.

    Note: This is SYNTHETIC data, not real NESO grid measurements.

    Args:
        sim_duration_seconds: Total simulation duration in seconds.
        interval_seconds: Resolution of the carbon trace (half-hourly = 1800s).
        seed: Random seed for reproducibility.
        base_ci: Mean carbon intensity in gCO2e/kWh.
        diurnal_amplitude: Peak-to-trough swing amplitude in gCO2e/kWh.
        noise_fraction: Gaussian noise as fraction of base_ci.
        min_ci/max_ci: Hard clamp bounds for carbon intensity.

    Returns:
        CarbonTrace object covering [0, sim_duration_seconds].
    """
    np_rng = np.random.default_rng(seed)
    n_intervals = math.ceil(sim_duration_seconds / interval_seconds) + 1
    timestamps = np.arange(n_intervals) * interval_seconds

    # Diurnal sinusoidal pattern: low CI at night (~2-6 AM), high midday
    t_hours = timestamps / 3600.0
    diurnal = diurnal_amplitude * np.sin(2 * np.pi * (t_hours - 6.0) / 24.0)
    noise = np_rng.normal(0.0, noise_fraction * base_ci, size=n_intervals)
    intensities = base_ci + diurnal + noise
    intensities = np.clip(intensities, min_ci, max_ci)

    return CarbonTrace(timestamps=timestamps, intensities=intensities)
