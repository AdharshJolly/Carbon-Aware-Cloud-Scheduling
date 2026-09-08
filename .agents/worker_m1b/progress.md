# Progress — Milestone 1B (Energy & Carbon Engines)

Last visited: 2026-09-07T06:12:30Z

## Status: COMPLETE

### Completed Steps
1. Initialized DISPATCH.md and BRIEFING.md.
2. Read prerequisite documents: ORIGINAL_REQUEST.md, PROJECT.md, AGENTS.md, arch_report.md (§3.4 & §3.5).
3. Inspected codebase state and existing models/tests.
4. Applied 3 advisory refinements to domain models:
   - `carbon_trace.py`: Fixed `end_idx` calculation to prevent overshooting lookahead horizon.
   - `task.py`: Added `1e-9` epsilon tolerance in `is_sla_breached` property.
   - `node.py`: Added exact zero reset for `cpu_allocated` and `memory_allocated` when `active_tasks` is empty.
5. Implemented `src/carbon_aware_scheduling/energy/power_model.py`:
   - `calculate_node_power` (linear and polynomial curves).
   - `calculate_cluster_power` (aggregate cluster power).
   - `calculate_task_power` (dynamic attributable power excluding idle baseline).
   - `calculate_interval_energy` (energy in kWh).
   - `calculate_interval_energy_joules` (energy in Joules).
   - Helper conversion functions: `joules_to_kwh`, `kwh_to_joules`, and constants.
6. Implemented `src/carbon_aware_scheduling/energy/carbon_calc.py`:
   - `calculate_interval_emissions` (gCO2e from kWh and gCO2e/kWh).
   - `calculate_cumulative_emissions` (cumulative sum across telemetry records with schema key fallback).
   - `calculate_carbon_savings` (relative percentage reduction with division-by-zero protection).
7. Implemented clean public re-exports in `src/carbon_aware_scheduling/energy/__init__.py`.
8. Implemented comprehensive test suite in `tests/unit/test_energy.py` (30 test cases).
9. Verified code formatting and linting:
   - `uv run ruff check .` -> All checks passed!
   - `uv run ruff format --check .` -> All checks passed!
10. Executed full test suite:
    - `uv run pytest tests/unit/test_energy.py -v` -> 30 passed in 0.51s
    - `uv run pytest tests/unit/ -v` -> 72 passed in 2.18s
    - `uv run pytest` -> 98 passed, 91 skipped in 2.98s
    - `uv run pytest --cov=carbon_aware_scheduling.energy` -> 100% coverage
11. Updated BRIEFING.md and wrote 5-component handoff report in `handoff.md`.
