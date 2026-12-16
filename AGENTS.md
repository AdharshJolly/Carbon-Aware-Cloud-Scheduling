# AGENTS.md — Persistent Project Rulebook

> **Authoritative Project Rulebook**  
> **Project**: Carbon-Aware Cloud Resource Scheduling Platform  
> **Workspace Root**: `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling`  
> **Last Updated**: 2026-09-07 (docs consolidated into README + AGENTS)  
> 
> *Every agent must treat this document as mandatory project instructions. Whenever commands, architecture, conventions, or workflows change, update AGENTS.md. Do not create fictional commands in AGENTS.md. Only document commands that actually work in the repository.*

---

## 1. Project Purpose & Mission

The **Carbon-Aware Cloud Resource Scheduling Platform** is a research-grade simulation framework built for reproducible research. Its mission is to build a complete, working, demonstrable, and maintainable carbon-aware cloud resource scheduling platform using **SimPy**, prioritizing robust project delivery over premature research complexity, designed to eventually support rigorous academic research and publication.

The platform quantifies the trade-offs between grid carbon reduction, SLA violation rates, job scheduling delays, and operational compute/energy costs in cloud datacenters.

---

## 2. System Architecture & Component Model

The platform follows a strict four-layer, policy-independent architecture:

$$\text{Workload} \longrightarrow \text{Scheduler} \longrightarrow \text{SimPy Simulator} \longrightarrow \text{Energy Model} \longrightarrow \text{Carbon Model} \longrightarrow \text{Evaluation Engine} \longrightarrow \text{Results \& Visualizations}$$

### Layer 1: Data Ingestion & Alignment
- **Workload Traces**: Azure Public Dataset VM Traces v2 (Parquet format) and deterministic synthetic workloads.
- **Carbon Intensity Signals**: NESO Great Britain half-hourly carbon intensity ($\text{gCO}_2\text{e}/\text{kWh}$) and forecasts.
- **Temporal Aligner**: Standardizes timestamps and aligns workload arrival/duration with grid carbon intervals.

### Layer 2: Domain & Physical Models
- **Resource Hierarchy**: `CloudNode` (vCPU, Memory GB, $P_{idle}$, $P_{max}$, region) aggregated into `ClusterState`.
- **Workload Representation**: `Task` (CPU, Memory, arrival, duration, deadline, delay tolerance, priority, state lifecycle).
- **Power Model**: Linear utilization-to-power curve:
  $$P(u) = P_{idle} + (P_{max} - P_{idle}) \cdot u$$
- **Energy Integrator**: Interval energy calculation:
  $$E = \frac{P(u) \times \Delta t}{3,600,000} \quad (\text{kWh})$$
- **Carbon Emission Model**: Step-wise carbon calculation:
  $$\text{CO}_2\text{e} = E \times \text{CI}(t) \quad (\text{gCO}_2\text{e})$$

### Layer 3: Schedulers & Discrete-Event Simulator
- **Simulation Engine**: `SimPy` discrete-event core with an event-driven dispatch loop.
- **Policy-Independent Base**: Abstract `BaseScheduler` interface shared by all scheduling policies.
- **Baseline Scheduler**: First-Come, First-Served (`FCFSScheduler`) carbon-agnostic baseline.
- **Carbon-Aware Scheduler**: Threshold-based (`ThresholdScheduler`) with deadline-urgency override (`FORCE_RUN`).
- **Telemetry Monitor**: Continuous recording of node allocations, power draw, and carbon emissions.

### Layer 4: Evaluation & Reproducibility
- **Metrics Engine**: `EvaluationEngine` calculating Carbon savings %, SLA violation rate %, execution delay, makespan, and energy costs.
- **Visualization Suite**: Headless `matplotlib` generation of carbon-timeline Gantt charts, trade-off scatter plots, and policy comparison bar charts.
- **Configuration Engine**: 100% configuration-driven runs via YAML.

---

## 3. Current Project Phase & Milestones

| Milestone | Description | Status |
|---|---|---|
| **M0–M1** | Skeleton, domain models, energy/carbon engines, FCFS + Threshold, SimPy core, evaluation, CLI | **COMPLETE** |
| **M2** | Real data pipeline (Azure VM traces + NESO carbon intensity) | **COMPLETE** |
| **Upgrades** | Exact accounting, forecasts + optimal bound, node sleep, multi-region, advisor mode, kind carbon gate, ForecastMin, wake-aware | **COMPLETE** |
| **UI** | FastAPI backend (`/api/run`) driving the real engine + Next.js dashboard (Live Simulator at `/simulator`, landing page with interactive `cobe` globe at `/`; `/api/regions` and `/api/findings` serve real data; simulator deep links from demos planned) | **IN PROGRESS** |
| **Next** | Packaging (real Azure run done, see section 18) | Planned |

