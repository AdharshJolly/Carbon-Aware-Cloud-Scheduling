"""Load a cloud usage export (CSV) into simulator ``Task`` objects.

Required columns: ``job_id``, ``start_utc`` (ISO-8601), and one of ``duration_hours`` or
``end_utc``; ``vcpus``. Optional: ``memory_gb`` (default 4 per vCPU), ``flex_hours`` (how long
the job could have been delayed; default ``default_flex_hours``). ``flex_hours`` is the USER's
statement of flexibility - exports do not contain it, so it must be supplied or assumed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from carbon_aware_scheduling.models import Task

_MEM_GB_PER_VCPU = 4.0


@dataclass(frozen=True)
class UsageWindow:
    """Tasks plus the UTC time that corresponds to simulation t=0."""

    tasks: list[Task]
    start_utc: datetime
    horizon_seconds: float
    peak_vcpus: float


def _peak_concurrent_vcpus(tasks: list[Task]) -> float:
    events = [(t.arrival_time, t.cpu_request) for t in tasks]
    events += [(t.arrival_time + t.duration, -t.cpu_request) for t in tasks]
    peak = cur = 0.0
    for _, d in sorted(events, key=lambda e: (e[0], e[1])):  # releases before starts at ties
        cur += d
        peak = max(peak, cur)
    return peak


def load_usage_csv(
    path: Path, zone: str, default_flex_hours: float = 0.0, *, strict: bool = True
) -> UsageWindow:
    """Parse ``path`` into a ``UsageWindow``. Bad rows raise ``ValueError`` when ``strict``."""
    df = pd.read_csv(path)
    missing = {"job_id", "start_utc", "vcpus"} - set(df.columns)
    if missing or not ({"duration_hours", "end_utc"} & set(df.columns)):
        raise ValueError(
            f"Usage CSV needs job_id, start_utc, vcpus and duration_hours|end_utc "
            f"(missing: {sorted(missing) or 'duration_hours|end_utc'})"
        )
    df["start"] = pd.to_datetime(df["start_utc"], utc=True)
    if "duration_hours" in df.columns:
        df["dur_s"] = df["duration_hours"].astype(float) * 3600.0
    else:
        df["dur_s"] = (pd.to_datetime(df["end_utc"], utc=True) - df["start"]).dt.total_seconds()
    bad = df[(df["dur_s"] <= 0) | (df["vcpus"].astype(float) <= 0)]
    if len(bad) and strict:
        raise ValueError(
            f"{len(bad)} rows with non-positive duration or vcpus, e.g. {bad.iloc[0].job_id}"
        )
    df = df.drop(bad.index)
    if df.empty:
        raise ValueError("Usage CSV has no usable rows")

    t0 = df["start"].min().floor("h").to_pydatetime()
    tasks: list[Task] = []
    for row in df.itertuples():
        arrival = (row.start.to_pydatetime() - t0).total_seconds()
        flex_h = (
            float(row.flex_hours)
            if hasattr(row, "flex_hours") and pd.notna(row.flex_hours)
            else default_flex_hours
        )
        vcpus = float(row.vcpus)
        mem = (
            float(row.memory_gb)
            if hasattr(row, "memory_gb") and pd.notna(row.memory_gb)
            else vcpus * _MEM_GB_PER_VCPU
        )
        tasks.append(
            Task(
                id=str(row.job_id),
                arrival_time=arrival,
                duration=float(row.dur_s),
                cpu_request=vcpus,
                memory_request=mem,
                deadline=arrival + float(row.dur_s) + flex_h * 3600.0,
                delay_tolerance=flex_h > 0,
                region_constraints=[zone],
            )
        )
    end = max(t.deadline for t in tasks)
    horizon = (timedelta(seconds=end) + timedelta(hours=1)).total_seconds()
    return UsageWindow(tasks, t0, horizon, _peak_concurrent_vcpus(tasks))
