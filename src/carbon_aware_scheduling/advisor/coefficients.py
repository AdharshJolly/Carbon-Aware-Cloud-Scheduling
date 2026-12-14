"""Per-vCPU power coefficients from the Cloud Carbon Footprint (CCF) methodology.

Source: https://www.cloudcarbonfootprint.org/docs/methodology/ - the provider-wide fallback
values used when the processor is unknown (AWS/Azure: averages, GCP: median). Power per vCPU
is ``min + utilization * (max - min)``. PUE is NOT applied by default (pass ``pue``); this
module does not claim provider PUE values. These are estimates, not metered power.
"""

# provider -> (min watts per vCPU at idle, max watts per vCPU at 100% utilization)
CCF_FALLBACK_WATTS: dict[str, tuple[float, float]] = {
    "aws": (0.74, 3.5),
    "gcp": (0.71, 4.26),
    "azure": (0.78, 3.76),
}


def vcpu_watts(provider: str) -> tuple[float, float]:
    """Return (min, max) watts per vCPU for ``provider`` (aws | gcp | azure)."""
    try:
        return CCF_FALLBACK_WATTS[provider.lower()]
    except KeyError:
        raise ValueError(
            f"Unknown provider {provider!r}; supported: {sorted(CCF_FALLBACK_WATTS)}"
        ) from None
