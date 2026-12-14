"""Advisor mode: usage CSV -> tasks -> replay, pinned to hand-computed values."""

from pathlib import Path

import numpy as np
import pytest

from carbon_aware_scheduling.advisor import load_usage_csv, run_advisor, vcpu_watts
from carbon_aware_scheduling.models import CarbonTrace

CSV = (
    "job_id,start_utc,duration_hours,vcpus,flex_hours\n"
    "a,2026-11-01T00:00:00Z,1,4,3\n"
    "b,2026-11-01T00:30:00Z,2,2,0\n"
)


def _write(tmp_path: Path, text: str = CSV) -> Path:
    path = tmp_path / "usage.csv"
    path.write_text(text)
    return path


def test_loader_builds_tasks(tmp_path: Path) -> None:
    w = load_usage_csv(_write(tmp_path), "GB")
    a, b = w.tasks
    assert (a.arrival_time, a.duration, a.deadline) == (0.0, 3600.0, 3600.0 + 3 * 3600.0)
    assert b.arrival_time == 1800.0
    assert b.deadline == b.arrival_time + b.duration  # no flexibility
    assert a.region_constraints == ["GB"]
    assert w.peak_vcpus == 6.0  # 4 + 2 overlap at 00:30-01:00


def test_loader_end_utc_and_validation(tmp_path: Path) -> None:
    ok = "job_id,start_utc,end_utc,vcpus\nx,2026-11-01T00:00:00Z,2026-11-01T02:00:00Z,2\n"
    assert load_usage_csv(_write(tmp_path, ok), "GB").tasks[0].duration == 7200.0
    with pytest.raises(ValueError, match="needs job_id"):
        load_usage_csv(_write(tmp_path, "job_id,vcpus\nx,1\n"), "GB")
    bad = "job_id,start_utc,duration_hours,vcpus\nx,2026-11-01T00:00:00Z,0,2\n"
    with pytest.raises(ValueError, match="non-positive"):
        load_usage_csv(_write(tmp_path, bad), "GB")


def test_vcpu_watts_unknown_provider() -> None:
    assert vcpu_watts("AWS") == (0.74, 3.5)
    with pytest.raises(ValueError):
        vcpu_watts("oracle")


def test_replay_savings_match_hand_calculation(tmp_path: Path) -> None:
    """Job: 4 vCPU x 1 h, flex 3 h. Dynamic power 4 x (3.5-0.74) = 11.04 W = 0.01104 kWh.
    CI 400 in hour 0, 100 afterwards: as-run 4.416 g; shifted to hour 1: 1.104 g (-75%)."""
    csv = "job_id,start_utc,duration_hours,vcpus,flex_hours\na,2026-11-01T00:00:00Z,1,4,3\n"
    w = load_usage_csv(_write(tmp_path, csv), "GB")
    times = np.arange(0.0, w.horizon_seconds + 3600.0, 3600.0)
    ci = np.where(times < 3600.0, 400.0, 100.0)
    rep = run_advisor(w, CarbonTrace(times, ci), provider="aws")
    by_name = {o.name: o for o in rep.outcomes}
    assert by_name["As-run (FCFS, no shifting)"].dynamic_gco2 == pytest.approx(4.416)
    assert by_name["Forecast-min, oracle"].dynamic_gco2 == pytest.approx(1.104)
    assert by_name["Forecast-min, oracle"].savings_pct == pytest.approx(75.0)
    assert rep.bound_savings_pct == pytest.approx(75.0)
    assert all(o.sla_violation_rate == 0.0 for o in rep.outcomes)
    assert "Savings vs as-run" in rep.to_markdown()
