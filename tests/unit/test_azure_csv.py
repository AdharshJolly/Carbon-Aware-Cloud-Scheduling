"""Azure V2 headerless CSV reader, window filter and Unknown-category handling."""

from __future__ import annotations

import gzip
from pathlib import Path

import pandas as pd
import pytest

from carbon_aware_scheduling.data.azure_loader import (
    load_processed_tasks,
    normalize_azure_vmtable,
    read_azure_vmtable_csv,
)

ROWS = [
    # vmid, sub, dep, created, deleted, maxcpu, avgcpu, p95, category, cores, memory
    "a,s,d,0,3600,90,50,80,Delay-insensitive,8,32",
    "b,s,d,300,1200,10,5,8,Unknown,>24,>64",
    "c,s,d,86400,90000,10,5,8,Interactive,2,4",
    "d,s,d,100000,200000,10,5,8,Unknown,4,8",
]


@pytest.fixture
def csv_gz(tmp_path: Path) -> Path:
    path = tmp_path / "vmtable.csv.gz"
    with gzip.open(path, "wt") as fh:
        fh.write("\n".join(ROWS) + "\n")
    return path


def test_reads_headerless_csv_and_top_buckets(csv_gz: Path) -> None:
    df = read_azure_vmtable_csv(csv_gz)
    assert len(df) == 4
    assert df.loc[1, "vmcorecount"] == 24.0  # ">24" -> lower bound
    assert df.loc[1, "vmmemory"] == 64.0  # ">64" -> lower bound
    assert df.loc[0, "vmcategory"] == "Delay-insensitive"


def test_window_filters_by_creation_time(csv_gz: Path) -> None:
    df = read_azure_vmtable_csv(csv_gz)
    tasks = normalize_azure_vmtable(df, window_start_seconds=0.0, window_end_seconds=86400.0)
    assert len(tasks) == 2  # created at 0 and 300; 86400 is excluded (end-exclusive)
    assert min(t.arrival_time for t in tasks) == 0.0


def test_unknown_category_flag(csv_gz: Path) -> None:
    df = read_azure_vmtable_csv(csv_gz)

    def flags(unknown: bool) -> dict[str, bool]:
        tasks = normalize_azure_vmtable(
            df, unknown_delay_tolerant=unknown, min_duration_seconds=0, window_end_seconds=86400.0
        )
        # Task ids follow the row index: azure-000000 = Delay-insensitive, 000001 = Unknown
        return {t.id: t.delay_tolerance for t in tasks}

    cons, liberal = flags(False), flags(True)
    assert cons["azure-000000"] is True and liberal["azure-000000"] is True
    assert cons["azure-000001"] is False and liberal["azure-000001"] is True


def test_processed_round_trip(csv_gz: Path, tmp_path: Path) -> None:
    tasks = normalize_azure_vmtable(read_azure_vmtable_csv(csv_gz))
    rows = [
        {
            "id": t.id,
            "arrival_time": t.arrival_time,
            "duration": t.duration,
            "cpu_request": t.cpu_request,
            "memory_request": t.memory_request,
            "deadline": t.deadline,
            "delay_tolerance": t.delay_tolerance,
            "priority": t.priority,
            "region_constraints": ",".join(t.region_constraints),
        }
        for t in tasks
    ]
    out = tmp_path / "w.parquet"
    pd.DataFrame(rows).to_parquet(out, index=False)
    loaded = load_processed_tasks(out)
    assert [t.id for t in loaded] == [t.id for t in tasks]
    assert loaded[0].region_constraints == ["GB"]
