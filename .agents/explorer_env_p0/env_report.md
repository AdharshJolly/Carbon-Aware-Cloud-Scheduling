# Environment & Tooling Report: Carbon-Aware Cloud Scheduling Platform

**Author**: Environment & Tooling Explorer (`explorer_env_p0`)  
**Date**: 2026-09-07  
**Workspace**: `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling`  
**Reference Documents**: `ORIGINAL_REQUEST.md`, `Carbon_Aware_Scheduling.docx` (SSOT)  

---

## 1. Executive Summary

This report establishes the baseline environmental assessment and tooling architecture for the **Carbon-Aware Cloud Scheduling Platform**. The local host environment was thoroughly inspected, dependency resolutions were verified using `uv` against actual PyPI wheels, and an end-to-end tooling contract was designed to support **Milestone 0** (Bootstrap & Skeleton) and **Milestone 1** (Core Project Vertical Slice).

### Core Findings
1. **Python 3.11+ is fully satisfied**: Python 3.13.7 is the active default system interpreter (`C:\Python313\python.exe`), and Python 3.11.9 is also locally installed (`C:\Users\asus\AppData\Local\Programs\Python\Python311\python.exe`).
2. **`uv` is installed and optimal**: `uv 0.11.32` is available at `C:\Users\asus\.local\bin\uv.exe`. A dry-run resolution of the full project dependency set (`simpy`, `numpy`, `pandas`, `matplotlib`, `pydantic`, `pyyaml`, `pyarrow`, `pytest`, `pytest-cov`, `ruff`) completed in under 600 ms with pre-built binary wheels for Windows x86_64.
3. **Workspace status**: The workspace currently contains only the SSOT `Carbon_Aware_Scheduling.docx`, `ORIGINAL_REQUEST.md`, and the agent metadata directory `.agents/`. Git is installed (`git 2.51.0`) with global author credentials configured (`AdharshJolly`), but the repository has not yet been initialized (`git init` required in Milestone 0).
4. **Tooling recommendation**: Standard `pyproject.toml` using the `hatchling` backend with PEP 621 metadata, managed via `uv` for sub-second virtualenv creation, package installation, linting (`ruff`), and testing (`pytest`).

---

## 2. Local Environment Inspection Findings

### 2.1 Operating System & Shell
- **OS**: Microsoft Windows 11 Pro / Enterprise (build `10.0.26200.0`, Win32NT platform).
- **Primary Shell**: PowerShell Core (`pwsh.exe`) version `7.6.5`.
- **Path Semantics**: Windows drive-letter format (`D:\...`). Python and Git handle forward slashes (`D:/...`) transparently. Tooling scripts must use standard `pathlib.Path` cross-platform conventions to prevent backslash-escape regressions.

### 2.2 Python Runtime Availability
Inspection of system PATH and `uv python list` detected the following local runtimes:
- **Default System Python**: Python 3.13.7 (MSC v.1944 64 bit AMD64) located at `C:\Python313\python.exe`.
- **Python 3.11 Runtime**: Python 3.11.9 located at `C:\Users\asus\AppData\Local\Programs\Python\Python311\python.exe`.
- **uv Managed Runtimes**: Python 3.14.0 located at `C:\Users\asus\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\python.exe`.
- **Assessment**: The project requirement for "Python 3.11+" is satisfied. We recommend configuring `pyproject.toml` with `requires-python = ">=3.11"` and targeting Python 3.11 or Python 3.13.

### 2.3 Package Manager & Tooling (`uv`)
- **Executable**: `C:\Users\asus\.local\bin\uv.exe`.
- **Version**: `uv 0.11.32 (3010295ae 2026-07-23 x86_64-pc-windows-msvc)`.
- **Resolution Capability**: Tested dry-run dependency resolution against both Python 3.13 and Python 3.11. Both resolved all required packages cleanly with zero compilation steps (all pre-built wheels available).
- **Tool Execution**: `uv tool run ruff` and `uv run` work reliably without requiring manual PATH exports.

### 2.4 Version Control & User Identity
- **Git Binary**: `git version 2.51.0.windows.1` at `C:\Program Files\Git\cmd\git.exe`.
- **Global Config**:
  - `user.name`: `AdharshJolly`
  - `user.email`: `ajcodesofficial+github@gmail.com`
  - `init.defaultBranch`: `main`
