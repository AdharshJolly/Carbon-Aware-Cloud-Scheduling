"""Free, key-less carbon-intensity adapters for grids other than GB.

Every adapter returns the same DataFrame schema as the NESO loader
(`timestamp_utc`, `carbon_intensity_gco2_kwh`), so `neso_df_to_carbon_trace` and the
Parquet helpers work unchanged.

Sources (verified reachable without an API key on 2026-12-14):
  FR   ODRE eco2mix national real-time, field `taux_co2`, 15-min.
  DK1/DK2  Energi Data Service dataset CO2Emis, 5-min.

ASSUMPTION: the sources use different methodologies (e.g. operational vs. consumption
based, different coverage of imports). Cross-grid differences are indicative; do not
present them as like-for-like lifecycle figures.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any
from urllib.parse import urlencode

import pandas as pd

from carbon_aware_scheduling.data.neso_loader import _fetch_json

logger = logging.getLogger(__name__)

_ODRE_URL = (
    "https://odre.opendatasoft.com/api/explore/v2.1/catalog/datasets/eco2mix-national-tr/records"
)
_EDS_URL = "https://api.energidataservice.dk/dataset/CO2Emis"
_ODRE_PAGE = 100
_COLUMNS = ["timestamp_utc", "carbon_intensity_gco2_kwh"]

Fetcher = Callable[[str], dict[str, Any]]


def _to_frame(rows: list[tuple[str, float]]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(columns=_COLUMNS)
    df = pd.DataFrame(rows, columns=_COLUMNS)
    df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)
    df["carbon_intensity_gco2_kwh"] = df["carbon_intensity_gco2_kwh"].astype(float)
    return df.drop_duplicates("timestamp_utc").sort_values("timestamp_utc").reset_index(drop=True)


def fetch_fr_range(start: date, end: date, fetch: Fetcher = _fetch_json) -> pd.DataFrame:
    """France national CO2 intensity (gCO2e/kWh), 15-min, inclusive of `end` day."""
    where = (
        f"date_heure>='{start.isoformat()}T00:00:00Z' AND "
        f"date_heure<'{(end + timedelta(days=1)).isoformat()}T00:00:00Z' "
        "AND taux_co2 IS NOT NULL"
    )
    rows: list[tuple[str, float]] = []
    offset = 0
    while True:
        qs = urlencode(
            {
                "select": "date_heure,taux_co2",
                "where": where,
                "order_by": "date_heure",
                "limit": _ODRE_PAGE,
                "offset": offset,
            }
        )
        page = fetch(f"{_ODRE_URL}?{qs}").get("results", [])
        rows += [(r["date_heure"], float(r["taux_co2"])) for r in page]
        if len(page) < _ODRE_PAGE:
            break
        offset += _ODRE_PAGE
    return _to_frame(rows)


def fetch_dk_range(
    start: date, end: date, area: str = "DK1", fetch: Fetcher = _fetch_json
) -> pd.DataFrame:
    """Denmark CO2 intensity (gCO2e/kWh) for price area DK1 or DK2, 5-min."""
    if area not in ("DK1", "DK2"):
        raise ValueError(f"area must be DK1 or DK2, got {area!r}")
    qs = urlencode(
        {
            "start": f"{start.isoformat()}T00:00",
            "end": f"{(end + timedelta(days=1)).isoformat()}T00:00",
            "filter": json.dumps({"PriceArea": [area]}),
            "sort": "Minutes5UTC asc",
            "limit": 0,
        }
    )
    for attempt in range(4):
        try:
            data = fetch(f"{_EDS_URL}?{qs}")
        except RuntimeError as exc:  # HTTP 429 surfaces as a retried-then-failed fetch
            if attempt == 3:
                raise
            logger.warning("Energi Data Service fetch failed (%s); waiting 50 s", exc)
            time.sleep(50)
            continue
        if data.get("statusCode") == 429:
            time.sleep(50)
            continue
        break
    rows = [
        (r["Minutes5UTC"] + "Z", float(r["CO2Emission"]))
        for r in data.get("records", [])
        if r.get("CO2Emission") is not None
    ]
    return _to_frame(rows)


def fetch_zone_range(zone: str, start: date, end: date) -> pd.DataFrame:
    """Dispatch by zone code: GB | FR | DK1 | DK2."""
    if zone == "GB":
        from carbon_aware_scheduling.data.neso_loader import fetch_neso_range

        return fetch_neso_range(start, end)
    if zone == "FR":
        return fetch_fr_range(start, end)
    if zone in ("DK1", "DK2"):
        return fetch_dk_range(start, end, zone)
    raise ValueError(f"No free adapter for zone {zone!r}; supported: GB, FR, DK1, DK2")
