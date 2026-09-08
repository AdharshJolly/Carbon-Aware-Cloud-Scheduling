"""Headless matplotlib visualizations for scheduling policy comparison.

All plots are generated programmatically from machine-readable results.
Plots are saved to disk; no manual editing of result values is permitted.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from carbon_aware_scheduling.evaluation.engine import PolicyMetrics
    from carbon_aware_scheduling.simulation.engine import SimulationResult


def _get_matplotlib():
    """Import matplotlib with Agg backend to ensure headless operation."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return matplotlib, plt


def plot_carbon_intensity_timeline(
    result: SimulationResult,
    output_dir: Path,
    filename: str = "carbon_intensity_timeline.png",
) -> Path:
    """Plot carbon intensity over simulation time from telemetry."""
    matplotlib, plt = _get_matplotlib()
    fig, ax = plt.subplots(figsize=(12, 4))
    if result.telemetry:
        times_h = [r.sim_time / 3600.0 for r in result.telemetry]
        ci_vals = [r.carbon_intensity_gco2_kwh for r in result.telemetry]
        ax.plot(times_h, ci_vals, color="#2196F3", linewidth=1.5, label="Carbon Intensity")
        ax.fill_between(times_h, ci_vals, alpha=0.15, color="#2196F3")
    ax.set_xlabel("Simulation Time (hours)")
    ax.set_ylabel("Carbon Intensity (gCO2e/kWh)")
    ax.set_title("Grid Carbon Intensity Over Simulation Period (Synthetic Data)")
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    out_path = output_dir / filename
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_carbon_comparison(
    fcfs_metrics: PolicyMetrics,
    threshold_metrics: PolicyMetrics,
    output_dir: Path,
    filename: str = "carbon_comparison.png",
) -> Path:
    """Bar chart comparing total carbon emissions: FCFS vs Threshold."""
    matplotlib, plt = _get_matplotlib()
    fig, ax = plt.subplots(figsize=(8, 5))
    policies = [fcfs_metrics.policy_name, threshold_metrics.policy_name]
    carbons = [fcfs_metrics.total_carbon_gco2, threshold_metrics.total_carbon_gco2]
    colors = ["#F44336", "#4CAF50"]
    bars = ax.bar(policies, carbons, color=colors, width=0.5, edgecolor="white")
    for bar, val in zip(bars, carbons, strict=True):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + max(carbons) * 0.01,
            f"{val:.1f} gCO2e",
            ha="center",
            va="bottom",
            fontsize=10,
            fontweight="bold",
        )
    savings_pct = threshold_metrics.carbon_savings_pct
    ax.set_title(f"Total Carbon Emissions by Policy\n(Threshold saves {savings_pct:.1f}% vs FCFS)")
    ax.set_ylabel("Total Carbon Emissions (gCO2e)")
    ax.grid(True, axis="y", alpha=0.3)
    plt.tight_layout()
    out_path = output_dir / filename
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_sla_comparison(
    fcfs_metrics: PolicyMetrics,
    threshold_metrics: PolicyMetrics,
    output_dir: Path,
    filename: str = "sla_comparison.png",
) -> Path:
    """Bar chart comparing SLA violation rates."""
    matplotlib, plt = _get_matplotlib()
    fig, ax = plt.subplots(figsize=(8, 5))
    policies = [fcfs_metrics.policy_name, threshold_metrics.policy_name]
    violations = [fcfs_metrics.sla_violation_rate_pct, threshold_metrics.sla_violation_rate_pct]
    colors = ["#2196F3", "#FF9800"]
    bars = ax.bar(policies, violations, color=colors, width=0.5, edgecolor="white")
    for bar, val in zip(bars, violations, strict=True):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.5,
            f"{val:.1f}%",
            ha="center",
            va="bottom",
            fontsize=10,
            fontweight="bold",
        )
    ax.set_title("SLA Violation Rate by Policy")
    ax.set_ylabel("SLA Violation Rate (%)")
    ax.set_ylim(0, max(max(violations) * 1.3, 5))
    ax.grid(True, axis="y", alpha=0.3)
    plt.tight_layout()
    out_path = output_dir / filename
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_delay_comparison(
    fcfs_metrics: PolicyMetrics,
    threshold_metrics: PolicyMetrics,
    output_dir: Path,
    filename: str = "delay_comparison.png",
) -> Path:
    """Bar chart comparing average wait times."""
    matplotlib, plt = _get_matplotlib()
    fig, ax = plt.subplots(figsize=(8, 5))
    policies = [fcfs_metrics.policy_name, threshold_metrics.policy_name]
    waits_min = [
        fcfs_metrics.avg_wait_time_seconds / 60.0,
        threshold_metrics.avg_wait_time_seconds / 60.0,
    ]
    colors = ["#9C27B0", "#00BCD4"]
    bars = ax.bar(policies, waits_min, color=colors, width=0.5, edgecolor="white")
    for bar, val in zip(bars, waits_min, strict=True):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + max(waits_min) * 0.01,
            f"{val:.1f} min",
            ha="center",
            va="bottom",
            fontsize=10,
            fontweight="bold",
        )
    ax.set_title("Average Task Wait Time by Policy")
    ax.set_ylabel("Average Wait Time (minutes)")
    ax.grid(True, axis="y", alpha=0.3)
    plt.tight_layout()
    out_path = output_dir / filename
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_carbon_sla_tradeoff(
    fcfs_metrics: PolicyMetrics,
    threshold_metrics: PolicyMetrics,
    output_dir: Path,
    filename: str = "carbon_sla_tradeoff.png",
) -> Path:
    """Scatter plot of carbon emissions vs SLA violation rate (trade-off space)."""
    matplotlib, plt = _get_matplotlib()
    fig, ax = plt.subplots(figsize=(8, 6))
    for metrics, color, marker in [
        (fcfs_metrics, "#F44336", "o"),
        (threshold_metrics, "#4CAF50", "s"),
    ]:
        ax.scatter(
            metrics.sla_violation_rate_pct,
            metrics.total_carbon_gco2,
            c=color,
            s=200,
            marker=marker,
            label=metrics.policy_name,
            zorder=5,
        )
        ax.annotate(
            metrics.policy_name,
            (metrics.sla_violation_rate_pct, metrics.total_carbon_gco2),
            textcoords="offset points",
            xytext=(10, 5),
            fontsize=10,
        )
    ax.set_xlabel("SLA Violation Rate (%)")
    ax.set_ylabel("Total Carbon Emissions (gCO2e)")
    ax.set_title("Carbon vs SLA Trade-off Space")
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    out_path = output_dir / filename
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path


def generate_all_plots(
    fcfs_result: SimulationResult,
    threshold_result: SimulationResult,
    fcfs_metrics: PolicyMetrics,
    threshold_metrics: PolicyMetrics,
    output_dir: Path,
) -> list[Path]:
    """Generate all standard comparison plots and return list of output paths."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    plots_dir = output_dir / "plots"
    plots_dir.mkdir(exist_ok=True)

    generated: list[Path] = []
    generated.append(plot_carbon_intensity_timeline(fcfs_result, plots_dir))
    generated.append(plot_carbon_comparison(fcfs_metrics, threshold_metrics, plots_dir))
    generated.append(plot_sla_comparison(fcfs_metrics, threshold_metrics, plots_dir))
    generated.append(plot_delay_comparison(fcfs_metrics, threshold_metrics, plots_dir))
    generated.append(plot_carbon_sla_tradeoff(fcfs_metrics, threshold_metrics, plots_dir))
    return generated