Details and results history: section 18.

---

## 4. Repository Structure & Conventions

```
Carbon-Aware-Cloud-Scheduling/
├── pyproject.toml                     # Build backend, dependencies, ruff & pytest config
├── uv.lock                            # Deterministic dependency lockfile
├── .python-version                    # Pinned Python version (3.11)
├── .gitignore                         # Git exclusion rules
├── .gitattributes                     # Line-ending normalization (LF)
├── README.md                          # Project overview and quickstart
├── AGENTS.md                          # This authoritative rulebook
├── configs/                           # YAML run configs (default, neso_2week, forecast_min_demo, k8s/)
├── src/
│   └── carbon_aware_scheduling/
│       ├── __init__.py                # Package root (__version__ = "0.2.0")
│       ├── cli.py                     # CLI entrypoint
│       ├── api/                       # FastAPI backend (uvicorn carbon_aware_scheduling.api.main:app)
│       ├── data/                      # Ingestion, synthetic generation, alignment
│       ├── models/                    # Task, Node, Cluster, CarbonTrace domain models
│       ├── energy/                    # Power curves and carbon integrators
│       ├── scheduler/                 # BaseScheduler, FCFS, Threshold schedulers
│       ├── simulation/                # SimPy simulation engine and monitor
│       ├── evaluation/                # Metrics and visualization
│       └── utils/                     # Config and logging utilities
├── tests/
│   ├── conftest.py                    # Shared pytest fixtures
│   ├── unit/                          # Isolated unit tests (< 2s)
│   ├── integration/                   # Pipeline integration tests
│   └── regression/                    # Numerical validation tests
├── data/
│   ├── raw/                           # Raw external traces (gitignored)
│   ├── processed/                     # Aligned Parquet datasets (gitignored)
│   ├── synthetic/                     # Small deterministic demo traces (tracked)
│   └── mappings/                      # Region mapping tables (tracked)
├── scripts/                           # Standalone utility & generation scripts
├── dashboard/                         # Next.js UI (npm run dev)
└── results/                           # Run outputs and plots (gitignored)
```

### Strict Conventions
- **Branching**: All development happens on the `development` branch. Do not create new branches unless unavoidable. `main` only receives pull requests from `development`.
- **Docs**: Only `README.md` (users) and `AGENTS.md` (rules, architecture, status log, section 18) are maintained. Do not add new top-level `.md` files; update these two instead.
- **Single Source of Truth**: All domain logic and mathematical calculations reside exclusively in `src/carbon_aware_scheduling/`.
- **Cross-Platform Paths**: Always use `pathlib.Path` or forward slashes for filesystem operations.

---

## 5. Setup & Installation Commands

All environment operations use `uv` on Python 3.11+:

```powershell
# 1. Initialize git repository (if not already initialized)
git init -b main

# 2. Create isolated virtual environment using Python 3.11
uv venv .venv --python 3.11

# 3. Activate virtual environment (PowerShell)
.venv\Scripts\Activate.ps1
# Or in bash:
# source .venv/bin/activate

# 4. Install project in editable mode with development and analysis dependencies
uv pip install -e ".[dev,analysis]"

# 5. Lock dependencies deterministically
uv lock
```

---

## 6. Test Commands & Testing Protocol

Execute test suites via `pytest`:

```powershell
# Run all tests with verbose output
uv run pytest

# Run only isolated unit tests
uv run pytest tests/unit

# Run pipeline integration tests
uv run pytest tests/integration

# Run regression and numerical validation tests
uv run pytest tests/regression

# Run tests with test coverage reporting
uv run pytest --cov=carbon_aware_scheduling --cov-report=term-missing
```

---

## 7. Linting & Formatting Commands

Code quality is enforced via `ruff`:

```powershell
# Run Ruff lint checks
uv run ruff check .

# Automatically apply safe lint fixes
uv run ruff check --fix .

# Check formatting compliance
uv run ruff format --check .

# Automatically format all files
uv run ruff format .
```

---

## 8. Build & Execution Commands