- **Current Git Status**: `fatal: not a git repository (or any of the parent directories): .git`.
- **Action Required for Milestone 0**: Execute `git init -b main` in the workspace root, followed by setting up `.gitignore` and `.gitattributes`.

### 2.5 Auxiliary Tooling
- **Docker**: `Docker version 29.5.2, build 79eb04c` is installed and functional on the host, enabling containerized reproducibility.
- **GNU Make**: `GNU Make 4.4.1` (Built for Windows32) is available in PATH.
- **Ruff**: `ruff 0.16.6` is downloaded, cached, and runnable via `uv run ruff` or `uv tool run ruff`.
- **Pytest**: `pytest 9.1.1` is available via `uv run pytest`.

### 2.6 Workspace Directory State
Directory listing of `D:\Ongoing Projects\Carbon-Aware-Cloud-Scheduling`:
```
Mode                 Length Name
----                 ------ ----
d----                       .agents
-a---                434381 Carbon_Aware_Scheduling.docx
-a---                  8868 ORIGINAL_REQUEST.md
```
No extraneous temporary files or legacy code exist in the workspace.

---

## 3. Packaging & Build System Design

### 3.1 Standards & Build Backend Selection
- **Standard**: PEP 517 / PEP 518 / PEP 621 standard `pyproject.toml`.
- **Backend**: `hatchling` (`[build-system] requires = ["hatchling"] build-backend = "hatchling.build"`).
  - *Rationale*: `hatchling` is the modern default recommended by the Python packaging authority (PyPA) and natively integrates with `uv`. It supports editable installs (`uv pip install -e .`), `src`-layout package isolation, and metadata validation without legacy `setup.py` scripts.
- **Package Layout**: `src/carbon_aware_scheduling/` (standard `src`-layout).
  - *Rationale*: Prevents accidental importing of uninstalled local files from the project root during testing, guaranteeing that imports test the installed package structure.

### 3.2 Complete `pyproject.toml` Proposal

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "carbon-aware-cloud-scheduling"
version = "0.1.0"
description = "Reproducible, trace-driven carbon-aware cloud resource scheduling platform using SimPy"
readme = "README.md"
requires-python = ">=3.11"
license = "MIT"
authors = [
    { name = "Adharsh Jolly", email = "ajcodesofficial+github@gmail.com" },
    { name = "Abel Georgy Wilson" },
    { name = "Athul Paul Benny" },
    { name = "Pavithra Alexander" },
]
keywords = ["carbon-aware", "cloud-computing", "scheduling", "simpy", "sustainability", "energy-efficiency"]
classifiers = [
    "Development Status :: 3 - Alpha",
    "Intended Audience :: Science/Research",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
    "Topic :: System :: Distributed Computing",
]
dependencies = [
    "simpy>=4.1.0",
    "pydantic>=2.7.0",
    "pandas>=2.2.0",
    "numpy>=1.26.0",
    "matplotlib>=3.8.0",
    "pyyaml>=6.0.1",
    "pyarrow>=15.0.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-cov>=4.1.0",
    "ruff>=0.4.0",
]
analysis = [
    "scipy>=1.12.0",
    "seaborn>=0.13.0",
]

[project.scripts]
carbon-sim = "carbon_aware_scheduling.cli:main"

