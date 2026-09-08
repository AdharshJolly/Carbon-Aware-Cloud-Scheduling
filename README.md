# Carbon-Aware Cloud Resource Scheduling Platform

A reproducible, trace-driven simulation platform using SimPy to evaluate carbon-aware scheduling policies against carbon-agnostic baselines in cloud datacenters.

## Features
- **Discrete-Event Simulation**: Built on SimPy with deterministic execution.
- **Decoupled Architecture**: Workload -> Scheduler -> Simulator -> Energy Model -> Carbon Model -> Evaluation.
- **Carbon-Aware Scheduling**: Evaluates First-Come-First-Served (FCFS) and Threshold-based carbon-aware scheduling policies.
- **Multi-Objective Metrics**: Jointly quantifies carbon emissions ($\text{gCO}_2\text{e}$), SLA violations, execution delay, and compute costs.

## Quickstart
```bash
# Setup environment
uv venv .venv --python 3.11
source .venv/bin/activate  # On Windows: .venv\Scripts\Activate.ps1
uv pip install -e ".[dev,analysis]"

# Run tests
uv run pytest

# Check linting
uv run ruff check .
```
