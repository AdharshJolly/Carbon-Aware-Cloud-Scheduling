# AGENTS.md — Persistent Project Rulebook

> **Authoritative Project Rulebook**  
> **Project**: Carbon-Aware Cloud Resource Scheduling Platform  
> **Workspace Root**: `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling`  
> **SSOT Reference**: `Carbon_Aware_Scheduling.docx`  
> **Last Updated**: 2026-09-07 (Milestone 0 Bootstrap)  
> 
> *Every agent must treat this document as mandatory project instructions. Whenever commands, architecture, conventions, or workflows change, update AGENTS.md. Do not create fictional commands in AGENTS.md. Only document commands that actually work in the repository.*

---

## 1. Project Purpose & Mission

The **Carbon-Aware Cloud Resource Scheduling Platform** is a research-grade simulation framework developed for university research (CSE532P). Its mission is to build a complete, working, demonstrable, and maintainable carbon-aware cloud resource scheduling platform using **SimPy**, prioritizing robust project delivery over premature research complexity, designed to eventually support rigorous academic research and publication.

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
| **M0** | Project Skeleton, Tooling & AGENTS.md Bootstrap | **ACTIVE** |
| **M1A** | Core Domain Models (`Task`, `Node`, `Cluster`, `CarbonTrace`) | Planned |
| **M1B** | Energy & Carbon Engines (Power curve, kWh integration, emissions) | Planned |
| **M1C** | Schedulers (`BaseScheduler`, `FCFSScheduler`, `ThresholdScheduler`) | Planned |
| **M1D** | SimPy Discrete-Event Core & Telemetry Monitor | Planned |
| **M1E** | Evaluation Engine, Synthetic Generator, Visualizations & CLI | Planned |
| **M1F** | Vertical Slice E2E Verification & Complete Demo | **COMPLETE** |
| **M2** | Real Data Pipeline (Azure VM Traces + NESO Carbon Intensity) | **COMPLETE** |
| **M3** | Research Experiments Matrix (Modes A/B/C, Slack Sweeps, Adaptive) | Future |
| **M4** | Capstone Evaluation & Stretch Goal Prototype | Future |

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
├── configs/
│   └── default.yaml                   # Baseline configuration file
├── src/
│   └── carbon_aware_scheduling/
│       ├── __init__.py                # Package root (__version__ = "0.1.0")
│       ├── cli.py                     # CLI entrypoint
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
├── docs/
│   └── PROJECT_STATUS.md              # Continuously maintained status document
└── results/                           # Run outputs and plots (gitignored)
```

### Strict Conventions
- **`.agents/` Discipline**: The `.agents/` directory is strictly reserved for agent metadata (plans, progress, handoff reports). **NEVER place source code, tests, configs, or data files inside `.agents/`.**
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

- **Quality Gate 0 (M0 - Current)**:
  - [x] Repository initialized with `git init -b main`.
  - [x] Tooling configuration in `pyproject.toml` with `hatchling` backend.
  - [x] Virtual environment provisioned with `uv` and Python 3.11+.
  - [x] Directory scaffolding complete with all `__init__.py` files.
  - [x] Test suites (`tests/unit`, `tests/integration`, `tests/regression`) pass cleanly with exit code 0.
  - [x] `uv run ruff check .` and `uv run ruff format --check .` pass with zero violations.
  - [x] `AGENTS.md` and `docs/PROJECT_STATUS.md` created and populated.
- **Quality Gate 1 (M1 - Vertical Slice Complete)**:
  - [ ] Synthetic workload and carbon trace generator working.
  - [ ] SimPy discrete-event simulator running deterministically.
  - [ ] FCFS baseline scheduler working.
  - [ ] Threshold carbon-aware scheduler working with force-run logic.
  - [ ] Energy and carbon integrators pass numerical validation tests.
  - [ ] Multi-objective evaluation engine produces metrics.
  - [ ] Headless plots generated programmatically.
  - [ ] 100% of unit, integration, and regression tests pass.

---

## 17. Multi-Agent Coordination & Handoff Protocol

### Ownership Discipline
- Each agent operates exclusively within its designated scope.
- Never modify files owned by another agent without explicit handoff coordination.
- Agent metadata (plans, progress, handoffs) belongs in `.agents/<agent_name>/`.

### 5-Component Handoff Protocol
Every agent concluding a task or milestone must produce a `handoff.md` containing:
1. **Observation**: Concrete, verbatim facts, file paths, tool outputs, and test results.
2. **Logic Chain**: Deductive reasoning from observations to conclusions.
3. **Caveats**: Documented assumptions, edge cases, or non-investigated areas.
4. **Conclusion**: Direct, unambiguous status statement.
5. **Verification Method**: Exact CLI commands allowing independent reproduction and validation of the work.
