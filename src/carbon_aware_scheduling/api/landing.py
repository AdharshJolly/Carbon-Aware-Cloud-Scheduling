"""Landing-page endpoints: real grid data per region and headline engine results.

Nothing here is hand-typed. `/api/regions` summarises the cached grid traces in
`data/processed/`; `/api/findings` runs the engine and reports what it measured.
"""

from __future__ import annotations

from functools import cache
from typing import Any

import pandas as pd
from fastapi import APIRouter

from carbon_aware_scheduling.api.runs import ROOT, RunRequest, execute, prepare_config
from carbon_aware_scheduling.cli import load_config
from carbon_aware_scheduling.evaluation.spatial import ZONE_FILES, run_spatial_comparison

router = APIRouter()

# Zone -> (label, latitude, longitude). Coordinates are map markers for the grid's main load
# centre, used only to place a point on the globe.
ZONES: dict[str, tuple[str, float, float]] = {
    "GB": ("Great Britain (NESO)", 51.5, -0.1),
    "FR": ("France (RTE eco2mix)", 48.9, 2.35),
    "DK1": ("Denmark West (Energinet)", 56.2, 9.5),
}
DATA_DIR = ROOT / "data" / "processed"


@cache
def _regions() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for zone, (label, lat, lng) in ZONES.items():
        path = DATA_DIR / ZONE_FILES[zone]
        if not path.exists():
            continue
        df = pd.read_parquet(path)
        s = df.set_index(pd.to_datetime(df["timestamp_utc"], utc=True))["carbon_intensity_gco2_kwh"]
        six_hourly = s.resample("6h").mean().dropna()
        out.append(
            {
                "zone": zone,
                "label": label,
                "lat": lat,
                "lng": lng,
                "mean": round(float(s.mean()), 1),
                "min": round(float(s.min()), 1),
                "max": round(float(s.max()), 1),
                "start_utc": s.index[0].isoformat(),
                "end_utc": s.index[-1].isoformat(),
                "series_6h": [round(float(v), 1) for v in six_hourly.to_numpy()],
            }
        )
    return out


@router.get("/api/regions")
def regions() -> dict[str, Any]:
    return {
        "note": (
            "Real grid carbon intensity, 2026-11-01 to 2026-11-14. Methodologies differ per "
            "source, so cross-grid gaps are indicative."
        ),
        "regions": _regions(),
    }


def _total(req: RunRequest) -> tuple[float, float, float]:
    """(FCFS total, FCFS dynamic, carbon-aware total) in gCO2e for a request."""
    _, _, _, fcfs, aware = execute(req)
    return fcfs.total_carbon_gco2, fcfs.dynamic_carbon_gco2, aware.total_carbon_gco2


def _pct(base: float, value: float) -> float:
    return round(100.0 * (1.0 - value / base), 1) if base > 0 else 0.0


@cache
def _findings() -> dict[str, Any]:
    demo = RunRequest(preset="demo-24h", policy="threshold", node_sleep=False)
    demo_total, demo_dyn, demo_aware = _total(demo)
    sleep_total, _, sleep_aware = _total(demo.model_copy(update={"node_sleep": True}))
    result: dict[str, Any] = {
        "demo_24h": {
            "threshold_saving_pct": _pct(demo_total, demo_aware),
            "idle_share_pct": round(100.0 * (1.0 - demo_dyn / demo_total), 1),
            "node_sleep_saving_pct": _pct(demo_total, sleep_total),
            "node_sleep_plus_threshold_saving_pct": _pct(demo_total, sleep_aware),
        },
        "gb_2week": None,
        "spatial": None,
    }
    gb = RunRequest(preset="gb-2week", policy="threshold", node_sleep=False)
    if (ROOT / "data/processed/neso_carbon.parquet").exists():
        awake_total, _, _ = _total(gb)
        asleep_total, _, _ = _total(gb.model_copy(update={"node_sleep": True}))
        result["gb_2week"] = {"node_sleep_saving_pct": _pct(awake_total, asleep_total)}
        if all((DATA_DIR / f).exists() for f in ZONE_FILES.values()):
            cfg = prepare_config(gb.model_copy(update={"node_sleep": True}))
            rows = run_spatial_comparison(
                load_config(ROOT / "configs/neso_2week.yaml") | cfg, DATA_DIR
            )
            result["spatial"] = [
                {
                    "label": r.label,
                    "total_gco2": round(r.total_gco2),
                    "dynamic_gco2": round(r.dynamic_gco2),
                    "saving_vs_home_pct": round(r.saving_vs_home_pct, 1),
                    "sla_violation_pct": round(100 * r.sla_violation_rate, 1),
                }
                for r in rows
            ]
    return result


@router.get("/api/findings")
def findings() -> dict[str, Any]:
    return {
        "note": (
            "Each figure is measured by running the engine now. The workload is synthetic; "
            "the 2-week and spatial runs use real grid data."
        ),
        **_findings(),
    }