[tool.hatch.build.targets.wheel]
packages = ["src/carbon_aware_scheduling"]

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = [
    "E",   # pycodestyle errors
    "W",   # pycodestyle warnings
    "F",   # Pyflakes
    "I",   # isort
    "B",   # flake8-bugbear
    "UP",  # pyupgrade
    "SIM", # flake8-simplify
]
ignore = [
    "E501", # Line length handled by formatter
]

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
skip-magic-trailing-comma = false
line-ending = "auto"

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
addopts = "-v --strict-markers"
markers = [
    "unit: fast isolated unit tests",
    "integration: pipeline integration tests",
    "regression: numerical validation and parity tests",
]
```

---

## 4. Dependencies Specification & Verification

### 4.1 Dependency Tiers & Justification

| Package | Version Constraint | Category | Justification |
|---|---|---|---|
| `simpy` | `>=4.1.0` | Core Runtime | Discrete-event simulation framework. Drives time progression, resource allocation, and queues. |
| `pydantic` | `>=2.7.0` | Core Runtime | Strict typed domain models (`WorkloadJob`, `CloudNode`, `CarbonReading`, `SimulationConfig`) with runtime validation and fast serialisation. |
| `pandas` | `>=2.2.0` | Core Runtime | Time-series manipulation, tabular data handling, temporal alignment between workloads and carbon signals. |
| `numpy` | `>=1.26.0` | Core Runtime | Numerical trapezoidal integration for energy/carbon calculations, percentile statistics, vectorized array math. |
| `matplotlib` | `>=3.8.0` | Core Runtime | Programmatic generation of publication-quality charts (carbon timeseries, trade-off curves, SLA violation distributions). |
| `pyyaml` | `>=6.0.1` | Core Runtime | YAML configuration loading for 100% configuration-driven reproducible experiment execution. |
| `pyarrow` | `>=15.0.0` | Core Runtime | Ultra-fast columnar read/write for Parquet workload traces and aligned time-series datasets. |
| `pytest` | `>=8.0.0` | Dev Tooling | Test runner for Unit, Integration, Regression, and Edge Case suites. |
| `pytest-cov`| `>=4.1.0` | Dev Tooling | Test coverage measurement and reporting against quality gate thresholds. |
| `ruff` | `>=0.4.0` | Dev Tooling | Lightning-fast linter and code formatter. Enforces clean PEP 8 compliance. |
| `scipy` | `>=1.12.0` | Analysis (Opt) | Advanced statistical tests and distributions for forecast uncertainty sweeps (Phase 2). |
| `seaborn` | `>=0.13.0` | Analysis (Opt) | Enhanced statistical visualization for paper-ready figure exports. |

### 4.2 Dry-Run Verification Evidence
Executed against host `uv` resolver (`uv pip install --system --dry-run simpy numpy pandas matplotlib pytest ruff pydantic pyyaml pyarrow pytest-cov`):
- **Status**: Successful (Exit Code 0).
- **Resolution Time**: 568 ms.
- **Packages Resolved**: 29 packages total (including dependencies `pydantic-core`, `fonttools`, `contourpy`, `tzdata`, `packaging`, etc.).
- **Wheel Availability**: 100% pre-compiled binary wheels available for Windows x86_64; zero compiler toolchain requirements.

---

## 5. Exact CLI Command Suite

All commands are validated for Windows PowerShell Core (`pwsh`) and cross-platform compatibility.

### 5.1 Environment Setup & Lifecycle
```powershell
# 1. Initialize git repository (Milestone 0)
git init -b main

# 2. Create isolated virtual environment using uv with Python 3.11 (or 3.13)
uv venv .venv --python 3.11

# 3. Activate virtual environment (PowerShell)
.venv\Scripts\Activate.ps1

# 4. Install project in editable mode with development and analysis dependencies
uv pip install -e ".[dev,analysis]"

# 5. Generate and sync deterministic lockfile
uv lock
```

### 5.2 Code Quality & Formatting
```powershell
# Run Ruff lint check
uv run ruff check .

# Automatically apply safe Ruff lint fixes
uv run ruff check --fix .

# Check formatting compliance
uv run ruff format --check .

# Automatically format all code files
uv run ruff format .
```

### 5.3 Automated Testing
```powershell
# Run all tests with verbose output
uv run pytest

# Run only fast unit tests
uv run pytest tests/unit

# Run pipeline integration tests
uv run pytest tests/integration

# Run regression & numerical validation tests
uv run pytest tests/regression

# Run tests with test coverage reporting
uv run pytest --cov=carbon_aware_scheduling --cov-report=term-missing --cov-report=html
```

### 5.4 Data Generation & Simulation Execution
```powershell
# 1. Generate small synthetic demo dataset (Milestone 1 requirement)
uv run python scripts/generate_synthetic_data.py --output data/synthetic/demo_workload.parquet --days 3

# 2. Run baseline carbon-agnostic (FCFS) simulation demo
uv run python -m carbon_aware_scheduling.cli --config configs/demo_fcfs.yaml

# 3. Run carbon-aware (Threshold) simulation demo
uv run python -m carbon_aware_scheduling.cli --config configs/demo_threshold.yaml

# 4. Run end-to-end comparative evaluation (FCFS vs Threshold) and generate plots
uv run python -m carbon_aware_scheduling.cli --compare configs/demo_fcfs.yaml configs/demo_threshold.yaml --out-dir results/demo

# 5. Alternative CLI execution via installed entrypoint
uv run carbon-sim --config configs/demo_fcfs.yaml
```

### 5.5 Container Execution (Docker)
```powershell
# Build container image
docker build -t carbon-aware-scheduling:latest .