Run simulations via Python module invocation or installed console script:

```powershell
# Run simulation with default config
uv run python -m carbon_aware_scheduling.cli --config configs/default.yaml

# Run simulation via console script entry point
uv run carbon-sim --config configs/default.yaml

# Same comparison with the ForecastMin policy (set scheduler.policy: forecast_min)
uv run carbon-sim --config configs/forecast_min_demo.yaml

# Run comparative evaluation (FCFS vs Threshold) (Planned for Milestone 1E)
# uv run python -m carbon_aware_scheduling.cli --compare configs/demo_fcfs.yaml configs/demo_threshold.yaml --out-dir results/demo
```

---

## 9. Data Processing & Generation Commands

```powershell
# Analysis scripts (all take --config; verified working)
uv run python scripts/optimality_gap.py --config configs/default.yaml
uv run python scripts/forecast_sweep.py --config configs/neso_2week.yaml
uv run python scripts/consolidation_compare.py --config configs/neso_2week.yaml
uv run python scripts/slack_sweep.py --config configs/neso_2week.yaml
uv run python scripts/spatial_compare.py --config configs/neso_2week.yaml
kubectl --context kind-carbon-gate apply -f configs/k8s/demo-jobs.yaml   # needs a kind cluster named carbon-gate
uv run python scripts/k8s_gate.py --carbon-file data/processed/neso_carbon.parquet --context kind-carbon-gate --speedup 3600 --interval 1 --start 2026-11-01T15:00:00 --hours 24
uv run python scripts/make_sample_usage.py --output data/synthetic/sample_usage.csv
uv run python scripts/advise.py --usage data/synthetic/sample_usage.csv --provider aws --zone GB --carbon-file data/processed/neso_carbon.parquet
uv run python scripts/fetch_grid_carbon.py --zone FR --start 2026-11-01 --end 2026-11-14 --output data/processed/fr_carbon.parquet
uv run python scripts/fetch_neso_carbon.py --start 2026-11-01 --end 2026-11-14 --output data/processed/neso_carbon.parquet

# Generate deterministic synthetic workload and carbon traces (Planned for Milestone 1E)
# uv run python scripts/generate_synthetic_data.py --output data/synthetic/demo_workload.parquet --days 3

# Process raw Azure VM trace (Planned for Phase 2)
# uv run python scripts/process_azure_traces.py --input data/raw/vm_traces/ --output data/processed/azure_workload.parquet

# Fetch and cache NESO carbon intensity (Planned for Phase 2)
# uv run python scripts/fetch_neso_carbon.py --output data/processed/neso_carbon.parquet
```

---

## 10. Experiment Execution Protocol

- **Configuration Driven**: Every simulation run must be parameterized by a YAML config file.
- **Deterministic Seed**: All stochastic functions (workload generation, tie-breaking) must be seeded with an explicit `random_seed` (default: 42).
- **Artifact Preservation**: Runs write output artifacts to `results/<experiment_name>/`:
  - `metrics.csv`: Aggregated performance, carbon, and cost metrics.
  - `job_results.csv`: Per-task scheduling, execution, and completion records.
  - `scheduler_log.csv`: Audit log of scheduling decisions and deferral reasons.
  - `carbon_timeseries.csv`: Sampled cluster power, energy, and emissions.
  - `plots/`: Exported high-resolution visualization charts.

---

## 11. Docker & Container Commands

`Dockerfile` and `.dockerignore` exist (python:3.11-slim, installs the package, entrypoint `carbon-sim`, default `--config configs/default.yaml`). `docker build` has NOT been verified: it failed on pip TLS certificate errors behind a TLS-intercepting network. Do not disable TLS verification; retry on a normal network and update this section.

Containerized execution ensures platform-independent reproducibility:

```powershell
# Build Docker image (Planned for Milestone 4)
# docker build -t carbon-aware-scheduling:latest .

# Run demo inside container (Planned for Milestone 4)
# docker run --rm -v "${PWD}/results:/app/results" carbon-aware-scheduling:latest --config configs/default.yaml
```

---

## 12. Coding Rules & Architectural Principles

