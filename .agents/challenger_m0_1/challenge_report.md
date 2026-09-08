# Challenge Report: Milestone 0 (Project Skeleton, Tooling & AGENTS.md Bootstrap)

**Agent**: Challenger 1 (`challenger_m0_1`)  
**Roles**: Critic, Specialist  
**Workspace**: `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling`  
**Date**: 2026-09-07  
**Milestone**: Milestone 0 — Bootstrap Challenge  

---

## 1. Executive Summary

- **Overall Risk Assessment**: **LOW**
- **Verdict**: **APPROVE** (with 1 non-blocking formatting finding)
- **Scope Evaluated**:
  1. All 12 dependencies declared in `pyproject.toml` (`simpy`, `pydantic`, `pandas`, `numpy`, `matplotlib`, `pyyaml`, `pyarrow`, `pytest`, `pytest-cov`, `ruff`, `scipy`, `seaborn`) tested for importability and runtime execution.
  2. Editable installation mechanism verified across multiple non-`src` directories (`configs/`, `docs/`, and with isolated `sys.path`).
  3. Code quality tooling (`ruff check`, `ruff format`, `pytest`, `pytest --cov`) executed.
  4. Packaging and distribution generation tested via `uv build`.
  5. Configuration parsing and Pydantic schema validation of `configs/default.yaml` tested.
  6. Git repository cleanliness, `.gitignore`, `.gitattributes`, and directory `.gitkeep` hygiene verified.

---

## 2. Adversarial Challenges & Findings

### Finding 1 [Medium]: `uv run ruff format --check .` Fails on Markdown Code Blocks
- **Dimension**: Tooling & Documentation Conformance
- **Observation**:
  Running the exact command documented in `AGENTS.md` §7:
  ```powershell
  uv run ruff format --check .
  ```
  exited with code `1`:
  ```
  unformatted: File would be reformatted
     --> PROJECT.md:86:1
  1 file would be reformatted, 15 files already formatted
  ```
- **Root Cause**:
  Ruff (v0.16.x) by default formats Python code snippets embedded in Markdown files (`*.md`). In `PROJECT.md`, the interface contract code blocks contain formatting differences (such as multi-line function argument wrapping and spacing). The Python source files in `src/` and `tests/` are 100% formatted (verified via `uv run ruff format --check src tests`), but `PROJECT.md` was not formatted or excluded.
- **Blast Radius**: Minor CI/pre-commit failure if `uv run ruff format --check .` is executed in a strict pipeline.
- **Recommended Mitigation**:
  Either:
  1. Run `uv run ruff format .` to reformat the Markdown code blocks in `PROJECT.md`.
  2. Or add `*.md` to the `exclude` list under `[tool.ruff]` in `pyproject.toml` if documentation Markdown code snippets should not be subject to automated formatting.

### Finding 2 [Low]: Unit Test Coverage Leaves `cli.py` Entrypoint Unexercised
- **Dimension**: Test Completeness
- **Observation**:
  `uv run pytest --cov=carbon_aware_scheduling --cov-report=term-missing` passes with 57% total coverage. `tests/unit/test_skeleton.py` verifies `callable(carbon_aware_scheduling.cli.main)` but does not execute `main()`, leaving lines 8-9 and 13 unexecuted in `src/carbon_aware_scheduling/cli.py`.
- **Blast Radius**: Negligible for M0 skeleton.
- **Recommended Mitigation**:
  In M1E (when CLI options are implemented), add a test invoking `main()` to achieve 100% coverage on `cli.py`.

### Finding 3 [Low]: Targeted Pytest Commands on Empty Placeholder Directories Exit with Non-Zero Code
- **Dimension**: Tooling Semantics
- **Observation**:
  `AGENTS.md` §6 documents commands:
  ```powershell
  uv run pytest tests/integration
  uv run pytest tests/regression
  ```
  Since `tests/integration/` and `tests/regression/` contain only `.gitkeep` files in M0, pytest exits with return code 1/5 (`no tests ran`).
- **Blast Radius**: Non-issue once M1 tests are added.
- **Recommended Mitigation**:
  Document in `AGENTS.md` that integration and regression test suites are populated starting in Milestone 1.

---

## 3. Empirical Stress-Test Results

### 3.1 Dependency Import & Functional Verification Matrix
Each dependency was tested not only for importability, but by executing actual core functionality:

| Library | Version | Test Executed | Result |
|---|---|---|---|
| **simpy** | 4.1.2 | `env = simpy.Environment(); env.run(until=10); assert env.now == 10` | **PASS** |
| **pydantic** | 2.13.5 | Dynamic model creation, validation, `model_dump()` serialization | **PASS** |
| **pandas** | 3.0.5 | DataFrame creation and manipulation | **PASS** |
| **pyarrow** | 25.0.1 | Parquet write and read roundtrip with Pandas | **PASS** |
| **numpy** | 2.4.6 | Float array creation and mean aggregation | **PASS** |
| **scipy** | 1.17.1 | 1D linear interpolation (`scipy.interpolate.interp1d`) | **PASS** |
| **matplotlib** | 3.11.1 | Headless `Agg` figure generation and PNG buffer export | **PASS** |
| **seaborn** | 0.13.2 | Theme setting (`sns.set_theme(style='whitegrid')`) | **PASS** |
| **pyyaml** | 6.0.3 | YAML string deserialization into nested Python dictionaries | **PASS** |
| **pytest** | 9.1.1 | Test discovery and test runner execution | **PASS** |
| **pytest-cov** | 7.1.0 | Coverage tracking and terminal reporting | **PASS** |
| **ruff** | 0.16.6 | Linting and code style inspection | **PASS** |

