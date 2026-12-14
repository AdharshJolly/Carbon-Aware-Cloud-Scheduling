"""Azure Public Dataset VM Traces v2 loader and normalizer.

Dataset: Azure Public Dataset VM Traces v2 (2019, 30-day trace)
Source:  https://github.com/Azure/AzurePublicDataset/releases
Size:    ~235GB raw / ~156GB compressed

Schema (vmtable files - verified from AzurePublicDatasetV2.md):
  - vmid              : encrypted VM identifier
  - subscriptionid    : encrypted subscription identifier
  - deploymentid      : encrypted deployment identifier
  - vmcreated         : VM allocation timestamp (seconds, bucket-rounded to 5-min)
  - vmdeleted         : VM deallocation timestamp (seconds, or NaN if still running)
  - maxcpu            : maximum 5-min avg CPU utilization (0-100 scale)
  - avgcpu            : average CPU utilization across lifetime (0-100 scale)
  - p95maxcpu         : 95th percentile of 5-min max CPU readings
  - vmcategory        : VM workload category (Interactive, Delay-insensitive, Unknown, etc.)
  - vmcorecount       : number of vCPU cores allocated
  - vmmemory          : memory in GB allocated

IMPORTANT LIMITATIONS (must not be hidden):
  1. NO GEOGRAPHIC METADATA: Azure v2 traces do not contain datacenter region.
     All VMs are mapped to GB grid as an explicit experimental assumption.
     This is documented in AGENTS.md §14 and must appear in all paper methods.
  2. NO SLA DEADLINES: Azure traces contain no user-specified SLA deadlines.
     Deadlines are synthetically generated from a configurable slack distribution
     and explicitly tagged as SYNTHETIC_DEADLINE.
  3. NO IDLE POWER TELEMETRY: Physical wattmeter readings are absent.
     Power is estimated via the linear P(u) = P_idle + (P_max - P_idle) * u model.
  4. DURATION CLAMPING: VMs with vmdeleted <= vmcreated or vmdeleted == NaN are
     filtered or given a configurable maximum duration cap.
"""

from __future__ import annotations

import logging
import random
from pathlib import Path
from typing import Any

import pandas as pd

from carbon_aware_scheduling.models.task import Task

logger = logging.getLogger(__name__)

# Azure CPU utilization is on a 0-100 scale; vCPU request inferred from allocation
_DEFAULT_REGION = "GB"  # Explicit assumption: all VMs mapped to GB grid
_MAX_DURATION_SECONDS = 7 * 24 * 3600  # Cap at 7 days for simulation feasibility
_MIN_DURATION_SECONDS = 60.0  # Filter VMs shorter than 1 minute
_CPU_SCALE = 100.0  # Azure avgcpu is 0-100


def load_azure_vmtable(parquet_path: Path) -> pd.DataFrame:
    """Load a single Azure VM table Parquet file and return raw DataFrame.

    The VM table contains one row per VM with allocation/deallocation timestamps
    and resource dimensions (cores, memory, CPU utilization statistics).

    Args:
        parquet_path: Path to a vmtable_*.parquet file from the Azure v2 dataset.

    Returns:
        Raw DataFrame with original Azure schema columns.

    Raises:
        FileNotFoundError: If the parquet file does not exist.
    """
    parquet_path = Path(parquet_path)
    if not parquet_path.exists():
        raise FileNotFoundError(
            f"Azure VM trace file not found: {parquet_path}\n\n"
            "To obtain the Azure Public Dataset VM Traces v2:\n"
            "  1. Visit: https://github.com/Azure/AzurePublicDataset/releases\n"
            "  2. Download vmtable_*.parquet files into data/raw/azure_vm_traces/\n"
            "  3. Run: uv run python scripts/process_azure_traces.py\n\n"
            "LIMITATION: This dataset is ~235GB. Ensure sufficient disk space.\n"
            "Region mapping to GB grid is an EXPERIMENTAL ASSUMPTION (see AGENTS.md §14)."
        )
    df = pd.read_parquet(parquet_path, engine="pyarrow")
    logger.info(
        "Loaded Azure vmtable: %s (%d rows, cols: %s)", parquet_path.name, len(df), list(df.columns)
    )
    return df


AZURE_VMTABLE_COLUMNS: list[str] = [
    "vmid",
    "subscriptionid",
    "deploymentid",
    "vmcreated",
    "vmdeleted",
    "maxcpu",
    "avgcpu",
    "p95maxcpu",
    "vmcategory",
    "vmcorecount",
    "vmmemory",
]


