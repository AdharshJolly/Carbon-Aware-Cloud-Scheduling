## 2026-09-07T05:29:23Z

You are the Worker for Milestone 0 (Project Skeleton, Tooling & AGENTS.md Bootstrap).
Your Working Directory: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/worker_m0

MANDATORY FIRST STEP:
Read D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/ORIGINAL_REQUEST.md in full before starting work.
Also read:
- D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/PROJECT.md
- D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/explorer_env_p0/env_report.md

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

SCOPE & EXCLUSIVE FILE OWNERSHIP:
You exclusively own and will create:
- pyproject.toml
- .gitignore
- .gitattributes
- .python-version
- AGENTS.md (Root-level persistent rulebook)
- docs/PROJECT_STATUS.md
- Directory scaffolding: src/carbon_aware_scheduling/ and all subpackages with __init__.py
- tests/ directory structure, conftest.py, tests/unit/test_skeleton.py
- configs/default.yaml
- data/ directory structure (.gitkeep placeholders)

TASK DETAILS:
1. Initialize git repository if not already initialized (`git init -b main`).
2. Create `.gitignore`, `.gitattributes`, and `.python-version` (specifying 3.11).
3. Create `pyproject.toml` using `hatchling` build backend per Section 3.2 of `env_report.md` with core dependencies (simpy, pydantic, pandas, numpy, matplotlib, pyyaml, pyarrow) and dev dependencies (pytest, pytest-cov, ruff).
4. Scaffold the `src/` layout:
   - `src/carbon_aware_scheduling/__init__.py`
   - `src/carbon_aware_scheduling/data/__init__.py`
   - `src/carbon_aware_scheduling/models/__init__.py`
   - `src/carbon_aware_scheduling/energy/__init__.py`
   - `src/carbon_aware_scheduling/scheduler/__init__.py`
   - `src/carbon_aware_scheduling/simulation/__init__.py`
   - `src/carbon_aware_scheduling/evaluation/__init__.py`
   - `src/carbon_aware_scheduling/utils/__init__.py`
5. Scaffold `tests/` with `conftest.py`, `tests/unit/test_skeleton.py` (a basic import and environment test), `tests/integration/`, and `tests/regression/`.
6. Scaffold `data/raw/`, `data/processed/`, `data/synthetic/`, `data/mappings/`, `configs/`, `scripts/`, `docs/`.
7. Provision virtual environment:
   Run `uv venv .venv --python 3.11` (or `uv venv` if Python 3.11 is detected) and `uv pip install -e ".[dev,analysis]"`. Run `uv lock` if needed.
8. Create comprehensive root `AGENTS.md` per Requirement 3 of `ORIGINAL_REQUEST.md` and Section 6 of `env_report.md`. It must contain all 17 required sections, exact verified commands, coding rules, assumptions, and quality gates. Do not document fictional commands.
9. Create `docs/PROJECT_STATUS.md` per Requirement 14 of `ORIGINAL_REQUEST.md`.
10. Run verification commands:
    - `uv run ruff check .`
    - `uv run pytest`
    Verify that linting passes and pytest executes cleanly.

DELIVERABLE:
Write your handoff report to:
`D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/worker_m0/handoff.md`
Update your progress in:
`D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/worker_m0/progress.md`

When done, send a message to parent with your handoff summary, commands executed, and verification output.