1. **Policy-Independent Core**: Schedulers implement a shared abstract base class (`BaseScheduler`). The SimPy simulator, energy integrator, carbon model, and evaluator are 100% policy-agnostic.
2. **Strict Typing**: All function and method signatures must include Python type annotations (`mypy`/`ruff` compliant).
3. **Pydantic Validation**: All configuration files and data schemas must be validated using Pydantic v2 models.
4. **No ML/RL Bloat**: Do not introduce machine learning, neural networks, or reinforcement learning unless explicitly mandated by future approved requirements.
5. **No Premature Stretch Goals**: Kubernetes plugins and interactive web dashboards are out of scope until the core simulation is verified.
6. **Code Style**: Max line length is 100 characters. Code must pass `ruff check` with zero warnings or errors.

---

## 13. Testing Requirements & Quality Gates

### Test Coverage & Tiers
- **Tier 1 (Unit Tests)**: Sub-second tests covering individual models, math formulas, and scheduler algorithms.
- **Tier 2 (Integration Tests)**: End-to-end simulation pipelines from config to output metrics.
- **Tier 3 (Regression & Numerical Validation)**: Invariant verification:
  - Energy $\ge 0$ under all utilization conditions.
  - Total emissions $\ge 0$.
  - Completion time $\ge$ Start time $\ge$ Arrival time for all tasks.
  - Carbon savings % of Threshold policy relative to FCFS must be non-negative under favorable carbon variation.
- **Coverage Minimum**: $\ge 85\%$ test coverage on core simulation, energy, and scheduling modules.

---

## 14. Important Assumptions & Scientific Integrity

1. **Zero Fabrication**: Never invent dataset fields, power telemetry, geographic regions, or experimental metrics.
2. **Azure Geographic Metadata**: Azure VM trace v2 does not include explicit datacenter regional tags. Region mapping to the GB grid is an explicit experimental assumption and must be transparently documented as such.
3. **Synthetic Deadlines**: Azure traces contain no user-specified SLA deadlines. Synthetic deadlines must follow explicit, documented distributions and be tagged as synthetic.
4. **Server Power Modelling**: Server power consumption is estimated via calibrated linear/polynomial utilization models, not physical wattmeter readings.

---

## 15. Known Limitations

- **Grid Scope**: Primary focus is the Great Britain (GB) power grid using NESO carbon intensity data.
- **Resource Dimensions**: Initial vertical slice focuses on vCPU and Memory GB allocation, abstracting network topology and storage I/O.
- **Workload Classification**: Focuses on batch, deferrable, and non-preemptible cloud jobs.

---

## 16. Quality Gates & Definition of Done

A change is done when all of these hold:
- [x] `uv run pytest` passes (unit, integration, regression, e2e).
- [x] `uv run ruff check .` and `uv run ruff format --check .` report zero violations.
- [x] Every number shown in README or the UI is produced by the Python engine, not hand-typed.
- [x] New commands are documented here or in README only after they have been run successfully.

---

## 17. Documentation Policy

Two files are maintained: `README.md` and `AGENTS.md`. Update both in the same commit whenever commands, architecture, or results change. Historical results go in section 18 with a date.

---

## 18. Status & Results Log

### Completed Milestones
* **M0: Project Skeleton & Tooling**
  * Repository initialized, uv configured, tests/linting hooked up.
  * AGENTS.md rulebook created.
* **M1: Core Vertical Slice**
  * Domain models (Task, Node, Cluster, CarbonTrace) implemented and tested.
  * Energy/Carbon Integrators (Power curve, kWh integration, emissions) validated.
  * Schedulers (FCFS, Threshold) passing unit tests.
  * SimPy engine and Telemetry loop written and validated.
  * Synthetic trace generator and matplotlib visualizer working.
  * CLI (`uv run carbon-sim`) works E2E yielding CSVs and Plots.
* **M2: Real Data Pipeline**
  * Live NESO GB grid integration via `/intensity/date` API endpoint.
  * Offline NESO dataset caching via `scripts/fetch_neso_carbon.py`.
  * Azure Public Dataset VM Traces v2 processor (`scripts/process_azure_traces.py`).
  * Normalization logic explicitly accounts for assumed GB region mapping and generates synthetic SLAs.
  * CLI updated to parse `source: "neso_api"` / `"neso_file"` and `dataset_type: "azure_vm"`.

