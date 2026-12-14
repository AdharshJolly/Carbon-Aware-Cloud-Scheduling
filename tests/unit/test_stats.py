"""Tests for replication statistics (hand-computed values)."""

import pytest

from carbon_aware_scheduling.evaluation.stats import mean_ci


def test_mean_std_and_ci_hand_computed() -> None:
    # values 1..5: mean 3, sample std sqrt(2.5); t(0.975, df=4) = 2.776445
    res = mean_ci([1.0, 2.0, 3.0, 4.0, 5.0])
    assert res.n == 5
    assert res.mean == pytest.approx(3.0)
    assert res.std == pytest.approx(2.5**0.5)
    assert res.half_width == pytest.approx(2.776445 * (2.5**0.5) / 5**0.5, rel=1e-5)


def test_single_value_collapses() -> None:
    res = mean_ci([7.0])
    assert (res.mean, res.ci_low, res.ci_high) == (7.0, 7.0, 7.0)


def test_rejects_empty_and_bad_confidence() -> None:
    with pytest.raises(ValueError):
        mean_ci([])
    with pytest.raises(ValueError):
        mean_ci([1.0, 2.0], confidence=1.5)
