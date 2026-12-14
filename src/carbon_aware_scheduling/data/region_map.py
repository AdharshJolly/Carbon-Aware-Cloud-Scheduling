"""Cloud region -> grid zone mapping (explicit modelling assumption, see the CSV notes)."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

_DEFAULT = Path(__file__).resolve().parents[3] / "data" / "mappings" / "cloud_region_to_zone.csv"


@dataclass(frozen=True)
class RegionMapping:
    provider: str
    region: str
    zone: str
    adapter: str  # "free" = built-in adapter; "token" = needs an API key; "none" = no source yet
    note: str


def load_region_map(path: Path | None = None) -> dict[tuple[str, str], RegionMapping]:
    """Load mappings keyed by (provider, region), both lower-cased."""
    path = Path(path) if path else _DEFAULT
    out: dict[tuple[str, str], RegionMapping] = {}
    with path.open(encoding="utf-8", newline="") as fh:
        rows = (ln for ln in fh if ln.strip() and not ln.lstrip().startswith("#"))
        for row in csv.DictReader(rows):
            m = RegionMapping(
                row["provider"].lower(),
                row["region"].lower(),
                row["zone"],
                row["adapter"],
                row["note"],
            )
            out[(m.provider, m.region)] = m
    return out


def zone_for(provider: str, region: str, path: Path | None = None) -> RegionMapping:
    """Look up a cloud region; raises KeyError rather than guessing an unmapped one."""
    return load_region_map(path)[(provider.lower(), region.lower())]
