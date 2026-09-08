"""Carbon intensity time-series trace representation and forecast provider."""

from collections.abc import Sequence

import numpy as np


class CarbonTrace:
    """Represents time-varying grid carbon intensity (gCO2e/kWh) with zero-order hold step interpolation.

    Supports exact piecewise-constant lookup, lookahead forecast queries, and next-change event detection.
    """

    def __init__(
        self,
        timestamps: Sequence[float] | np.ndarray,
        intensities: Sequence[float] | np.ndarray,
    ) -> None:
        """Initialize carbon trace with aligned timestamps and carbon intensity signals.

        Args:
            timestamps: Strictly increasing 1D sequence of simulation timestamps in seconds.
            intensities: 1D sequence of grid carbon intensity values in gCO2e/kWh.

        Raises:
            ValueError: If lengths do not match, arrays are empty, timestamps are not strictly increasing,
                        or intensities contain negative values.
        """
        self.timestamps: np.ndarray = np.asarray(timestamps, dtype=float).ravel()
        self.intensities: np.ndarray = np.asarray(intensities, dtype=float).ravel()

        if len(self.timestamps) == 0 or len(self.intensities) == 0:
            raise ValueError("Timestamps and intensities must not be empty.")

        if len(self.timestamps) != len(self.intensities):
            raise ValueError(
                f"Timestamps length ({len(self.timestamps)}) does not match "
                f"intensities length ({len(self.intensities)})."
            )

        if len(self.timestamps) > 1 and not np.all(np.diff(self.timestamps) > 0):
            raise ValueError("Timestamps must be strictly monotonically increasing.")

        if np.any(self.intensities < 0.0):
            raise ValueError("Carbon intensities cannot contain negative values.")

        self.step_size: float = (
            float(self.timestamps[1] - self.timestamps[0]) if len(self.timestamps) > 1 else 1800.0
        )

    def get_intensity(self, current_time: float) -> float:
        """Retrieve carbon intensity at the given simulation time using zero-order hold.

        The carbon intensity is right-continuous (holds value of interval [t_i, t_{i+1})).
        Times before the first timestamp clamp to the first intensity; times past the final
        timestamp hold the last known intensity.

        Args:
            current_time: Current simulation time in seconds.

        Returns:
            Grid carbon intensity in gCO2e/kWh.
        """
        current_time = float(current_time)
        idx = int(np.searchsorted(self.timestamps, current_time, side="right")) - 1
        idx = max(0, min(idx, len(self.intensities) - 1))
        return float(self.intensities[idx])

    def get_forecast(
        self, current_time: float, horizon_seconds: float
    ) -> list[tuple[float, float]]:
        """Return sequence of (timestamp, carbon_intensity) within the specified lookahead horizon.

        Args:
            current_time: Current simulation time in seconds.
            horizon_seconds: Lookahead duration in seconds (>= 0).

        Returns:
            List of (timestamp, intensity) tuples covering [current_time, current_time + horizon_seconds].

        Raises:
            ValueError: If horizon_seconds is negative.
        """
        current_time = float(current_time)
        horizon_seconds = float(horizon_seconds)
        if horizon_seconds < 0.0:
            raise ValueError(f"horizon_seconds must be non-negative (>= 0), got {horizon_seconds}")

        t_end = current_time + horizon_seconds
        start_idx = max(0, int(np.searchsorted(self.timestamps, current_time, side="right")) - 1)
        end_idx = min(
            len(self.timestamps),
            max(start_idx + 1, int(np.searchsorted(self.timestamps, t_end, side="right"))),
        )

        forecast: list[tuple[float, float]] = []
        for i in range(start_idx, end_idx):
            forecast.append((float(self.timestamps[i]), float(self.intensities[i])))
        return forecast

    def get_next_change_time(self, current_time: float) -> float | None:
        """Return the next simulation timestamp at which the carbon intensity signal changes.

        Args:
            current_time: Current simulation time in seconds.

        Returns:
            Next update timestamp in seconds, or None if current_time is at or past the final timestamp.
        """
        current_time = float(current_time)
        idx = int(np.searchsorted(self.timestamps, current_time, side="right"))
        if idx < len(self.timestamps):
            return float(self.timestamps[idx])
        return None

    def mean_intensity(self) -> float:
        """Compute arithmetic mean of the recorded carbon intensity trace."""
        return float(np.mean(self.intensities))

    def min_intensity(self) -> float:
        """Find minimum carbon intensity in the trace."""
        return float(np.min(self.intensities))

    def max_intensity(self) -> float:
        """Find maximum carbon intensity in the trace."""
        return float(np.max(self.intensities))

    def __len__(self) -> int:
        return len(self.timestamps)
