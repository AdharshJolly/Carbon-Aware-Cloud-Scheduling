# Challenge Report: Milestone 0 Environment & Command Reproducibility

**Agent**: Challenger 2 (`challenger_m0_2`)  
**Workspace Root**: `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling`  
**Date**: 2026-09-07  
**Target Milestone**: Milestone 0 (Project Skeleton, Tooling & AGENTS.md Bootstrap)  
**Assigned Role**: Empirical Challenger (critic, specialist)  

---

## Challenge Summary

**Overall risk assessment**: **MEDIUM**

The foundational bootstrap implemented in Milestone 0 is technically sound in its core setup: Python 3.11.9 runtime aligns with `.python-version`, dependency resolution via `uv` is fully locked and consistent, `uv run ruff check .` passes with zero violations, 5 unit tests pass cleanly in `tests/unit/test_skeleton.py`, and `.gitignore` effectively blocks `.venv/`, `.pytest_cache/`, `__pycache__/`, `data/raw/*`, and `results/*` while preserving essential `.gitkeep` directory anchors.

However, strict empirical execution of the commands documented in `AGENTS.md` revealed that **four commands documented as functioning commands fail or reference non-existent files**:
1. `uv run ruff format --check .` fails with exit code 1 because Ruff scans Python snippets in `PROJECT.md` which require reformatting.
2. `uv run pytest tests/integration` fails with exit code 1 because pytest returns exit code 5 ("no tests ran") when invoked on an empty test directory.
3. `uv run pytest tests/regression` fails with exit code 1 for the identical reason.
4. `uv run python -m carbon_aware_scheduling.cli --compare configs/demo_fcfs.yaml configs/demo_threshold.yaml --out-dir results/demo` references two nonexistent configuration files (`configs/demo_fcfs.yaml` and `configs/demo_threshold.yaml`) and unsupported CLI flags, violating the rule: *"Do not create fictional commands in AGENTS.md. Only document commands that actually work in the repository."*

---

## Challenges

### [High] Challenge 1: `uv run ruff format --check .` Fails on Markdown Codeblocks

- **Assumption challenged**: AGENTS.md Section 7 states that `uv run ruff format --check .` checks formatting compliance across the workspace.
- **Attack scenario**: An agent or CI pipeline executes `uv run ruff format --check .` directly from the workspace root.
- **Empirical observation**:
  ```powershell
  uv run ruff format --check .
  # Output:
  # unformatted: File would be reformatted
  #    --> PROJECT.md:86:1
  # 1 file would be reformatted, 15 files already formatted
  # Process exited with code 1
  ```
- **Blast radius**: Any automated build or developer running the check command encounters an immediate exit code 1 failure. Running the autofix (`uv run ruff format .`) mutates `PROJECT.md`.
- **Mitigation**:
  1. Either exclude markdown files from ruff formatting in `pyproject.toml` (e.g., extend `tool.ruff.exclude` or format docstring/markdown settings),
  2. Or format `PROJECT.md` so that `uv run ruff format --check .` passes cleanly,
  3. Or scope the AGENTS.md command to Python directories: `uv run ruff format --check src tests`.

---

### [Medium] Challenge 2: Test Subdirectory Commands Fail with Pytest Exit Code 1

- **Assumption challenged**: AGENTS.md Section 6 documents `uv run pytest tests/integration` and `uv run pytest tests/regression` as independent test execution commands.
- **Attack scenario**: A contributor or test harness invokes `uv run pytest tests/integration` or `uv run pytest tests/regression`.
- **Empirical observation**:
  ```powershell
  uv run pytest tests/integration
  # Output:
  # collecting ... collected 0 items
  # ============================ no tests ran in 0.05s ============================
  # Process exited with code 1
  ```
  ```powershell
  uv run pytest tests/regression
  # Output:
  # collecting ... collected 0 items
  # ============================ no tests ran in 0.04s ============================
  # Process exited with code 1
  ```
- **Blast radius**: Test commands documented in the authoritative rulebook fail with non-zero exit codes during normal execution in Milestone 0.
- **Mitigation**:
  1. Add a placeholder test in `tests/integration/test_placeholder.py` and `tests/regression/test_placeholder.py` (e.g., verifying directory existence or marked with `@pytest.mark.skip`), OR
  2. Add `empty_parameter_set_mark` or configure pytest flags, OR
  3. Explicitly annotate in AGENTS.md Section 6 that `tests/integration` and `tests/regression` activate in Milestone 1B/1C/1D when those suites are created.

---

### [Medium] Challenge 3: Documented Comparative CLI Command References Missing Files

- **Assumption challenged**: AGENTS.md Section 8 documents:
  `uv run python -m carbon_aware_scheduling.cli --compare configs/demo_fcfs.yaml configs/demo_threshold.yaml --out-dir results/demo`
  as an active build/execution command.
- **Attack scenario**: A user or automated script runs the comparative evaluation command expecting it to compare FCFS and Threshold policies.
- **Empirical observation**:
  1. Neither `configs/demo_fcfs.yaml` nor `configs/demo_threshold.yaml` exists in the repository (`Test-Path` returns `False`).
  2. `src/carbon_aware_scheduling/cli.py` has no argument parsing logic (`sys.argv` is unparsed, simply returning `"Carbon-Aware Cloud Resource Scheduling Platform CLI"`).
  3. `PROJECT.md` line 37 confirms that comparative evaluation is scheduled for **Milestone 1E**.
