# Carbon-Aware Cloud Resource Scheduling Platform

A reproducible, trace-driven simulation platform using SimPy to evaluate carbon-aware scheduling policies against carbon-agnostic baselines in cloud datacenters.

## Quick Start Guide

### 1. Prerequisites
- Python 3.11+
- [uv](https://github.com/astral-sh/uv) (Extremely fast Python package installer and resolver)
- Git

### 2. Environment Setup
Clone the repository and create an isolated virtual environment using `uv`:
```bash
git clone <repo-url>
cd Carbon-Aware-Cloud-Scheduling
uv venv .venv --python 3.11
```

### 3. Installation
Activate the virtual environment and install the package with all dependencies:
```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1

# Linux/macOS
# source .venv/bin/activate

uv pip install -e ".[dev,analysis]"
uv lock
```

### 4. Running Tests
The project features a comprehensive test suite (Unit and E2E) to verify invariant conditions and simulation correctness.
```bash
uv run pytest -v
```

### 5. Running the Demo
Execute the complete end-to-end simulation pipeline using the default synthetic data configuration:
```bash
uv run carbon-sim --config configs/default.yaml
```

To run with real data (e.g. NESO live API):
```bash
uv run carbon-sim --config configs/neso_live_demo.yaml
```

### 6. Where Results are Stored
Output artifacts are saved in the configured `results/` subdirectory (e.g., `results/demo/`). A run generates:
- `metrics.csv`: Aggregate totals (emissions, SLA violations, savings).
- `job_results.csv`: Task-level lifecycle records.
- `scheduler_log.csv`: Audit log of all scheduling decisions (deferrals, force runs).
- `carbon_timeseries.csv`: Sampled simulation telemetry.
- `plots/`: Exported Matplotlib visual comparisons (carbon over time, SLA trade-offs).

---

## Architecture and Modeling

### 7. FCFS (Baseline Scheduler)
The `FCFSScheduler` serves as the carbon-agnostic baseline. It sorts arriving tasks by priority and arrival time, dispatching them to available resources as fast as possible without considering grid carbon intensity.

### 8. Threshold Scheduler
The `ThresholdScheduler` is the carbon-aware policy. It evaluates delay-tolerant tasks and defers their execution if the current grid carbon intensity exceeds a configured threshold ($\text{gCO}_2\text{e}/\text{kWh}$).
- **Force Run Mechanism**: If a task's deadline approaches (its "slack" falls below a safety margin), the scheduler will override the carbon threshold and execute the task immediately, ensuring SLA compliance.

### 9. Energy Model
Node power consumption is modeled linearly based on CPU utilization:
`P(u) = P_idle + (P_max - P_idle) * u`
Energy (kWh) is calculated by integrating power consumption over execution time. *(Note: This is an estimated proxy, not physical hardware telemetry).*

### 10. Carbon Model
Total carbon emissions ($\text{gCO}_2\text{e}$) are calculated by multiplying the consumed interval energy (kWh) with the temporally aligned grid carbon intensity ($\text{gCO}_2\text{e}/\text{kWh}$) at that simulation time step.

---

## 11. Limitations
- Workload models assume batch, delay-tolerant, and interactive jobs; complex network topology and I/O bottlenecks are currently abstracted.
- Geographic assumptions: The Azure VM v2 dataset lacks explicit geographic metadata, so tasks are currently deterministically mapped to the GB grid region for simulation purposes.
- Synthetic Deadlines: Deadlines for the Azure workload trace are synthetically generated since SLAs are not part of the original trace.

## 12. Next Project Phase
**Milestone 3 (Research Experiments Matrix)**
With the core vertical slice and data pipelines completely functional (M1 & M2), the next phase involves implementing research-grade sweeps:
- Adaptive thresholds
- Forecast uncertainty injection
- Slack distribution sweeps
- Comparative analysis against advanced RL/Heuristic schedulers