### Accounting Fix (2026-12-14)
* Previously each task was charged its whole node's power at completion and carbon at its start-time intensity. Co-located tasks were double-charged and idle nodes were charged nothing, which produced fake "savings".
* Now `SimulationEngine` integrates energy and carbon exactly between events, split at carbon-intensity changes. Idle energy is cluster-level; dynamic energy is attributed to tasks by vCPU share. Total = idle + dynamic. Pinned by `tests/regression/test_accounting.py`.
* **Corrected demo result** (`configs/default.yaml`, synthetic data, 30 tasks, 4 nodes): FCFS 2342.0 gCO2e vs Threshold 2310.7 gCO2e = **1.3% savings** at identical energy (10.43 kWh). The earlier 18.24% figure was an accounting artifact and must not be cited.
* Remaining known issues: the forecast is a perfect-foresight oracle (reads the actuals); (fixed: `deferral_count` now counts once per deferral episode, forecast_min demo avg 6.07 -> 0.47); Azure `unknown` VM category is treated as delay-tolerant.

### Optimality Bound (2026-12-14)
* `evaluation/optimal.py` computes an exact offline LOWER BOUND on dynamic carbon (perfect knowledge of the trace, capacity ignored). Run: `uv run python scripts/optimality_gap.py --config configs/default.yaml`.
* Demo result: dynamic carbon is only ~9% of total (221.6 of 2342 g); idle nodes dominate. Threshold captures 71% of the shiftable saving (14.1% of 19.9% possible on dynamic carbon), but that is ~1.3% of total. With always-on nodes, shifting cannot move the total much; consolidation/power-down is the lever to test next.

### Forecast Realism (2026-12-14)
* `models/forecast.py`: schedulers can be bound to a `ForecastView` so lookahead uses a forecaster (perfect | noisy | diurnal | persistence) while accounting stays on actuals. Config: `scheduler.forecast: {type: noisy, sigma_base: 0.05, sigma_per_hour: 0.02}`. Noise parameters are assumptions, not measured NESO errors. Without a `forecast` key the old oracle behaviour remains.
* `uv run python scripts/forecast_sweep.py --config configs/default.yaml` (24 h synthetic demo): captured share of the shiftable saving is 71% oracle, 68% mild noise, 56% heavy noise. Diurnal shows 0% only because a 24 h run has no history; it needs a multi-day trace.

### Node Consolidation (2026-12-14)
* `SimulationEngine(power_management=PowerManagement(idle_timeout_seconds, wake_seconds, p_sleep_watts))`; config key `energy.power_management`. Idle nodes sleep after the timeout; a task placed on a sleeping node wakes it (node draws idle power, task starts after `wake_seconds`; dynamic power during wake is attributed to the waiting task). All three values are assumptions. First-fit placement already packs low-id nodes, so high-id nodes sleep. Pinned by `tests/regression/test_power_management.py`.
* `uv run python scripts/consolidation_compare.py --config configs/consolidation_demo.yaml` (24 h synthetic demo): always-on FCFS 2342 g; sleep FCFS 938 g (-59.9%); sleep Threshold 920 g (-60.7%). Sleeping nodes gives ~60%; carbon-aware shifting adds only ~0.8 points on top, and Threshold wakes nodes more often (13 vs 9). On this workload, infrastructure power management matters far more than carbon-aware timing.

### Real GB Data Run (2026-12-14)
* First run on real data: 14 days of NESO actuals (2026-11-01 to 2026-11-14, 672 half-hours, mean 191.6 g/kWh, range 84-279) fetched with `scripts/fetch_neso_carbon.py` into `data/processed/neso_carbon.parquet` (gitignored). Config: `configs/neso_2week.yaml` (400 SYNTHETIC tasks, 8 nodes, diurnal forecast, sleep enabled). Azure traces are still not downloaded.
* With the synthetic slack distribution (median 3 h), the offline bound allows only 3.0% dynamic-carbon savings. Threshold realises ~0.5% (diurnal forecast) and ~0.4% with a perfect forecast. The slack sweep (offline bound, delay-tolerant tasks, extra slack): +3 h 5.5%, +12 h 10.2%, +24 h 13.8%, +72 h 23.5%.
* Totals: always-on FCFS 79.8 kg; sleep FCFS 14.6 kg (-81.7%); sleep Threshold 14.58 kg. Carbon-aware shifting is invisible next to sleeping nodes at this slack.
* Takeaway: GB intensity varies little within a few hours (avg daily range ~70 g/kWh), so shifting only pays with day-scale slack or spatial shifting across regions. That is the case for step 3 (multi-region).

### Slack Sweep (2026-12-14)
`uv run python scripts/slack_sweep.py --config configs/neso_2week.yaml` (config keys `workload.slack_min_hours` / `slack_max_hours`, SYNTHETIC uniform slack; Threshold max deferral = max slack). Dynamic-carbon savings, real NESO 14 days:

