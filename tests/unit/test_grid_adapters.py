"""Adapters and region map, with the HTTP layer stubbed (no network)."""

from datetime import date

import pytest

from carbon_aware_scheduling.data import grid_adapters as ga
from carbon_aware_scheduling.data.region_map import zone_for


def test_fr_paginates_and_sorts() -> None:
    pages = [
        {
            "results": [
                {"date_heure": f"2026-11-01T00:{15 * i:02d}:00+00:00", "taux_co2": 40 + i}
                for i in range(4)
            ]
            * 25
        },  # 100 rows (duplicates collapse)
        {"results": [{"date_heure": "2026-11-01T01:00:00+00:00", "taux_co2": 50}]},
    ]
    calls: list[str] = []

    def fake(url: str) -> dict:
        calls.append(url)
        return pages[len(calls) - 1]

    df = ga.fetch_fr_range(date(2026, 11, 1), date(2026, 11, 1), fetch=fake)
    assert len(calls) == 2 and "offset=100" in calls[1]
    assert list(df["carbon_intensity_gco2_kwh"]) == [40.0, 41.0, 42.0, 43.0, 50.0]
    assert str(df["timestamp_utc"].dt.tz) == "UTC"


def test_dk_parses_and_validates_area() -> None:
    recs = {
        "records": [
            {"Minutes5UTC": "2026-11-01T00:05:00", "CO2Emission": 120.0},
            {"Minutes5UTC": "2026-11-01T00:00:00", "CO2Emission": 100.0},
            {"Minutes5UTC": "2026-11-01T00:10:00", "CO2Emission": None},
        ]
    }
    df = ga.fetch_dk_range(date(2026, 11, 1), date(2026, 11, 1), "DK2", fetch=lambda u: recs)
    assert list(df["carbon_intensity_gco2_kwh"]) == [100.0, 120.0]
    with pytest.raises(ValueError):
        ga.fetch_dk_range(date(2026, 11, 1), date(2026, 11, 1), "DK9", fetch=lambda u: recs)


def test_region_map_known_and_unmapped() -> None:
    assert zone_for("Azure", "UKSouth").zone == "GB"
    assert zone_for("aws", "eu-west-3").adapter == "free"
    assert zone_for("azure", "northeurope").adapter == "token"
    with pytest.raises(KeyError):
        zone_for("azure", "atlantis")


def test_unknown_zone_rejected() -> None:
    with pytest.raises(ValueError):
        ga.fetch_zone_range("XX", date(2026, 11, 1), date(2026, 11, 2))