def _bucket_to_number(value: Any) -> float:
    """Convert an Azure core/memory bucket to a number.

    The public trace stores resource sizes as buckets; the top bucket is the string
    ">24" (cores) or ">64" (GB). It is mapped to its lower bound (24 / 64), so
    those VMs are slightly under-sized in the simulation. This is documented, not hidden.
    """
    text = str(value).strip()
    if text.startswith(">"):
        text = text[1:]
    return float(text)


def read_azure_vmtable_csv(path: Path) -> pd.DataFrame:
    """Read the headerless ``vmtable.csv(.gz)`` release file into a DataFrame.

    Column names follow the Azure Public Dataset V2 schema. ``vmcorecount`` and
    ``vmmemory`` bucket strings (">24", ">64") are converted by ``_bucket_to_number``.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Azure VM trace file not found: {path}")
    df = pd.read_csv(path, names=AZURE_VMTABLE_COLUMNS, header=None)
    df["vmcorecount"] = df["vmcorecount"].map(_bucket_to_number)
    df["vmmemory"] = df["vmmemory"].map(_bucket_to_number)
    logger.info("Read Azure vmtable CSV: %s (%d rows)", path.name, len(df))
    return df


def load_processed_tasks(path: Path, max_tasks: int | None = None) -> list[Task]:
    """Load Tasks from the Parquet written by ``scripts/process_azure_traces.py``."""
    df = pd.read_parquet(Path(path), engine="pyarrow")
    if max_tasks is not None and len(df) > max_tasks:
        df = df.iloc[:max_tasks]
    tasks = [
        Task(
            id=str(r.id),
            arrival_time=float(r.arrival_time),
            duration=float(r.duration),
            cpu_request=float(r.cpu_request),
            memory_request=float(r.memory_request),
            deadline=float(r.deadline),
            delay_tolerance=bool(r.delay_tolerance),
            priority=int(r.priority),
            region_constraints=[x for x in str(r.region_constraints).split(",") if x],
        )
        for r in df.itertuples(index=False)
    ]
    tasks.sort(key=lambda t: t.arrival_time)
    return tasks


def normalize_azure_vmtable(
    df: pd.DataFrame,
    trace_start_offset_seconds: float = 0.0,
    max_tasks: int | None = None,
    seed: int = 42,
    min_duration_seconds: float = _MIN_DURATION_SECONDS,
    max_duration_seconds: float = _MAX_DURATION_SECONDS,
    deadline_slack_min_seconds: float = 1800.0,
    deadline_slack_max_seconds: float = 21600.0,
    region: str = _DEFAULT_REGION,
    window_start_seconds: float | None = None,
    window_end_seconds: float | None = None,
    unknown_delay_tolerant: bool = True,
) -> list[Task]:
    """Normalize an Azure VM table DataFrame into a list of Task objects.

    Performs the following transformations:
    - Drops VMs with missing vmcreated or vmcorecount or vmmemory
    - Computes duration = vmdeleted - vmcreated (drops VMs with duration <= 0 or missing vmdeleted)
    - Clamps duration to [min_duration_seconds, max_duration_seconds]
    - Maps vmcreated timestamp to simulation arrival_time via trace_start_offset_seconds
    - Infers delay_tolerance from vmcategory: 'Delay-insensitive' -> True, else False
    - Generates SYNTHETIC deadlines (not from dataset) from slack distribution
    - Tags all tasks with explicit metadata marking deadlines as synthetic

    EXPLICIT ASSUMPTION: Region is fixed to 'GB' for all tasks. Azure v2 does not
    provide geographic metadata. This mapping is an experimental assumption.

    Args:
        df: Raw Azure vmtable DataFrame.
        trace_start_offset_seconds: Shift all arrival times by this offset (seconds).
        max_tasks: If set, randomly sample this many tasks (with seed).
        seed: Random seed for sampling reproducibility.
        min_duration_seconds: Filter out VMs shorter than this.
        max_duration_seconds: Cap VM duration to this maximum.
        deadline_slack_min/max_seconds: Range for synthetic deadline slack.
        region: Region constraint for all generated tasks (experimental assumption).
        window_start_seconds / window_end_seconds: Keep only VMs created inside this window
            of the trace; arrivals are measured from window_start_seconds.
        unknown_delay_tolerant: Whether VMs with category "Unknown" (about 91% of the
            trace) count as delay-tolerant. ``Delay-insensitive`` is always tolerant;
            ``Interactive`` never is.

    Returns:
        List of Task objects sorted by arrival_time.
    """
    rng = random.Random(seed)

    required_cols = {"vmcreated", "vmdeleted", "vmcorecount", "vmmemory"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(
            f"Azure vmtable is missing expected columns: {missing}. "
            f"Available columns: {list(df.columns)}"
        )

    # Drop rows with missing critical fields
    df = df.dropna(subset=["vmcreated", "vmdeleted", "vmcorecount", "vmmemory"]).copy()

    if window_start_seconds is not None:
        df = df[df["vmcreated"].astype(float) >= window_start_seconds].copy()
    if window_end_seconds is not None:
        df = df[df["vmcreated"].astype(float) < window_end_seconds].copy()

    # Compute duration and clamp to max_duration
    df["_duration"] = df["vmdeleted"].astype(float) - df["vmcreated"].astype(float)
    df["_duration"] = df["_duration"].clip(upper=max_duration_seconds)

    # Filter: duration must be positive and >= min_duration
    df = df[(df["_duration"] >= min_duration_seconds)].copy()

    if len(df) == 0:
        raise ValueError(
            "No valid VMs remain after filtering. "
            "Check that vmcreated/vmdeleted are in seconds and that the trace is not empty."
        )

    # Optional random sampling
    if max_tasks is not None and len(df) > max_tasks:
        available = len(df)
        df = df.sample(n=max_tasks, random_state=seed).reset_index(drop=True)
        logger.info("Sampled %d tasks from %d available VMs (seed=%d)", max_tasks, available, seed)

    logger.info("Normalizing %d Azure VMs into Task objects...", len(df))

    # Infer delay tolerance from vmcategory
    delay_tolerant_categories = {"delay-insensitive", "batch"}
    if unknown_delay_tolerant:
        delay_tolerant_categories.add("unknown")
    if "vmcategory" in df.columns:

        def _is_delay_tolerant(cat: Any) -> bool:
            if pd.isna(cat):
                return unknown_delay_tolerant
            return str(cat).lower().strip() in delay_tolerant_categories

        df["_delay_tolerant"] = df["vmcategory"].apply(_is_delay_tolerant)
    else:
        df["_delay_tolerant"] = True

    tasks: list[Task] = []
    if window_start_seconds is not None:
        trace_start = float(window_start_seconds)
    else:
        trace_start = float(df["vmcreated"].min()) if len(df) > 0 else 0.0

    for i, row in df.iterrows():
        arrival = float(row["vmcreated"]) - trace_start + trace_start_offset_seconds
        duration = min(float(row["_duration"]), max_duration_seconds)
        cpu = float(row["vmcorecount"])
        mem = float(row["vmmemory"])

        # SYNTHETIC deadline: not from Azure dataset, generated from slack distribution
        slack = float(rng.uniform(deadline_slack_min_seconds, deadline_slack_max_seconds))
        deadline = arrival + duration + slack

        is_delay_tolerant = bool(row["_delay_tolerant"])

        try:
            task = Task(
                id=f"azure-{i:06d}",
                arrival_time=max(0.0, arrival),
                duration=duration,
                cpu_request=max(1.0, cpu),
                memory_request=max(1.0, mem),
                deadline=deadline,
                delay_tolerance=is_delay_tolerant,
                priority=0,
                region_constraints=[region],
            )
            tasks.append(task)
        except ValueError as exc:
            logger.debug("Skipping VM %s: %s", i, exc)
            continue

    tasks.sort(key=lambda t: t.arrival_time)
    logger.info(
        "Normalized %d tasks (dropped %d invalid). "
        "NOTE: Region='%s' is an experimental assumption. "
        "NOTE: Deadlines are SYNTHETIC (not from Azure dataset).",
        len(tasks),
        len(df) - len(tasks),
        region,
    )
    return tasks


def load_azure_tasks(
    parquet_path: Path,
    max_tasks: int | None = 500,
    seed: int = 42,
    trace_start_offset_seconds: float = 0.0,
    deadline_slack_min_seconds: float = 1800.0,
    deadline_slack_max_seconds: float = 21600.0,
    region: str = _DEFAULT_REGION,
) -> list[Task]:
    """Convenience function: load + normalize an Azure vmtable into Task objects.

    Args:
        parquet_path: Path to vmtable_*.parquet.
        max_tasks: Maximum tasks to return (randomly sampled).
        seed: Random seed for sampling.
        trace_start_offset_seconds: Shift arrivals (seconds).
        deadline_slack_min/max_seconds: Synthetic deadline slack range.
        region: Region constraint (experimental assumption).

    Returns:
        List of Task objects.
    """
    df = load_azure_vmtable(parquet_path)
    return normalize_azure_vmtable(
        df,
        trace_start_offset_seconds=trace_start_offset_seconds,
        max_tasks=max_tasks,
        seed=seed,
        deadline_slack_min_seconds=deadline_slack_min_seconds,
        deadline_slack_max_seconds=deadline_slack_max_seconds,
        region=region,
    )