| Max slack | Bound | Threshold + oracle | Threshold + diurnal |
|---|---|---|---|
| 6 h | 4.7% | 0.4% | 0.0% |
| 12 h | 8.0% | 1.4% | 0.0% |
| 24 h | 12.8% | 2.9% | 1.1% |
| 48 h | 17.1% | 4.0% | 2.1% |
| 72 h | 20.3% | 5.1% | 2.6% |

**ForecastMinScheduler** (`scheduler/forecast_min.py`, no fixed limit; starts each delay-tolerant task in the lowest mean-forecast-CI window inside its slack, 2% minimum improvement) on the same runs:

| Max slack | Bound | FMin + oracle | FMin + diurnal |
|---|---|---|---|
| 6 h | 4.7% | 1.0% | 0.6% |
| 12 h | 8.0% | 3.5% | 1.6% |
| 24 h | 12.8% | 7.0% | 3.1% |
| 48 h | 17.1% | 10.0% | 4.5% |
| 72 h | 20.3% | 12.2% | 5.4% |

It roughly doubles Threshold's savings (oracle: 5.1% to 12.2% at 72 h, about 60% of the bound) with 0% SLA violations. With the realistic diurnal forecast the gain is smaller (2.6% to 5.4%): forecast quality is now the limiting factor. The remaining gap to the bound is capacity contention (the bound ignores it) plus forecast error.

The fixed-limit Threshold policy captures only ~25% of the bound even with an oracle. Headroom exists for a smarter policy (e.g. forecast-minimum waiting). All values are dynamic carbon only; idle carbon is unaffected.

### Multi-Region Carbon Data (2026-12-14)
Key-less adapters (`data/grid_adapters.py`) for FR (ODRE eco2mix `taux_co2`, 15-min) and DK1/DK2 (Energi Data Service `CO2Emis`, 5-min), same schema as the NESO loader. Cloud region -> zone map: `data/mappings/cloud_region_to_zone.csv` (`data/region_map.py`); regions without a free adapter (IE, NL, SE) are marked `token` (Electricity Maps / ENTSO-E key needed) and are NOT fetched. Electricity Maps returned 401 without a token.

Real 2026-11-01..14 means (gCO2e/kWh): GB 191.6 (range 84-279), DK1 101.5 (28-195), FR 51.9 (17-88). Methodologies differ per source, so cross-grid gaps are indicative, not like-for-like. Spatial gap (GB vs FR ~3.7x) is much larger than GB's within-day swing, which is the case for spatial shifting. The engine is still single-region; multi-region placement is the next piece.

Commands: `uv run python scripts/fetch_grid_carbon.py --zone FR --start 2026-11-01 --end 2026-11-14 --output data/processed/fr_carbon.parquet` (zones GB, FR, DK1, DK2).

### Testing & Quality
* 252 tests passing (Unit + Integration + E2E + Regression).
* Test coverage: 87% overall (`uv run pytest --cov=carbon_aware_scheduling`).
* `ruff`: clean repo-wide (`ruff check .` and `ruff format --check .`).
* No mock data fabricated for telemetry; strict separation maintained.

### Next Up
* Verify the Docker build on a normal network, confirm CI is green after the first push, then tag `v0.2.0`.

### Packaging (2026-12-16)
* Version bumped to 0.2.0 (`pyproject.toml`, `__init__.py`, `uv.lock`, two test pins). Added `.github/workflows/ci.yml` (uv, Python 3.11, ruff check, ruff format --check, pytest; YAML parses, not yet run on GitHub), `Dockerfile`, `.dockerignore`. Local: ruff clean, 252 tests.

### Real Azure Trace Run (2026-12-14)
`vmtable.csv.gz` (Azure Public Dataset V2, headerless CSV, 2,695,548 VMs) is read by `data/azure_loader.py` (`read_azure_vmtable_csv`; ">24" cores and ">64" GB top buckets mapped to lower bounds). `scripts/process_azure_traces.py` gained `--window-days` and `--unknown-delay-tolerant {yes,no}`; `load_processed_tasks` feeds the CLI. Verified commands: `uv run python scripts/process_azure_traces.py --max-tasks 1000 --window-days 6 --unknown-delay-tolerant no`, then `uv run carbon-sim --config configs/azure_2week.yaml` (48 nodes x 32 vCPU, sized from measured peak 1,126 vCPU).
Real NESO 2026-11-01..14, sleep on, 1000/1000 tasks completed, 0% SLA violations. FCFS 477,100 g. Unknown VMs not deferrable (219 deferrable): Threshold 1.1%, ForecastMin 1.1%. Unknown deferrable (899): Threshold 0.2%, ForecastMin 0.8%.
Caveats: 1,000-VM sample of 1,332,740; 91% category Unknown; SYNTHETIC deadlines (0.5 to 6 h); GB region is an assumption. Window must satisfy window + 7-day max duration <= 14 days or tasks truncate and savings are artifacts (an earlier 3.0% figure was this artifact). Tests: `tests/unit/test_azure_csv.py`.

