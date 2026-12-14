"""Forecasters must only use information available at query time."""

import numpy as np
import pytest

from carbon_aware_scheduling.models import CarbonTrace
from carbon_aware_scheduling.models.forecast import (
    DiurnalPersistenceForecast,
    ForecastView,
    NoisyForecast,
    PerfectForecast,
    PersistenceForecast,
    make_forecaster,
)


def _trace() -> CarbonTrace:
    t = np.arange(0, 3 * 86400.0, 1800.0)
    return CarbonTrace(t, 200.0 + 100.0 * np.sin(2 * np.pi * t / 86400.0))


def test_perfect_matches_actual():
    tr = _trace()
    assert PerfectForecast().predict(tr, 0.0, 5000.0) == tr.get_intensity(5000.0)


def test_persistence_ignores_future():
    tr = _trace()
    assert PersistenceForecast().predict(tr, 1000.0, 40000.0) == tr.get_intensity(1000.0)


def test_diurnal_uses_only_past():
    tr = _trace()
    now = 2 * 86400.0 + 3600.0
    assert DiurnalPersistenceForecast().predict(tr, now, now + 7200.0) == tr.get_intensity(
        now + 7200.0 - 86400.0
    )
    # less than 24 h of history -> falls back to current value
    assert DiurnalPersistenceForecast().predict(tr, 3600.0, 7200.0) == tr.get_intensity(3600.0)


def test_noisy_is_deterministic_and_grows_with_lead():
    tr = _trace()
    f = NoisyForecast(seed=1)
    assert f.predict(tr, 0.0, 7200.0) == f.predict(tr, 0.0, 7200.0)
    errs_near = [
        abs(NoisyForecast(seed=s).predict(tr, 0, 3600) / tr.get_intensity(3600) - 1)
        for s in range(200)
    ]
    errs_far = [
        abs(NoisyForecast(seed=s).predict(tr, 0, 36000) / tr.get_intensity(36000) - 1)
        for s in range(200)
    ]
    assert np.mean(errs_far) > np.mean(errs_near)


def test_view_keeps_actuals_and_replaces_future():
    tr = _trace()
    view = ForecastView(tr, PersistenceForecast())
    assert view.get_intensity(40000.0) == tr.get_intensity(40000.0)
    fc = view.get_forecast(1800.0, 7200.0)
    assert all(ci == tr.get_intensity(1800.0) for _, ci in fc)


def test_factory():
    assert isinstance(make_forecaster("noisy", seed=3, sigma_base=0.1), NoisyForecast)
    with pytest.raises(ValueError):
        make_forecaster("magic")