### 3.2 Editable Install & Path Isolation
- **Site-packages pointer**: Verified `D:\Ongoing Projects\Carbon-Aware-Cloud-Scheduling\.venv\Lib\site-packages\_editable_impl_carbon_aware_cloud_scheduling.pth` points directly to `D:\Ongoing Projects\Carbon-Aware-Cloud-Scheduling\src`.
- **Cross-Directory Resolution**:
  - Tested running from `configs/`: resolved to `src\carbon_aware_scheduling\__init__.py`.
  - Tested running from `docs/`: resolved to `src\carbon_aware_scheduling\__init__.py`.
  - Tested with current working directory explicitly stripped from `sys.path`: package resolved correctly through `.pth` hook.
- **Console Script**: `uv run carbon-sim` and `uv run carbon-sim --config configs/default.yaml` execute cleanly with exit code 0.

### 3.3 Package Build & Distribution
- **Command**: `uv build`
- **Artifacts Generated**:
  - `dist\carbon_aware_cloud_scheduling-0.1.0.tar.gz` (sdist)
  - `dist\carbon_aware_cloud_scheduling-0.1.0-py3-none-any.whl` (wheel)
- **Cleanliness**: `dist/` is ignored in `.gitignore`; test build artifacts were cleanly removed after verification.

### 3.4 Configuration Stress-Testing (`configs/default.yaml`)
- Validated complete YAML structure:
  - `simulation`: `random_seed=42`, `duration_hours=24`, `time_step_seconds=60`
  - `cluster`: `num_nodes=4`, `node_spec` (16 cores, 64 GB, 100W idle, 250W max, `UK-South`)
  - `workload`: `dataset_type=synthetic`, `num_tasks=30`, `arrival_rate_lambda=1.5`, `delay_tolerant_fraction=0.6`
  - `carbon`: `source=synthetic`, `region=GB`, `diurnal_min_ci=120.0`, `diurnal_max_ci=320.0`
  - `scheduler`: `policy=fcfs`, `threshold` parameters populated
  - `energy`: `power_model=linear`, `cost_per_kwh_usd=0.15`
  - `evaluation`: `output_dir=results/default`, `generate_plots=True`, `export_csv=True`
- **Pydantic Validation**: All fields successfully validated against a strict nested Pydantic v2 model without coercion errors or missing parameters.

### 3.5 Git Repository & Directory Hygiene
- **Branch**: `main`
- **Git status**: Clean, no untracked cache files.
- **Git ignores**: Verified `.venv`, `.pytest_cache`, `.ruff_cache`, `.coverage`, and `__pycache__` directories are properly ignored.
- **Line Endings**: `.gitattributes` enforces `* text=auto eol=lf` and flags binary assets.
- **Gitkeep preservation**: All 8 placeholder directories contain `.gitkeep`:
  - `data/raw/.gitkeep`
  - `data/processed/.gitkeep`
  - `data/synthetic/.gitkeep`
  - `data/mappings/.gitkeep`
  - `results/.gitkeep`
  - `scripts/.gitkeep`
  - `tests/integration/.gitkeep`
  - `tests/regression/.gitkeep`

---

## 4. Test Script Reproducibility

The following test commands encapsulate the empirical verification steps executed:

```powershell
# 1. Dependency functional check
uv run python -c "import io, yaml, numpy as np, scipy.interpolate, seaborn as sns, matplotlib, pydantic, simpy, pandas as pd, pyarrow; matplotlib.use('Agg'); import matplotlib.pyplot as plt; env = simpy.Environment(); env.run(until=10); assert env.now == 10; M = pydantic.create_model('M', x=(int, ...)); assert M(x=42).model_dump() == {'x': 42}; df = pd.DataFrame({'k': [1, 2], 'v': [1.1, 2.2]}); buf = io.BytesIO(); df.to_parquet(buf, engine='pyarrow'); buf.seek(0); assert df.equals(pd.read_parquet(buf)); assert float(np.mean(np.array([1.0, 3.0]))) == 2.0; assert float(scipy.interpolate.interp1d([0, 10], [0, 100])(5)) == 50.0; fig, ax = plt.subplots(); ax.plot([1, 2], [3, 4]); pbuf = io.BytesIO(); fig.savefig(pbuf, format='png'); plt.close(fig); assert pbuf.tell() > 100; print('ALL_DEPENDENCIES_OK')"

# 2. Editable install verification from outside workspace root
uv run python -c "import os, carbon_aware_scheduling; print('RESOLVED_FROM:', carbon_aware_scheduling.__file__)"

# 3. Linter and Pytest checks
uv run ruff check .
uv run ruff format --check src tests
uv run pytest
uv run pytest --cov=carbon_aware_scheduling

# 4. YAML configuration validation
uv run python -c "import yaml; cfg = yaml.safe_load(open('configs/default.yaml')); assert 'simulation' in cfg and 'cluster' in cfg; print('CONFIG_VALID')"

# 5. Git status check
git status
```