### Replicated Azure Sweep (2026-12-14)
`evaluation/stats.py` (`mean_ci`, Student-t via scipy; tests in `tests/unit/test_stats.py`) and `scripts/replicated_sweep.py`. Verified command: `uv run python scripts/replicated_sweep.py --config configs/azure_2week.yaml --replicates 10 --slack-max-hours 6 24` (about 10 min, reads the 437 MB vmtable once). 10 seeds (1000..1009), 1,000-VM samples, arrivals in the first 5 days, 48 nodes, real NESO 2026-11-01..14, sleep on, diurnal forecast; all 40 replicates completed every task, 0% SLA violations.
Total-carbon savings vs FCFS, mean [95% CI]: Unknown not deferrable: 6 h Threshold 0.13 [-0.50, 0.75], ForecastMin 0.10 [-0.54, 0.74]; 24 h Threshold 0.24 [-0.42, 0.90], ForecastMin 0.30 [-0.37, 0.96]. Unknown deferrable: 6 h Threshold 0.31 [-0.25, 0.87], ForecastMin -0.16 [-0.76, 0.45]; 24 h Threshold 0.43 [-0.26, 1.12], ForecastMin 0.08 [-0.62, 0.79].
All intervals include zero; per-seed range about -1.0% to +2.0%. The earlier single-seed (42) 1.1% / 0.8% figures were within noise and must not be cited as effects. Seed-to-seed spread (about 0.6 points half-width at n=10) is larger than any policy effect at this slack on this cluster.

### Write-up (2026-12-14)
README section "Write-up: what carbon-aware scheduling achieves here" (question, method, 6 results, discussion, threats to validity). It restates only numbers already logged in this section 18; update it when any of them change.

### Multi-Region Engine (spatial shifting)

`SimulationEngine(..., region_traces={region: CarbonTrace})` charges each node's energy at its own
region's intensity (nodes in unlisted regions use `carbon_trace`). `SimulationResult` gains
`carbon_by_region` / `energy_by_region`. `LowestCarbonRegionScheduler` is FCFS ordering that
places each task in the feasible region with the lowest current CI (respects
`Task.region_constraints`; never delays). Single-trace runs are unchanged (regression-tested).
Tests: `tests/regression/test_multi_region.py` (hand-computed, 5 tests).

Real data, 14 days from 2026-11-01, 8 nodes per region, sleep on, synthetic workload
(`uv run python scripts/spatial_compare.py --config configs/neso_2week.yaml`):

| Setup | Total g | Dynamic g | SLA viol. |
|---|---|---|---|
| GB only, FCFS | 14,635 | 2,611 | 0% |
| 3 regions (GB/FR/DK1), FCFS first-fit | 18,777 | 2,611 | 0% |
| 3 regions, lowest-CI region | 11,960 | 712 | 0% |

- Dynamic (workload) carbon falls 72.7% when tasks can run in FR/DK1.
- Total falls only 18.3%: each extra region's sleeping nodes draw 10 W (assumed), which adds
  about 4,100 g. Spatial shifting pays only if idle capacity elsewhere is cheap or already exists.
- Caveats: grid CI methodologies differ per source; cloud-region -> grid-zone map is an
  assumption; no data-transfer cost, latency, or data-residency model; the workload is
  synthetic and every task is allowed in all three regions.

### Advisor Mode

