# Carbon-Aware Cloud Scheduling

<div align="center">

Trace-driven SimPy simulation platform for measuring how much carbon, cost, and SLA risk you trade when cloud jobs are scheduled around grid carbon intensity.

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![SimPy](https://img.shields.io/badge/SimPy-4.1-green)](https://simpy.readthedocs.io/)
[![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)](pyproject.toml)
[![Tests](https://img.shields.io/badge/Tests-244%20passing-brightgreen)](tests)
[![Lint](https://img.shields.io/badge/Lint-ruff-261230)](pyproject.toml)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Status](https://img.shields.io/badge/Status-Active-blue)](AGENTS.md)

</div>

---

## Table of Contents

- [Overview](#overview)
- [Platform Snapshot](#platform-snapshot)
- [Visual Architecture](#visual-architecture)
- [How It Works](#how-it-works)
- [Key Findings](#key-findings)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Quick Start](#quick-start)
- [Usage](#usage)
- [Web UI](#web-ui)
- [Project Layout](#project-layout)
- [Testing](#testing)
- [Write-up](#write-up-what-carbon-aware-scheduling-achieves-here)
- [Assumptions and Limitations](#assumptions-and-limitations)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [Acknowledgements](#acknowledgements)
- [License](#license)

## Overview

Cloud jobs often have slack: a batch job due in 24 hours does not need to run right now. The carbon intensity of the electricity grid changes hour to hour and region to region, so *when* and *where* a job runs changes its emissions.

This project simulates a datacenter, replays workloads under different scheduling policies, and charges every joule against the real grid carbon-intensity signal at that moment. It reports the carbon saved and what that costs in delay and missed deadlines.

It is built for rigorous, reproducible research: every run is driven by a YAML config and a fixed random seed.

## Platform Snapshot

| Area | What You Get |
| --- | --- |
| Policies | FCFS baseline, Threshold with deadline override, ForecastMin, lowest-carbon region |
| Accounting | Exact energy and carbon accrual between events, idle and dynamic split, per-region |
| Data | NESO (GB) live and cached, key-less FR and DK adapters, Azure VM trace pipeline |
| Forecasts | Perfect, persistence, diurnal, and noisy forecasters |
| Bounds | Offline lower bound on dynamic carbon, so savings can be read against a ceiling |
| Power | Linear power model, optional node sleep for idle machines |
| Advisor | Replay a usage export under each policy and report estimated savings |
| Outputs | `metrics.csv`, `job_results.csv`, `scheduler_log.csv`, `carbon_timeseries.csv`, plots |

## Visual Architecture

```mermaid
flowchart LR
    W[Workload: synthetic or Azure trace] --> S[Scheduler policy]
    C[Carbon signal: NESO / FR / DK] --> S
    F[Forecaster] --> S
    S --> SIM[SimPy simulator]
    SIM --> E[Energy model]
    E --> CM[Carbon model]
    C --> CM
    CM --> EV[Evaluation engine]
    EV --> R[Metrics, CSVs, plots]
```

## How It Works

1. **Ingest.** Workload tasks (vCPU, memory, arrival, duration, deadline) and a half-hourly carbon-intensity trace are loaded and aligned in time.
2. **Schedule.** A policy decides, at each event, whether to start a queued task now, defer it, or force it to run because its deadline is close.
3. **Simulate.** SimPy advances the cluster state. Energy is accrued exactly between events, split wherever the carbon signal changes.
4. **Account.** Power follows `P(u) = P_idle + (P_max - P_idle) * u`. Energy is `kWh = W * s / 3,600,000`. Carbon is `kWh * CI` for each interval, using the node's own region trace.
5. **Evaluate.** Carbon savings, SLA violation rate, delay, makespan, and energy are computed against the FCFS baseline and the offline bound.

### Scheduling policies

| Policy | Behavior |
| --- | --- |
| `FCFSScheduler` | Carbon-agnostic baseline. Runs tasks as soon as capacity allows. |
| `ThresholdScheduler` | Defers delay-tolerant tasks while carbon intensity is above a limit. `FORCE_RUN` overrides when slack runs out. Can look ahead using a forecast. |
| `ForecastMinScheduler` | Starts each task at the forecast carbon minimum inside its slack window. |
| `LowestCarbonRegionScheduler` | Places each task on the node whose region has the lowest current carbon intensity. Never delays tasks. |

## Key Findings

| Setup (synthetic workload) | Carbon change vs the FCFS baseline of that run (always-on nodes, GB only) |
| --- | --- |
| Threshold, 24 h demo | 1.3% less carbon |
| Node sleep, 24 h demo | 59.9% less carbon |
| Node sleep, 2 weeks of real GB data | 81.7% less carbon |
| Lowest-carbon region (GB/FR/DK1), dynamic carbon | 72.7% less |
| Lowest-carbon region, total carbon incl. extra idle nodes | 18.3% less |

Measured with this platform on the 2026-11-01 to 2026-11-14 NESO data. Numbers are reproduced by the scripts under [Usage](#usage).

- **Always-on idle power dominates.** About 91% of carbon comes from idle machines, so scheduling alone saves little (1.3% on the corrected demo).
- **Sleeping idle nodes pays most.** It saves about 60% on the 24 h demo and 81.7% on the two-week real-data run.
- **Time shifting needs slack.** Savings appear only when jobs can wait hours to a day.
- **Where beats when.** Mean carbon intensity over the period was GB 191.6, DK1 101.5, FR 51.9 gCO2e/kWh. Routing to the lowest-carbon region cut dynamic carbon by 72.7% and total carbon by 18.3%, with 0% SLA violations.

An earlier demo figure of 18.24% savings came from an accounting artifact and was corrected. See [AGENTS.md](AGENTS.md).

## Features

- Policy-independent core: every scheduler implements `BaseScheduler`
- Exact, event-split energy and carbon accounting with per-region traces
- Offline optimal lower bound on dynamic carbon
- Forecast injection for uncertainty studies
- Optional node sleep model (assumed 600 s timeout, 120 s wake, 10 W sleep)
- Advisor mode using Cloud Carbon Footprint per-vCPU coefficients
- YAML-driven, seeded, deterministic runs validated with Pydantic v2
- Headless matplotlib plots and CSV artifacts for every run

## Tech Stack

| Layer | Tools |
| --- | --- |
| Simulation | SimPy |
| Data | pandas, NumPy, PyArrow (Parquet) |
| Validation | Pydantic v2, PyYAML |
| Plots | matplotlib (headless) |
| Quality | pytest, pytest-cov, ruff |
| Tooling | uv, hatchling |
| Optional UI | Next.js 16, React 19, Tailwind 4, recharts (`dashboard/`); FastAPI (`src/carbon_aware_scheduling/api/`) |

## Quick Start

### Prerequisites

- Python 3.11+
- [uv](https://github.com/astral-sh/uv)
- Git

### 1) Clone

```bash
git clone https://github.com/AdharshJolly/Carbon-Aware-Cloud-Scheduling.git
cd Carbon-Aware-Cloud-Scheduling
```

### 2) Install

```bash
uv venv .venv --python 3.11
uv pip install -e ".[dev,analysis]"
```

Activate the environment if you want to call tools directly: `.venv\Scripts\Activate.ps1` on Windows PowerShell, `source .venv/bin/activate` on Linux and macOS.

### 3) Run the demo

```bash
uv run carbon-sim --config configs/default.yaml
```

Results are written to `results/<experiment_name>/`.

### 4) Verify

```bash
uv run pytest
```

Want a UI instead? See [Web UI](#web-ui).

## Usage

### Run a simulation

```bash
uv run carbon-sim --config configs/default.yaml        # synthetic workload
uv run carbon-sim --config configs/neso_live_demo.yaml # live NESO data
uv run carbon-sim --config configs/forecast_min_demo.yaml # ForecastMin vs FCFS
```

Each run writes:

| File | Contents |
| --- | --- |
| `metrics.csv` | Carbon, energy, SLA violations, delay, savings |
| `job_results.csv` | Per-task scheduling and completion records |
| `scheduler_log.csv` | Every scheduling decision, including deferral and force-run reasons |
| `carbon_timeseries.csv` | Sampled power, energy, and emissions |
| `plots/` | Carbon timelines and policy comparison charts |

The CLI compares FCFS against one carbon-aware policy, chosen by `scheduler.policy` in the YAML: `threshold` (default) or `forecast_min`. ForecastMin reuses the `scheduler.threshold` block for `max_deferral_hours` and `urgency_slack_threshold_seconds`. The legacy value `fcfs` still selects `threshold`; unknown names raise an error. With node sleep enabled, set `scheduler.threshold.wake_aware: true` to prefer already-awake nodes and reserve the wake delay inside the urgency margin (off by default).

### Fetch carbon data

```bash
uv run python scripts/fetch_neso_carbon.py --start 2026-11-01 --end 2026-11-14 --output data/processed/neso_carbon.parquet
uv run python scripts/fetch_grid_carbon.py --zone FR --start 2026-11-01 --end 2026-11-14 --output data/processed/fr_carbon.parquet
```

Zones available without an API key: GB, FR, DK1, DK2. Cloud regions map to grid zones in `data/mappings/cloud_region_to_zone.csv`, which is an explicit grid-average assumption.

### Run the experiments

```bash
uv run python scripts/optimality_gap.py --config configs/default.yaml
uv run python scripts/forecast_sweep.py --config configs/neso_2week.yaml
uv run python scripts/slack_sweep.py --config configs/neso_2week.yaml
uv run python scripts/consolidation_compare.py --config configs/neso_2week.yaml
uv run python scripts/spatial_compare.py --config configs/neso_2week.yaml
```

### Advisor mode

Replay a usage export under each policy and estimate the carbon you could save.

```bash
uv run python scripts/make_sample_usage.py --output data/synthetic/sample_usage.csv
uv run python scripts/advise.py --usage data/synthetic/sample_usage.csv --provider aws --zone GB --carbon-file data/processed/neso_carbon.parquet
```

Required CSV columns: `job_id`, `start_utc`, `vcpus`, and `duration_hours` or `end_utc`. Optional: `memory_gb`, `flex_hours`. A usage export has no deadlines, so `flex_hours` is your input and the savings are estimates for that assumption. Power uses [Cloud Carbon Footprint](https://www.cloudcarbonfootprint.org/docs/methodology/) per-vCPU coefficients (AWS, GCP, Azure). PUE defaults to 1.0 and is set with `--pue`. The bundled sample file is synthetic.

### Kubernetes carbon gate (local `kind` prototype)

A controller holds suspended Jobs while the grid is dirty and releases them when it is clean, using the same Threshold and ForecastMin rules as the simulator.

```bash
kind create cluster --name carbon-gate
kubectl --context kind-carbon-gate apply -f configs/k8s/demo-jobs.yaml
uv run python scripts/k8s_gate.py --carbon-file data/processed/neso_carbon.parquet --context kind-carbon-gate --speedup 3600 --interval 1 --start 2026-11-01T15:00:00 --hours 24
```

Jobs opt in with the label `carbon-gate/managed=true`, start with `spec.suspend: true`, and carry `carbon-gate/flex-seconds` and `carbon-gate/duration-seconds` annotations. The gate replays a cached trace, so it needs no live signal. See [AGENTS.md](AGENTS.md) for limits.

## Web UI

`dashboard/` (Next.js) is a UI over a FastAPI backend in `src/carbon_aware_scheduling/api/`. The landing page (`/`) has a draggable 3D globe (`cobe`) with the real GB, FR and DK1 carbon-intensity series (`/api/regions`), headline findings computed by the engine (`/api/findings`, first call takes a few seconds), guided demos and audience sections. The **Live Simulator** (`/simulator`) tab posts to `/api/run`, which runs the real SimPy engine (FCFS vs Threshold or ForecastMin, optional node sleep and wake-aware placement) on a synthetic 24 h workload or on 2 weeks of real NESO GB data. The **Real Telemetry** tab shows the last `carbon-sim` run from `results/default/`. Every number comes from the Python engine.

```powershell
uv pip install -e ".[api]"
uv run uvicorn carbon_aware_scheduling.api.main:app --port 8000   # terminal 1
cd dashboard; npm install; npm run dev                            # terminal 2, open http://localhost:3000
```

The API allows CORS only from `localhost:3000`, `127.0.0.1:3000` and `localhost:3100`. Set `NEXT_PUBLIC_API_URL` if the API is not on port 8000. The `gb-2week` preset needs `data/processed/neso_carbon.parquet` (see `scripts/fetch_neso_carbon.py`).

## Project Layout

```text
.
|-- configs/                  # YAML run configurations
|-- data/
|   |-- mappings/             # Cloud region to grid zone table (tracked)
|   |-- synthetic/            # Small deterministic demo data (tracked)
|   |-- raw/, processed/      # External traces and caches (gitignored)
|-- dashboard/                # Next.js UI (landing page, Live Simulator, Real Telemetry)
|-- scripts/                  # Experiments, fetchers, advisor CLI
|-- src/carbon_aware_scheduling/
|   |-- advisor/              # Usage replay and CCF coefficients
|   |-- api/                  # FastAPI backend for the UI
|   |-- data/                 # Ingestion, adapters, synthetic generation
|   |-- energy/               # Power and carbon integration
|   |-- evaluation/           # Metrics, optimal bound, plots
|   |-- k8s/                  # Carbon-gate decision logic and kubectl controller
|   |-- models/               # Task, Node, Cluster, CarbonTrace
|   |-- scheduler/            # FCFS, Threshold, ForecastMin, spatial
|   |-- simulation/           # SimPy engine and telemetry
|   `-- utils/                # Config and logging
|-- tests/                    # unit, integration, regression
|-- AGENTS.md                 # Project rulebook
`-- pyproject.toml
```

## Testing

```bash
uv run pytest                                              # full suite
uv run pytest tests/unit                                   # fast unit tests
uv run pytest --cov=carbon_aware_scheduling --cov-report=term-missing
uv run ruff check .
uv run ruff format --check .
```

CI runs `ruff check`, `ruff format --check` and `pytest` on every push to `development` or `main` and on pull requests to `main` (`.github/workflows/ci.yml`). It has not run yet; the first push shows whether it passes.

A `Dockerfile` runs the default demo (`docker build -t carbon-aware-scheduling:0.2.0 .`, then `docker run --rm -v "$PWD/results:/app/results" carbon-aware-scheduling:0.2.0`). The build was not verified: it failed here on a TLS-intercepting network (pip certificate error), not on the Dockerfile itself.

The suite has three tiers: unit tests for formulas and schedulers, integration tests from config to metrics, and regression tests for invariants (energy and emissions are never negative, and completion >= start >= arrival). The multi-region and advisor tests check hand-computed results.

## Real Azure trace run

Input: `vmtable.csv.gz` from the Azure Public Dataset V2, saved as `data/raw/azure_vm_traces/trace_data_vmtable_vmtable.csv.gz` (headerless CSV, 2,695,548 VMs). Core and memory columns are buckets; the top buckets (">24" cores, ">64" GB) are read as their lower bounds.

```powershell
uv run python scripts/process_azure_traces.py --max-tasks 1000 --window-days 6 --unknown-delay-tolerant no
uv run carbon-sim --config configs/azure_2week.yaml
```

`--window-days 6` keeps arrivals early enough that the longest VM (7 days) still ends inside the 14-day NESO horizon; a longer window truncates tasks and fakes savings. The cluster (48 nodes x 32 vCPU x 256 GB) is sized from the measured peak of the sample (1,126 vCPU, 3,508 GB). Real NESO data, 2026-11-01 to 2026-11-14, node sleep on:

| Unknown-category VMs | Deferrable VMs | FCFS (g) | Threshold (g) | ForecastMin (g) | SLA violations |
|---|---|---|---|---|---|
| not deferrable | 219 | 477,100 | 471,856 (1.1%) | 471,849 (1.1%) | 0% |
| deferrable | 899 | 477,100 | 476,028 (0.2%) | 473,070 (0.8%) | 0% |

All 1,000 VMs completed in every run. Caveats: 1,000 VMs sampled from 1,332,740 created in the window; 91% of VMs are category "Unknown"; deadlines are SYNTHETIC (0.5 to 6 h slack); the GB mapping is an assumption. With that little slack and a large always-on cluster, shifting moves the total by about 1% or less.

### Replicated sweep with confidence intervals

```powershell
uv run python scripts/replicated_sweep.py --config configs/azure_2week.yaml --replicates 10 --slack-max-hours 6 24
```

Each replicate draws a new 1,000-VM sample (and new SYNTHETIC deadlines) from the real trace, with arrivals in the first 5 days, and runs FCFS, Threshold and ForecastMin on identical tasks against real NESO data. Total-carbon savings vs FCFS, mean and Student-t 95% CI over 10 seeds (all 40 replicates completed every task, 0% SLA violations):

| Unknown VMs deferrable | Max slack | Threshold saving | ForecastMin saving |
|---|---|---|---|
| no (about 232 deferrable VMs) | 6 h | 0.13% [-0.50, 0.75] | 0.10% [-0.54, 0.74] |
| no | 24 h | 0.24% [-0.42, 0.90] | 0.30% [-0.37, 0.96] |
| yes (about 886 deferrable VMs) | 6 h | 0.31% [-0.25, 0.87] | -0.16% [-0.76, 0.45] |
| yes | 24 h | 0.43% [-0.26, 1.12] | 0.08% [-0.62, 0.79] |

Every interval includes zero. On this setup (large always-on cluster, node sleep, GB grid) neither policy shows a saving distinguishable from none, and individual seeds range from about -1.0% to +2.0%. The 1.1% single-seed figure above is within that spread and should not be cited as a result. Per-replicate numbers are in `results/replicated_sweep/runs.csv` (gitignored; regenerate with the command above).

## Write-up: what carbon-aware scheduling achieves here

### Question

How much carbon does time-shifting (Threshold, ForecastMin) and spatial shifting save in a cloud cluster, compared with a carbon-agnostic FCFS baseline, once idle power is accounted for exactly?

### Method

- **Engine.** SimPy discrete-event simulation. Energy is integrated exactly between events and split at carbon-intensity changes: idle energy is charged at cluster level, dynamic energy to tasks by vCPU share. Power is linear in utilization, P(u) = P_idle + (P_max - P_idle) u. Per-region carbon traces are supported.
- **Data.** Real NESO Great Britain carbon intensity, 2026-11-01 to 2026-11-14 (mean 191.6 gCO2e/kWh, range 84 to 279). FR and DK1 grids from key-less public APIs. Workloads are synthetic (400 tasks) or a sample of the Azure Public Dataset V2 VM trace.
- **Policies.** FCFS; Threshold (start when intensity is below a limit, with a deadline override); ForecastMin (start in the lowest forecast window inside the slack); lowest-carbon region. Forecasts are perfect (oracle), diurnal or noisy.
- **Reference.** An exact offline lower bound on dynamic carbon (perfect knowledge, capacity ignored).
- **Replication.** For the Azure runs, 10 seeds, each with a fresh 1,000-VM sample and fresh synthetic deadlines. Savings are paired per seed; intervals are Student-t 95%.

### Results

1. **Accounting matters.** An earlier version charged each task its whole node's power. That produced an 18.24% "saving" on the demo that was an artifact. With exact accounting the same demo gives 1.3% (FCFS 2342.0 g, Threshold 2310.7 g, identical energy).
2. **Idle power dominates.** On the demo about 91% of carbon is idle machines, so the shiftable part is small. Threshold realises 71% of the shiftable dynamic saving (14.1% of 19.9% possible), which is about 1.3% of the total.
3. **Sleeping idle nodes is the large lever.** Demo: FCFS 2342 g, sleep 938 g (-59.9%), sleep plus Threshold 920 g. Two weeks of real GB data: 79.8 kg always-on, 14.6 kg with sleep (-81.7%). Carbon-aware timing adds almost nothing on top (14.58 kg).
4. **Time shifting needs slack, and a good forecast.** On the 14-day real-data run the offline bound grows with slack (4.7% at 6 h, 20.3% at 72 h of dynamic carbon). ForecastMin with a perfect forecast reaches 12.2% at 72 h (about 60% of the bound) and roughly doubles Threshold; with a diurnal forecast it reaches 5.4%. All values are dynamic carbon only.
5. **Where beats when.** Mean intensity was GB 191.6, DK1 101.5, FR 51.9. Routing to the lowest-carbon region cut dynamic carbon by 72.7%, but total carbon only by 18.3%, because each extra region's sleeping nodes draw idle power (assumed 10 W).
6. **Real Azure sample: no detectable saving.** Over 10 seeds, 48 nodes, sleep on, 0% SLA violations, every 95% interval for total-carbon savings includes zero (Threshold 0.13% to 0.43%, ForecastMin -0.16% to 0.30% across the four settings; full table in [Replicated sweep](#replicated-sweep-with-confidence-intervals)). A single-seed run had shown 1.1%; replication shows that was noise.

### Discussion

GB intensity varies by about 70 gCO2e/kWh within a day, which is small next to the cost of keeping machines powered. Where capacity can be switched off, infrastructure power management beats timing by a wide margin. Timing helps only when jobs can wait hours to days and the forecast is good; with the 0.5 to 6 h synthetic slack used for the Azure sample, the effect is below the seed-to-seed spread (about 0.6 points half-width at 10 seeds). Spatial shifting has the largest gross effect, but it pays in total only if the extra regions' idle cost is low or the capacity already exists.

### Threats to validity

- **Synthetic deadlines.** The Azure trace has no deadlines; slack is a documented synthetic distribution. Results scale with that assumption.
- **Region mapping.** The trace has no region; mapping to the GB grid is an assumption.
- **Category "Unknown".** 91% of VMs are unlabelled. Treating them as deferrable or not changes the number of deferrable VMs from about 232 to 886, so both settings are reported.
- **Sampling.** 1,000 VMs per replicate from 1,332,740; core and memory top buckets (">24", ">64") are read as lower bounds.
- **Modelled power.** Linear power curves and node-sleep parameters (600 s timeout, 120 s wake, 10 W) are assumptions, not measurements.
- **Grid data.** Carbon methodologies differ per source, so cross-grid gaps are indicative. Two weeks in one season is a short horizon. There is no data-transfer, latency or data-residency model.
- **Cluster sizing.** The cluster is sized from the measured peak of the sample; an undersized cluster truncates tasks and produces fake savings, so every replicate is checked for full completion.

### Reproduce

Commands are in [Usage](#usage), [Real Azure trace run](#real-azure-trace-run) and [Replicated sweep](#replicated-sweep-with-confidence-intervals). Every number above is produced by the Python engine.

## Assumptions and Limitations

- **Power is modeled, not measured.** Server power comes from a linear utilization model. Advisor mode uses Cloud Carbon Footprint coefficients, not wattmeter readings.
- **Region mapping is an assumption.** The Azure VM trace v2 has no datacenter region, so tasks are mapped to a grid zone by assumption. The Azure pipeline has been run on the real trace (see "Real Azure trace run" below), with the GB mapping as an assumption.
- **Deadlines are synthetic.** Azure traces carry no SLA deadlines. Synthetic deadlines follow documented distributions and are tagged as synthetic.
- **Node sleep parameters are assumptions.** The timeout, wake time, and sleep power are not measured. Wake-aware placement is optional (`scheduler.threshold.wake_aware`) and changes results only slightly.
- **Carbon intensity is a grid average.** It is not marginal emissions.
- **Scope.** Resources are vCPU and memory only. Network and storage I/O are abstracted. Workloads are batch, deferrable, and non-preemptible.
- **Deferral metric.** `deferral_count` counts a task once per deferral episode (fixed; it used to increment on every re-evaluation, e.g. 6.07 vs 0.47 average on the forecast_min demo).

## Roadmap

Current state and history live in [AGENTS.md](AGENTS.md).

- [x] Core simulator, FCFS and Threshold schedulers, evaluation, plots
- [x] Real data pipeline (NESO, FR, DK, Azure ingestion code)
- [x] Exact accounting, forecasts, optimal bound, node sleep
- [x] Multi-region engine and lowest-carbon-region scheduler
- [x] Advisor mode
- [x] `policy: forecast_min` option in the CLI and YAML config
- [x] Wake-aware scheduling (optional, small effect)
- [x] FastAPI backend and Live Simulator UI on the real engine
- [x] Landing page with interactive globe, scroll animations and guided demos
- [x] Reproducible sweep with confidence intervals (Azure sample replicates)
- [x] Write-up, CI workflow (`.github/workflows/ci.yml`), Dockerfile (build not yet verified)
- [ ] Tagged release `v0.2.0`
- [x] Run the Azure trace pipeline on the real dataset (1,000-VM sample)
- [x] Local Kubernetes carbon-gate prototype (kind, trace replay)

## Contributing

Read [AGENTS.md](AGENTS.md) first. Key rules: domain logic lives in `src/carbon_aware_scheduling/`, all signatures are type-annotated, line length is 100, and `ruff check` and `ruff format --check` must pass on changed files. Never fabricate data, and tag synthetic data as synthetic.

## Acknowledgements

This project builds on the work of others. Thank you to:

| Source | Used for | Terms |
|---|---|---|
| [Carbon Intensity API](https://carbonintensity.org.uk/) (NESO, with partners) | Great Britain half-hourly carbon intensity and forecasts | CC BY 4.0, per the [project site](https://carbonintensity.org.uk/) |
| [Energi Data Service](https://www.energidataservice.dk/) (Energinet) | Denmark CO2 emissions data | CC BY 4.0, per its [support page](https://energidataservice.dk/support-service). Suggested credit: "Source: Energinet (www.energidataservice.dk)" |
| [eco2mix national real-time](https://odre.opendatasoft.com/explore/dataset/eco2mix-national-tr/) (RTE, via Open Data Réseaux Énergies) | France carbon intensity | See the dataset page for its terms |
| [Azure Public Dataset](https://github.com/Azure/AzurePublicDataset) (Microsoft) | VM workload traces (v2) | See the repository for its license and citation requirements |
| [Cloud Carbon Footprint](https://www.cloudcarbonfootprint.org/docs/methodology/) (Thoughtworks) | Per-vCPU power coefficients in advisor mode | Open-source methodology, see the docs |
| [SimPy](https://simpy.readthedocs.io/) | Discrete-event simulation engine | MIT |
| [kind](https://kind.sigs.k8s.io/) and [Kubernetes](https://kubernetes.io/) | Local carbon-gate prototype | Apache 2.0 |

The MIT license below covers only the code and documentation in this repository. Third-party datasets and tools keep their own licenses and terms, and any data you download remains subject to them. Check each source before redistributing its data.

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 AdharshJolly.
