"""NESO (National Energy System Operator) carbon intensity data fetcher and loader.

Fetches half-hourly GB grid carbon intensity from the Carbon Intensity API:
    https://api.carbonintensity.org.uk

API characteristics (verified 2026-09-08):
  - Endpoint: GET /intensity/date/{YYYY-MM-DD}
  - Returns 48 half-hourly intervals per day
  - Fields: from (ISO8601 UTC), to (ISO8601 UTC), intensity.forecast (int), intensity.actual (int|null)
  - Units: gCO2e/kWh
  - No API key required for public endpoints
  - Rate limit: ~10 requests/second (unauthenticated)

NOTE: The GB grid has NO regional breakdown. All carbon intensity values apply to
the entire GB transmission network. Mapping Azure VMs to this single grid is an
explicit experimental assumption, documented in AGENTS.md §14.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

from carbon_aware_scheduling.models.carbon_trace import CarbonTrace

logger = logging.getLogger(__name__)

_API_BASE = "https://api.carbonintensity.org.uk"
_HALF_HOUR_SECONDS = 1800.0


def _fetch_json(url: str, timeout: int = 30) -> dict[str, Any]:
    """Fetch JSON from URL with basic retry logic."""
    req = Request(url, headers={"Accept": "application/json"})
    for attempt in range(3):
        try:
            with urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (HTTPError, URLError) as exc:
            if attempt == 2:
                raise RuntimeError(f"Failed to fetch {url} after 3 attempts: {exc}") from exc
            wait = 2**attempt
            logger.warning("Request failed (%s), retrying in %ds...", exc, wait)
            time.sleep(wait)
    raise RuntimeError(f"Unreachable: {url}")


def fetch_neso_day(target_date: date) -> list[dict[str, Any]]:
    """Fetch one day of GB carbon intensity half-hourly records from the NESO API.

    Args:
        target_date: The calendar date to fetch.

    Returns:
        List of raw API records, each with keys: from, to, intensity (dict).

    Raises:
        RuntimeError: If the API request fails after retries.
    """
    url = f"{_API_BASE}/intensity/date/{target_date.isoformat()}"
    logger.debug("Fetching NESO carbon intensity for %s", target_date)
    response = _fetch_json(url)
    records = response.get("data", [])
    logger.debug("  -> %d half-hourly intervals", len(records))
    return records


def fetch_neso_range(start_date: date, end_date: date) -> pd.DataFrame:
    """Fetch multiple days of GB carbon intensity and return as a DataFrame.

    Uses `actual` value when available, falls back to `forecast` otherwise.
    This is explicitly documented: future/upcoming periods only have forecasts.

    Args:
        start_date: First date to fetch (inclusive).
        end_date: Last date to fetch (inclusive).

    Returns:
        DataFrame with columns: [timestamp_utc (datetime64[ns, UTC]), carbon_intensity_gco2_kwh (float),
                                  source (str: 'actual'|'forecast'), index (str)].
        Sorted by timestamp_utc ascending.
    """
    rows: list[dict[str, Any]] = []
    current = start_date
    while current <= end_date:
        try:
            records = fetch_neso_day(current)
            for rec in records:
                intensity = rec.get("intensity", {})
                actual = intensity.get("actual")
                forecast = intensity.get("forecast")
                # Use actual if available, else forecast; document which was used
                if actual is not None:
                    ci_value = float(actual)
                    source = "actual"
                elif forecast is not None:
                    ci_value = float(forecast)
                    source = "forecast"
                else:
                    logger.warning("No CI value for interval %s, skipping", rec.get("from"))
                    continue

                rows.append(
                    {
                        "timestamp_utc": pd.Timestamp(rec["from"], tz="UTC"),
                        "carbon_intensity_gco2_kwh": ci_value,
                        "source": source,
                        "index": intensity.get("index", "unknown"),
                    }
                )
        except RuntimeError as exc:
            logger.warning("Skipping %s due to API error: %s", current, exc)

        current += timedelta(days=1)
        # Polite rate limiting
        if current <= end_date:
            time.sleep(0.1)

    if not rows:
        raise ValueError(f"No carbon intensity data fetched for range {start_date} to {end_date}")

    df = pd.DataFrame(rows).sort_values("timestamp_utc").reset_index(drop=True)
    return df


def neso_df_to_carbon_trace(
    df: pd.DataFrame,
    sim_start_utc: datetime,
    sim_duration_seconds: float,
) -> CarbonTrace:
    """Convert a NESO DataFrame to a CarbonTrace aligned to simulation time.

    Simulation time 0.0 corresponds to sim_start_utc.
    Timestamps are converted to seconds-since-sim-start.

    Args:
        df: DataFrame from fetch_neso_range with timestamp_utc and carbon_intensity_gco2_kwh.
        sim_start_utc: UTC datetime defining simulation t=0.
        sim_duration_seconds: Expected simulation duration for validation/logging.

    Returns:
        CarbonTrace with timestamps in simulation seconds.
    """
    if not isinstance(sim_start_utc, datetime):
        raise TypeError("sim_start_utc must be a datetime object")
    if sim_start_utc.tzinfo is None:
        sim_start_utc = sim_start_utc.replace(tzinfo=UTC)

    sim_start_ts = pd.Timestamp(sim_start_utc)

    # Convert UTC timestamps to sim-seconds
    timestamps_s = (df["timestamp_utc"] - sim_start_ts).dt.total_seconds().values.astype(float)
    intensities = df["carbon_intensity_gco2_kwh"].values.astype(float)

    # Filter to simulation window (allow some overflow for last-value hold)
    mask = (timestamps_s >= -_HALF_HOUR_SECONDS) & (
        timestamps_s <= sim_duration_seconds + _HALF_HOUR_SECONDS
    )
    timestamps_s = timestamps_s[mask]
    intensities = intensities[mask]

    if len(timestamps_s) == 0:
        raise ValueError(
            f"No NESO data overlaps simulation window "
            f"[{sim_start_utc}, +{sim_duration_seconds / 3600:.1f}h]. "
            "Check that your fetch date range covers the simulation period."
        )

    # Clamp negative timestamps to 0 (data before sim start)
    timestamps_s = np.maximum(timestamps_s, 0.0)

    # Deduplicate: keep first occurrence of each timestamp
    _, unique_idx = np.unique(timestamps_s, return_index=True)
    timestamps_s = timestamps_s[unique_idx]
    intensities = intensities[unique_idx]

    logger.info(
        "NESO CarbonTrace: %d intervals, CI range [%.0f, %.0f] gCO2e/kWh",
        len(timestamps_s),
        intensities.min(),
        intensities.max(),
    )
    return CarbonTrace(timestamps=timestamps_s, intensities=intensities)


def save_neso_parquet(df: pd.DataFrame, output_path: Path) -> None:
    """Persist a NESO DataFrame to Parquet for reproducible offline use."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output_path, index=False, engine="pyarrow")
    logger.info("Saved NESO data to %s (%d rows)", output_path, len(df))


def load_neso_parquet(parquet_path: Path) -> pd.DataFrame:
    """Load a previously cached NESO Parquet file."""
    parquet_path = Path(parquet_path)
    if not parquet_path.exists():
        raise FileNotFoundError(
            f"NESO Parquet file not found: {parquet_path}\n"
            "Run scripts/fetch_neso_carbon.py to download and cache the data."
        )
    df = pd.read_parquet(parquet_path, engine="pyarrow")
    logger.info("Loaded NESO data from %s (%d rows)", parquet_path, len(df))
    return df