`src/carbon_aware_scheduling/advisor/` turns a usage export (CSV: `job_id`, `start_utc`,
`duration_hours` or `end_utc`, `vcpus`, optional `memory_gb`, `flex_hours`) into `Task`s, sizes a
cluster to the peak concurrent vCPUs (x1.25 headroom), and replays it as-run (FCFS), under
Threshold, and under ForecastMin (oracle and diurnal forecast), with the offline bound.
Power uses Cloud Carbon Footprint provider fallback W/vCPU (AWS 0.74-3.5, GCP 0.71-4.26,
Azure 0.78-3.76; [methodology](https://www.cloudcarbonfootprint.org/docs/methodology/)); PUE is
off unless `--pue` is given.

Run: `uv run python scripts/advise.py --usage data/synthetic/sample_usage.csv --zone GB
--carbon-file data/processed/neso_carbon.parquet` (omit `--carbon-file` to fetch live data).
Tests: `tests/unit/test_advisor.py` (hand-computed).

Sample (SYNTHETIC 150-job usage, 60% of jobs given 24 h flexibility, real GB data 2026-11-01..14):
Threshold-oracle 5.5%, ForecastMin-oracle 11.6%, ForecastMin-diurnal 6.6% dynamic-carbon
savings; ceiling 12.5%. Idle energy (4,525 g) exceeds dynamic (2,330 g) and no policy changes it.

Limits: a usage export has no deadlines, so `flex_hours` is user-supplied; the replay is
single-region; it ingests a generic CSV, not provider-specific billing formats (AWS CUR, GCP
billing export, Azure cost export) yet.

### Kubernetes Carbon Gate (local prototype)

`src/carbon_aware_scheduling/k8s/`: `gate.py` is pure decision logic that reuses
`ThresholdScheduler` / `ForecastMinScheduler._find_lower_ci_slot`, so cluster and simulator
use the same rules. `controller.py` drives Jobs through `kubectl` (no Python k8s client).
`scripts/k8s_gate.py` runs the loop; `configs/k8s/demo-jobs.yaml` holds three demo Jobs.

Verified on a local `kind` v0.33.0 cluster (`carbon-gate`), replaying real GB data from
2026-11-01 15:00 UTC at 3600x (oracle forecast, threshold = window median 146 gCO2e/kWh):

- `no-flex`: released at once (delay-intolerant).
- `tight-deadline` (40 min slack): released at once, no better slot inside its slack.
- `flexible-batch` (12 h slack): held while CI was 191 to 147, released at 22:49 UTC at CI 135.
- All three Jobs ran to completion.

Limits: replay of a cached trace only (no live signal or real forecast); it gates Job start
only (no cluster-wide placement, no node sleep); Jobs without a duration annotation are held
indefinitely; one-pod-per-Job demo workloads; carbon is not measured in-cluster. Behind a
TLS-intercepting network, image pulls inside `kind` fail (x509); the demo used a locally
saved `alpine:latest` loaded with `kind load image-archive`. Tests: `tests/unit/test_k8s_gate.py`
(fake client, no cluster).

### `scheduler.policy: forecast_min` (CLI/config)

`carbon-sim` compares FCFS with one carbon-aware policy chosen by `scheduler.policy`:
`threshold` (default) or `forecast_min`. `fcfs` (the legacy value in older configs) and a
missing key map to `threshold`, so existing configs behave as before; unknown values raise
`ValueError`. ForecastMin reads `max_deferral_hours` and `urgency_slack_threshold_seconds`
from the `scheduler.threshold` block. `configs/default.yaml` now says `policy: "threshold"`.
Demo: `uv run carbon-sim --config configs/forecast_min_demo.yaml` (synthetic 24 h workload,
perfect forecast): 1.5% carbon savings vs FCFS, 0% SLA violations. Tests:
`tests/unit/test_cli_policy.py`.

### Wake-aware Threshold / ForecastMin

`scheduler.threshold.wake_aware: true` (default `false`) makes both carbon-aware policies aware
of node sleep. The engine publishes `scheduler.asleep_nodes` (live set) and
`scheduler.wake_seconds`; the policy then (1) prefers already-awake nodes when placing and
(2) adds `wake_seconds` to the urgency margin and shrinks the deferral horizon by it, so a wake
delay cannot by itself push a task past its deadline. FCFS is unchanged.
Measured effect with the assumed sleep parameters (600 s timeout, 120 s wake, 10 W) is small:
2-week real-data run, threshold 14579.1 -> 14580.9 g (wakes 73 -> 70); forecast_min
14471.1 -> 14457.3 g (wakes 67 -> 66); 24 h demo up to 0.6% lower. SLA violations stayed 0%
in every case, so the deadline protection is not exercised by these workloads.
Tests: `tests/unit/test_wake_aware.py`.
