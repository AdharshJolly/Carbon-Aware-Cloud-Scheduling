"""Replication statistics: mean, sample std and a two-sided Student-t confidence interval."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class MeanCI:
    """Summary of replicate values."""

    n: int
    mean: float
    std: float
    ci_low: float
    ci_high: float

    @property
    def half_width(self) -> float:
        return (self.ci_high - self.ci_low) / 2.0


def mean_ci(values: Sequence[float], confidence: float = 0.95) -> MeanCI:
    """Mean with a Student-t confidence interval (needs scipy for the t quantile).

    With a single value the interval collapses to the value (no spread can be estimated).
    """
    n = len(values)
    if n == 0:
        raise ValueError("mean_ci needs at least one value")
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be in (0, 1)")
    mean = math.fsum(values) / n
    if n == 1:
        return MeanCI(1, mean, 0.0, mean, mean)
    std = math.sqrt(math.fsum((v - mean) ** 2 for v in values) / (n - 1))
    from scipy import stats

    t_crit = float(stats.t.ppf(0.5 + confidence / 2.0, df=n - 1))
    half = t_crit * std / math.sqrt(n)
    return MeanCI(n, mean, std, mean - half, mean + half)
