"""Carbon-intensity forecasters: what a scheduler is allowed to *believe* about the future.

Energy and carbon accounting always use the actual trace. A scheduler bound to a
``ForecastView`` still sees the actual current intensity, but its lookahead queries
(``get_forecast``) come from a ``Forecaster`` that only uses information available at the
query time, so a policy can no longer win by peeking at future actuals.

Error-model parameters (``NoisyForecast``) are explicit assumptions, not measured NESO errors.
"""

from __future__ import annotations

from typing import Protocol

import numpy as np

from carbon_aware_scheduling.models.carbon_trace import CarbonTrace


class Forecaster(Protocol):
    """Predicts intensity at a future time given only what is known at ``now``."""

    def predict(self, trace: CarbonTrace, now: float, target: float) -> float: ...


class PerfectForecast:
    """Oracle: returns the actual future intensity (upper bound on forecast quality)."""

    def predict(self, trace: CarbonTrace, now: float, target: float) -> float:
        return trace.get_intensity(target)


class PersistenceForecast:
    """The future equals the present. Carries no information, so lookahead never defers."""

    def predict(self, trace: CarbonTrace, now: float, target: float) -> float:
        return trace.get_intensity(now)


class DiurnalPersistenceForecast:
    """Same time yesterday (known history only); falls back to the present if < 24 h elapsed."""

    def predict(self, trace: CarbonTrace, now: float, target: float) -> float:
        src = target - 86400.0
        while src > now:
            src -= 86400.0
        if src < trace.timestamps[0]:
            return trace.get_intensity(now)
        return trace.get_intensity(src)


class NoisyForecast:
    """Actual value times lognormal noise whose spread grows with lead time.

    sigma(lead) = sigma_base + sigma_per_hour * lead_hours. Deterministic for a given
    (seed, now, target), so repeated queries agree.
    """

    def __init__(self, sigma_base: float = 0.05, sigma_per_hour: float = 0.02, seed: int = 42):
        self.sigma_base = sigma_base
        self.sigma_per_hour = sigma_per_hour
        self.seed = seed

    def predict(self, trace: CarbonTrace, now: float, target: float) -> float:
        actual = trace.get_intensity(target)
        lead_h = max(0.0, target - now) / 3600.0
        sigma = self.sigma_base + self.sigma_per_hour * lead_h
        rng = np.random.default_rng([self.seed, int(round(now)), int(round(target))])
        return float(actual * np.exp(rng.normal(0.0, sigma)))


class ForecastView(CarbonTrace):
    """A CarbonTrace whose lookahead comes from a forecaster; actuals pass through unchanged."""

    def __init__(self, actual: CarbonTrace, forecaster: Forecaster) -> None:
        super().__init__(actual.timestamps, actual.intensities)
        self._actual = actual
        self._forecaster = forecaster

    def get_forecast(
        self, current_time: float, horizon_seconds: float
    ) -> list[tuple[float, float]]:
        return [
            (
                t,
                ci
                if t <= current_time
                else self._forecaster.predict(self._actual, current_time, t),
            )
            for t, ci in self._actual.get_forecast(current_time, horizon_seconds)
        ]


def make_forecaster(kind: str, seed: int = 42, **kwargs: float) -> Forecaster:
    """Build a forecaster by name: perfect | persistence | diurnal | noisy."""
    if kind == "perfect":
        return PerfectForecast()
    if kind == "persistence":
        return PersistenceForecast()
    if kind == "diurnal":
        return DiurnalPersistenceForecast()
    if kind == "noisy":
        return NoisyForecast(seed=seed, **kwargs)
    raise ValueError(f"Unknown forecaster '{kind}'")