- **Blast radius**: Violates AGENTS.md line 82: *"Do not create fictional commands in AGENTS.md. Only document commands that actually work in the repository."*
- **Mitigation**:
  In AGENTS.md Section 8, comment out or mark this command as planned:
  ```powershell
  # Run comparative evaluation (Planned for Milestone 1E)
  # uv run python -m carbon_aware_scheduling.cli --compare configs/demo_fcfs.yaml configs/demo_threshold.yaml --out-dir results/demo
  ```

---

### [Low] Challenge 4: Docker Build Command Documented Without Dockerfile

- **Assumption challenged**: AGENTS.md Section 11 documents `docker build -t carbon-aware-scheduling:latest .`.
- **Attack scenario**: A user executes the docker command.
- **Empirical observation**: `Dockerfile` does not exist at workspace root (`Test-Path Dockerfile` returned `False`).
- **Blast radius**: Users attempting containerized execution encounter `Cannot find Dockerfile: default Dockerfile does not exist`.
- **Mitigation**: Annotate Docker commands as `# Planned for Milestone 4` or add a minimal `Dockerfile`.

---

## Stress Test Results

| # | Command / Scenario | Expected Behavior | Actual Behavior | Status |
|---|---|---|---|---|
| **1** | Python Version: `uv run python -c "import sys; print(sys.version_info >= (3, 11))"` | Returns `True` (Python >= 3.11) | Returned `True` (`3.11.9`) | **PASS** |
| **2** | `.python-version` Check: verify file matches venv | Version string `3.11` | Matched `3.11` | **PASS** |
| **3** | Git Ignore: `.venv/dummy.txt` | Ignored by git | Ignored by `.gitignore:30:.venv/` | **PASS** |
| **4** | Git Ignore: `.pytest_cache/dummy.txt` | Ignored by git | Ignored by `.gitignore:36:.pytest_cache/` | **PASS** |
| **5** | Git Ignore: `src/.../__pycache__/dummy.pyc` | Ignored by git | Ignored by `.gitignore:2:__pycache__/` | **PASS** |
| **6** | Git Ignore: `results/dummy.csv` | Ignored by git | Ignored by `.gitignore:54:results/*` | **PASS** |
| **7** | Git Ignore: `data/raw/dummy.parquet` | Ignored by git | Ignored by `.gitignore:48:data/raw/*` | **PASS** |
| **8** | Git Retention: `results/.gitkeep` | Tracked by git | Staged by `git add --dry-run` | **PASS** |
| **9** | Git Retention: `data/raw/.gitkeep` | Tracked by git | Staged by `git add --dry-run` | **PASS** |
| **10** | Sec 5: `uv venv .venv --python 3.11` | Creates virtualenv | Verified CPython 3.11.9 venv | **PASS** |
| **11** | Sec 5: `.venv\Scripts\Activate.ps1` | Activates venv | Verified executable points to .venv | **PASS** |
| **12** | Sec 5: `uv pip install -e ".[dev,analysis]"` | Installs editable pkg | 32 packages installed, exit code 0 | **PASS** |
| **13** | Sec 5: `uv lock --check` | Lockfile synchronized | Synchronized in 2ms, exit code 0 | **PASS** |
| **14** | Sec 6: `uv run pytest` | All tests pass | 5/5 passed in 2.29s, exit code 0 | **PASS** |
| **15** | Sec 6: `uv run pytest tests/unit` | Unit tests pass | 5/5 passed in 2.39s, exit code 0 | **PASS** |
| **16** | Sec 6: `uv run pytest tests/integration` | Runs integration tests | **Exit code 1** (`no tests ran in 0.05s`) | **FAIL** |
| **17** | Sec 6: `uv run pytest tests/regression` | Runs regression tests | **Exit code 1** (`no tests ran in 0.04s`) | **FAIL** |
| **18** | Sec 6: `uv run pytest --cov=...` | Computes coverage | 5 passed, 57% skeleton coverage, exit code 0 | **PASS** |
| **19** | Sec 7: `uv run ruff check .` | Lint checks pass | `All checks passed!`, exit code 0 | **PASS** |
| **20** | Sec 7: `uv run ruff check --fix .` | Safe fixes pass | `All checks passed!`, exit code 0 | **PASS** |
| **21** | Sec 7: `uv run ruff format --check .` | Formatting check passes | **Exit code 1** (`PROJECT.md` unformatted) | **FAIL** |
| **22** | Sec 7: `uv run ruff format --check src tests` | Python files pass format | 11 files passed cleanly, exit code 0 | **PASS** |
| **23** | Sec 8: `uv run python -m carbon_aware_scheduling.cli --config configs/default.yaml` | Runs CLI entrypoint | Prints CLI banner, exit code 0 | **PASS** |
| **24** | Sec 8: `uv run carbon-sim --config configs/default.yaml` | Runs console script | Prints CLI banner, exit code 0 | **PASS** |
| **25** | Sec 8: `uv run python -m ... --compare configs/demo_fcfs.yaml ...` | Executes comparison | **Fictional**: Missing config files, stub CLI | **FAIL** |

---

## Unchallenged Areas

- **Docker runtime execution**: Docker engine was verified available, but container build/run was not tested as no `Dockerfile` has been authored yet (planned for Phase 4).
- **Milestone 1 domain logic**: Schedulers, SimPy simulation loop, energy integrals, and carbon math are planned for Milestones 1A-1F and are not part of Milestone 0 scope.
