"""Tests for M2: Data Pipeline (Azure VM Traces and NESO Carbon Intensity)."""

from datetime import UTC, datetime

import numpy as np
import pandas as pd
import pytest

from carbon_aware_scheduling.data.azure_loader import normalize_azure_vmtable
from carbon_aware_scheduling.data.neso_loader import neso_df_to_carbon_trace


def test_neso_df_to_carbon_trace():
    """Verify NESO DataFrame conversion to simulation-aligned CarbonTrace."""
    # Create mock NESO DataFrame
    start = pd.Timestamp("2026-01-01T00:00:00Z", tz="UTC")
    rows = []
    for i in range(4):
        rows.append(
            {
                "timestamp_utc": start + pd.Timedelta(minutes=30 * i),
                "carbon_intensity_gco2_kwh": 100.0 + i * 10,
                "source": "actual",
                "index": "low",
            }
        )
    df = pd.DataFrame(rows)

    # 1 hour simulation starting exactly at data start
    sim_start_utc = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)
    trace = neso_df_to_carbon_trace(df, sim_start_utc, 3600.0)

    assert len(trace.timestamps) == 4
    assert np.allclose(trace.timestamps, [0.0, 1800.0, 3600.0, 5400.0])
    assert np.allclose(trace.intensities, [100.0, 110.0, 120.0, 130.0])

    # Test boundary limits
    assert trace.get_intensity(500.0) == 100.0
    assert trace.get_intensity(1900.0) == 110.0


def test_normalize_azure_vmtable_filtering():
    """Verify Azure vmtable normalization drops invalid VMs and respects clamps."""
    df = pd.DataFrame(
        {
            "vmcreated": [100, 200, 300, 400],
            "vmdeleted": [150, 100, np.nan, 300000],  # Valid, negative, missing, too long
            "vmcorecount": [4, 2, 8, 16],
            "vmmemory": [16, 8, 32, 64],
            "vmcategory": ["Interactive", "Batch", "Unknown", "Delay-insensitive"],
        }
    )

    # max_duration = 1000s, min_duration = 10s
    tasks = normalize_azure_vmtable(
        df, min_duration_seconds=10.0, max_duration_seconds=1000.0, region="GB"
    )

    # Only row 0 (duration 50) and row 3 (duration clamped) should survive
    assert len(tasks) == 2

    t0 = tasks[0]
    assert t0.arrival_time == 0.0  # trace_start_offset shifted to 0
    assert t0.duration == 50.0
    assert t0.cpu_request == 4.0
    assert not t0.delay_tolerance  # Interactive

    t1 = tasks[1]
    assert t1.duration == 1000.0  # Clamped
    assert t1.delay_tolerance  # Delay-insensitive
    assert t1.region_constraints == ["GB"]


def test_normalize_azure_missing_cols():
    df = pd.DataFrame({"vmcreated": [100]})
    with pytest.raises(ValueError, match="missing expected columns"):
        normalize_azure_vmtable(df)