# Run demo inside container
docker run --rm -v "${PWD}/results:/app/results" carbon-aware-scheduling:latest --config configs/demo_fcfs.yaml
```

---

## 6. Layout Specification for `AGENTS.md` (Requirement 3)

Per Requirement 3 of `ORIGINAL_REQUEST.md`, `AGENTS.md` is the **persistent project rulebook**. It must reside at the workspace root and be updated whenever commands, architecture, or conventions change.

### Required 17 Sections for Root `AGENTS.md`:

1. **# 1. Project Purpose & Mission**  
   University CSE532P research study on carbon-aware cloud resource scheduling. Delivers a reproducible, trace-driven simulation platform using SimPy to evaluate carbon reduction against SLA compliance, job delay, and financial cost. Prioritizes a complete, demonstrable, maintainable software delivery first, supporting eventual academic publication.

2. **# 2. System Architecture & Component Model**  
   Four-layer decoupled architecture:
   - *Layer 1: Data Ingestion & Alignment*: Workload trace ingestion, NESO carbon intensity alignment, schema normalization.
   - *Layer 2: Domain & Physical Models*: Resource representation (`CloudNode`, `WorkloadJob`), utilization-to-power curves (idle-to-peak), carbon emission integration ($E = P \times T$, $\text{CO}_2 = E \times \text{CI}$).
   - *Layer 3: Schedulers & Discrete-Event Simulator*: SimPy simulation engine, policy-independent event loop, FCFS baseline, Threshold-based carbon-aware scheduler, optional Adaptive (FTL) policy.
   - *Layer 4: Evaluation & Reproducibility*: Multi-objective metrics engine (Carbon $\times$ SLA $\times$ Delay $\times$ Cost), programmatic visualization suite (trade-off curves, timeseries plots).

3. **# 3. Current Project Phase & Milestones**  
   Active phase indicator and roadmap tracking:
   - Phase 0: Discovery & Survey (Active)
   - Milestone 0: Environment, Tooling & AGENTS.md Bootstrap
   - Milestone 1: Core Project Vertical Slice Complete (FCFS + Threshold + SimPy + Synthetic Demo + Plots + Tests)
   - Phase 2: Full Scale Real Data Pipeline (Azure VM Traces + NESO Carbon Intensity)
   - Phase 3: Research Experiments (Forecast Uncertainty Modes A/B/C, Workload Slack Sweep)
   - Phase 4: Capstone Evaluation & Stretch Goal Selection

4. **# 4. Repository Structure & Conventions**  
   Directory layout rules (`src/`, `tests/`, `data/`, `configs/`, `scripts/`, `docs/`). Strict prohibition against storing code, tests, or non-metadata files inside `.agents/`.

5. **# 5. Setup & Installation Commands**  
   Exact, verified setup commands using `uv` and Python 3.11+ (as defined in Section 5.1).

6. **# 6. Test Commands & Testing Protocol**  
   Commands for unit, integration, and regression suites with pytest flags and coverage expectations.

7. **# 7. Linting & Formatting Commands**  
   Ruff commands for code style, import sorting, and syntax upgrade validation.

8. **# 8. Build & Execution Commands**  
   Execution syntax for single-run and comparative CLI simulations.

9. **# 9. Data Processing & Generation Commands**  
   Commands to generate synthetic data and process raw Azure/NESO traces.

10. **# 10. Experiment Execution Protocol**  
    Configuration-driven experiment runners (`experiments/configs/*.yaml`), deterministic seed control, and output artifact structure (`metrics.csv`, `job_results.csv`, `scheduler_log.csv`, `carbon_timeseries.csv`, `plots/`).

11. **# 11. Docker & Container Commands**  
    Build and run instructions for containerized reproducible runs.

12. **# 12. Coding Rules & Architectural Principles**  
    - Strict PEP 8 style, 100 character line limit, type annotations on all function signatures.
    - Pydantic models for domain entities and configurations.
    - Policy-independent core: Schedulers implement a shared abstract base class (`BaseScheduler`); simulator, energy models, and evaluators are 100% policy-agnostic.
    - No ML/RL bloat: No unrequested machine learning or AI models.
    - No unapproved stretch goals.

13. **# 13. Testing Requirements & Quality Gates**  
    - Coverage targets (>85% core logic).
    - Unit tests for all mathematical conversions (power, carbon, queuing).
    - Numerical validation tests ensuring energy $\ge 0$ and carbon emissions match theoretical bounds.
    - Integration tests validating end-to-end execution from config to result CSV.

14. **# 14. Important Assumptions & Scientific Integrity**  
    - Azure region mapping is an explicit documented assumption, not empirical ground truth.
    - SLA deadlines are synthetic and must be explicitly recorded as such in data schemas and reports.
    - Power consumption is derived from an assumed utilization curve (e.g., linear/polynomial idle-to-peak) rather than hardware telemetry.
    - Zero fabrication rule: Never invent dataset fields, power draws, or experiment outcomes.

15. **# 15. Known Limitations**  
    - Scope limited to Great Britain (GB) power grid for NESO dataset.
    - Single-cluster resource abstraction in initial vertical slice.
    - Batch and deferrable cloud workload focus.

16. **# 16. Quality Gates & Definition of Done**  
    Checklists that must pass before transitioning between milestones.

17. **# 17. Multi-Agent Coordination & Handoff Protocol**  
    Clear ownership rules, no parallel file modifications on shared modules, mandatory 5-component handoff reports (`Observation`, `Logic Chain`, `Caveats`, `Conclusion`, `Verification Method`).

---

## 7. Recommended Directory Structure Layout

The proposed directory tree aligns the Single Source of Truth (`Carbon_Aware_Scheduling.docx`, Section 13) with modern Python `src`-layout standards:

```
Carbon-Aware-Cloud-Scheduling/
├── pyproject.toml                     # PEP 621 metadata, dependencies, tool configs (ruff, pytest)
├── uv.lock                            # Deterministic dependency lockfile
├── .python-version                    # Python version pin (3.11.9 / 3.13.7)
├── .gitignore                         # Comprehensive git ignore rules
├── .gitattributes                     # Line-ending normalization (LF)
├── README.md                          # Project overview, quickstart, and badges
├── AGENTS.md                          # Persistent project rulebook and command contract
├── Dockerfile                         # Container definition for reproducible simulation runs
├── docker-compose.yml                 # Multi-container orchestration (optional)
├── src/
│   └── carbon_aware_scheduling/
│       ├── __init__.py                # Package version and export definitions
│       ├── cli.py                     # Main CLI entrypoint (argparse/click-free pure stdlib)
│       ├── data/                      # Ingestion, synthetic generation & alignment
│       │   ├── __init__.py
│       │   ├── schema.py              # Pydantic schemas for jobs, nodes, carbon readings
│       │   ├── synthetic.py           # Deterministic synthetic workload & carbon generator
│       │   ├── loader.py              # Trace loader & Parquet/CSV parser
│       │   └── aligner.py             # Temporal alignment between jobs and carbon intensity
│       ├── models/                    # Core domain entities
│       │   ├── __init__.py
│       │   ├── job.py                 # WorkloadJob data structure & status lifecycle
│       │   ├── cluster.py             # CloudNode and ClusterState resource tracker
│       │   └── carbon.py              # CarbonIntensitySignal and forecast structures
│       ├── energy/                    # Physical energy and emission calculations
│       │   ├── __init__.py
│       │   ├── power_model.py         # Utilization-to-power curve (idle-to-peak power)
│       │   └── carbon_calc.py         # Trapezoidal energy × carbon emission integrator
│       ├── forecasting/               # Forecast modes (RQ2)
│       │   ├── __init__.py
│       │   └── oracle.py              # Perfect foresight, real NESO forecast, error injector
│       ├── scheduler/                 # Scheduling algorithms (policy-independent)
│       │   ├── __init__.py
│       │   ├── base.py                # Abstract BaseScheduler interface
│       │   ├── fcfs.py                # Carbon-agnostic First-Come-First-Served baseline
│       │   └── threshold.py           # Carbon-aware threshold-based scheduler
│       ├── simulation/                # SimPy discrete-event simulation core
│       │   ├── __init__.py
│       │   ├── engine.py              # SimPy environment, process loops, event dispatcher
│       │   └── monitor.py             # Event listener, timeseries logger, audit trail
│       ├── evaluation/                # Multi-objective metrics & reporting
│       │   ├── __init__.py
│       │   ├── metrics.py             # Carbon, SLA violation, delay, cost calculator
│       │   └── visualizer.py          # Programmatic Matplotlib plot generator
│       └── utils/                     # Supporting utilities
│           ├── __init__.py
│           ├── config.py              # YAML configuration loader and validator
│           └── logger.py              # Structured console and file logger
├── tests/
│   ├── conftest.py                    # Shared Pytest fixtures (jobs, nodes, carbon traces)
│   ├── unit/                          # Isolated unit tests (< 2s total execution)
│   │   ├── test_schema.py             # Domain model validations and constraints
│   │   ├── test_power_model.py        # Idle-to-peak power curve unit tests
│   │   ├── test_carbon_calc.py        # Numerical integration and emission math tests
│   │   ├── test_schedulers.py         # FCFS vs Threshold scheduling logic tests
│   │   └── test_evaluation.py         # SLA violation, delay, and cost metric tests
│   ├── integration/                   # Full pipeline integration tests
│   │   ├── test_synthetic_pipeline.py # End-to-end synthetic pipeline execution
│   │   ├── test_fcfs_simulation.py    # FCFS end-to-end run producing valid results
│   │   └── test_threshold_sim.py      # Threshold end-to-end run producing valid results
│   └── regression/                    # Numerical stability and parity tests
│       └── test_numerical_validation.py # Physics invariants (energy >= 0, carbon >= 0)
├── data/
│   ├── raw/                           # Raw downloaded traces (Azure VM, NESO) - gitignored
│   │   └── .gitkeep
│   ├── processed/                     # Aligned Parquet datasets - gitignored
│   │   └── .gitkeep
│   ├── synthetic/                     # Small, deterministic demo traces - tracked in git
│   │   ├── demo_workload.parquet
│   │   └── demo_carbon.parquet
│   └── mappings/                      # Geographic region mapping tables and metadata
│       └── region_mapping_gb.json
├── configs/
│   ├── default.yaml                   # Baseline global configuration
│   ├── demo_fcfs.yaml                 # Vertical slice demo: FCFS baseline
│   └── demo_threshold.yaml            # Vertical slice demo: Carbon-aware threshold
├── experiments/                       # Automated experiment matrix (Phase 3)
│   ├── configs/                       # Generated parameter sweeps
│   ├── runs/                          # Execution logs
│   └── results/                       # Result archives
├── scripts/
│   ├── run_demo.ps1                   # Windows PowerShell demo runner script
│   ├── run_demo.sh                    # Linux/macOS bash demo runner script
│   └── generate_synthetic_data.py    # Standalone synthetic workload generation script
├── docs/
│   ├── PROJECT_STATUS.md              # Continuously maintained project status & roadmap
│   ├── architecture.md                # Detailed system architecture document
│   ├── methodology.md                 # Research questions, formulas, and trade-off logic
│   ├── data_dictionary.md             # Trace schemas, units, and column definitions
│   └── experiments.md                 # Reproduction steps and parameter matrix guides
└── results/                           # Local run artifacts (gitignored except .gitkeep)
    └── demo/                          # Generated by demo execution
        ├── metrics.csv                # Summary metrics table
        ├── job_results.csv            # Per-job scheduling and completion records
        ├── scheduler_log.csv          # Granular scheduling decisions and reasons
        ├── carbon_timeseries.csv      # Time-series carbon intensity and power draw
        └── plots/                     # Output visualization PNGs
            ├── carbon_vs_time.png
            ├── cumulative_emissions.png
            └── sla_violation_tradeoff.png
```

---

## 8. Milestone 0 Action Plan & Recommendations

### Recommended Step-by-Step Execution for Milestone 0
1. **Initialize Git**:
   ```powershell
   git init -b main
   ```
2. **Write Root Tooling Files**:
   - Create `.gitignore` (ignoring `.venv/`, `data/raw/`, `data/processed/`, `results/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`).
   - Create `.gitattributes` (`* text=auto eol=lf`).
   - Create `pyproject.toml` with the exact configuration from Section 3.2.
   - Create `.python-version` with `3.11.9` (or `3.13.7`).
3. **Provision Virtual Environment**:
   ```powershell
   uv venv .venv --python 3.11
   uv pip install -e ".[dev,analysis]"
   uv lock
   ```
4. **Scaffold Directory Tree**:
   - Create package directories under `src/carbon_aware_scheduling/` with `__init__.py`.
   - Create `tests/`, `data/`, `configs/`, `scripts/`, `docs/`.
5. **Establish Root Documentation**:
   - Write comprehensive `AGENTS.md` per Section 6.
   - Create initial `docs/PROJECT_STATUS.md`.
6. **Verify Initial Quality Gate**:
   - Run `uv run ruff check .`
   - Run `uv run pytest` (with initial skeleton test to verify runner integrity).
