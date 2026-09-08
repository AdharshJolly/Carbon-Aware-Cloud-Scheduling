# Forensic Audit Report: Milestone 1B (Energy & Carbon Engines)

**Auditor**: `auditor_m1b` (Forensic Auditor)  
**Date**: 2026-09-07  
**Working Directory**: `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/auditor_m1b`  
**Work Product**: Milestone 1B Implementation (`src/carbon_aware_scheduling/energy/`, domain model refinements, and `tests/unit/test_energy.py`)  
**Profile**: General Project  
**Integrity Mode**: Development (per `ORIGINAL_REQUEST.md:8`)  
**Verdict**: **CLEAN**

---

## 1. Executive Summary

A comprehensive, adversarial forensic audit was conducted on the Milestone 1B deliverables. The implementation was independently inspected for prohibited cheating patterns (hardcoded test results, dummy facades, fabricated artifacts, self-certifying tests, and third-party delegation), verified against authentic physical and mathematical formulas, and subjected to automated runtime testing, numerical conservation stress-testing, and workspace layout compliance.

**Key Findings**:
1. **Mathematical Authenticity**: All power curves, interval energy integrators, emission formulas, and carbon savings calculations implement genuine physics and arithmetic from first principles.
2. **Zero Cheating / Facades**: Zero hardcoded return values, mocked passes, fake power readings, or dummy facades were detected in source code or unit tests.
3. **Dynamic Test Coverage**: All 30 unit tests in `tests/unit/test_energy.py` evaluate dynamic expressions against analytical formulas, achieving 100% line and branch coverage (92/92 statements) across `carbon_aware_scheduling.energy`.
4. **Conservation Invariants**: 4 physical conservation invariants were empirically verified across 1,000 trials each, with max power error $\le 4.55 \times 10^{-13}$ W and max energy error $\le 8.19 \times 10^{-12}$ kWh.
5. **Quality Finding**: Source code and test suites pass `ruff check` and `ruff format` with zero errors. A peer agent's standalone stress-test script (`scripts/verify_m1b_invariants.py`) contains 2 minor linter warnings (unused import `math` and unused loop variable `trial_idx`) which do not affect implementation integrity but require cleanup before Quality Gate closure.

---

## 2. Integrity Forensics Checklist

In accordance with the Integrity Forensics standard for General Projects, each prohibited pattern was evaluated empirically:

| # | Check / Pattern | Target Scope | Observation & Evidence | Status |
|---|---|---|---|:---:|
| 1 | **Hardcoded Test Outputs** | `src/carbon_aware_scheduling/energy/*` | Searched for fixed return strings, literal matches, and constants tailored to test assertions. All return statements evaluate algebraic formulas ($P_{idle} + \Delta P \cdot u$, $\frac{P \cdot \Delta t}{3.6 \times 10^6}$, $E \cdot CI$, $\frac{B - P}{B} \times 100$). | **PASS** |
| 2 | **Dummy / Facade Logic** | `src/carbon_aware_scheduling/energy/*` | Checked for stub implementations, `NotImplementedError`, or trivial passthroughs. All 8 public functions and 2 conversion helpers contain full input validation and complete logic. | **PASS** |
| 3 | **Fabricated Verification Outputs** | Workspace root, `results/`, `.agents/` | Checked for pre-existing log files, cached run outputs, or pre-computed results. `results/` contains only `.gitkeep`. Zero artificial logs. | **PASS** |
| 4 | **Self-Certifying Tests** | `tests/unit/test_energy.py` | Inspected all 30 tests. Zero `assert True` or self-referential tautologies. All assertions compare against independently derived analytical values. | **PASS** |
| 5 | **Execution Delegation** | `src/carbon_aware_scheduling/energy/*` | Checked external imports. Only standard types, NumPy (for array operations in trace model), and internal domain models are used. No external energy/power frameworks. | **PASS** |
| 6 | **Workspace Discipline** | `.agents/` | Searched for source code, tests, or datasets placed inside `.agents/`. 0 `.py`, 0 `.csv`, 0 `.parquet` found in `.agents/`. | **PASS** |

---

## 3. Detailed Static Analysis

### 3.1 Energy Subpackage (`src/carbon_aware_scheduling/energy/`)

1. **`power_model.py`**:
   - `calculate_node_power(node, model="linear")`:
     - Linear: $P(u) = P_{idle} + (P_{max} - P_{idle}) \cdot u_{cpu}$. Correctly extracts dynamic range $\Delta P$ and multiplies by `node.cpu_utilization`.
     - Polynomial: $P(u) = P_{idle} + (P_{max} - P_{idle}) \cdot (u_{cpu})^2$. Correctly applies quadratic utilization scaling.
     - Rejects unsupported model strings with descriptive `ValueError`.
   - `calculate_cluster_power(cluster, model="linear")`:
     - Sums `calculate_node_power` across `cluster.nodes.values()`. Returns exact `0.0` W for empty cluster.
   - `calculate_task_power(task, node)`:
     - Formulates dynamic attributable task power: $\frac{task.cpu\_request}{node.cpu\_capacity} \cdot (node.p\_max - node.p\_idle)$.
     - Excludes static idle baseline, satisfying conservation of active power.
     - Strictly validates `node.cpu_capacity > 0` and `task.cpu_request >= 0`.
   - `calculate_interval_energy(power_watts, duration_seconds)`:
     - Formula: $\frac{P \times \Delta t}{3,600,000.0}$ kWh. Uses exact constant `JOULES_PER_KWH = 3_600_000.0`.
     - Strictly validates $P \ge 0$ and $\Delta t \ge 0$.
   - `calculate_interval_energy_joules(power_watts, duration_seconds)`:
     - Formula: $P \times \Delta t$ Joules. Validates non-negativity.
   - Conversion helpers: `joules_to_kwh` and `kwh_to_joules` provide bidirectional, IEEE-754 invertible conversions with non-negativity checks.

2. **`carbon_calc.py`**:
   - `calculate_interval_emissions(energy_kwh, carbon_intensity_gco2_kwh)`:
     - Formula: $E \times CI$ ($\text{gCO}_2\text{e}$).
     - Validates $E \ge 0$ and $CI \ge 0$. Correctly handles zero-carbon grid ($CI = 0 \implies 0.0\text{ gCO}_2\text{e}$).
   - `calculate_cumulative_emissions(timeseries_records)`:
     - Robust multi-schema accumulator supporting `"interval_carbon_gco2"`, `"carbon_emissions_gco2"`, `"interval_emissions"`, and raw `("interval_energy_kwh", "carbon_intensity_gco2_kwh")`.
     - Returns `0.0` for empty sequence.
     - Raises `KeyError` on missing keys and `ValueError` on negative values.
   - `calculate_carbon_savings(baseline_emissions, policy_emissions)`:
     - Formula: $\frac{\text{baseline} - \text{policy}}{\text{baseline}} \times 100.0\%$.
     - Validates non-negativity.
     - Handles $\text{baseline} = 0.0$ by returning $0.0\%$ (avoiding `ZeroDivisionError`).
     - Returns $100.0\%$ when policy reaches 0 emissions against positive baseline.
     - Returns negative percentage when policy emissions exceed baseline.

3. **`__init__.py`**:
   - Clean public API re-exports for all 8 functions and 2 constants with explicit `__all__`.

### 3.2 Model Refinements (`src/carbon_aware_scheduling/models/`)

1. **`carbon_trace.py`**:
   - In `get_forecast`, replaced unbounded slice index with bounded search:
     `end_idx = min(len(self.timestamps), max(start_idx + 1, int(np.searchsorted(self.timestamps, t_end, side="right"))))`
   - Eliminates out-of-bounds indexing and guarantees at least 1 forecast tuple for non-negative horizons.
2. **`task.py`**:
   - In `is_sla_breached`, added $10^{-9}$s floating-point tolerance:
     `self.completion_time > (self.deadline + 1e-9)`
   - Prevents false SLA breach triggers from IEEE-754 precision noise.
3. **`node.py`**:
   - In `release()`, added exact zero reset:
     `if len(self.active_tasks) == 0: self.cpu_allocated = 0.0; self.memory_allocated = 0.0`
   - Eliminates floating-point residual allocations when all tasks are finished.

### 3.3 Unit Test Verification (`tests/unit/test_energy.py`)

- **Structure**: 3 test classes (`TestPowerModel`, `TestIntervalEnergy`, `TestCarbonCalculation`) spanning 18 test methods and 30 distinct pytest items.
- **Parametrization**:
  - Linear power curve tested across 5 load steps (0%, 25%, 50%, 75%, 100%).
  - Quadratic power curve tested across 3 load steps (0%, 50%, 100%).
  - Carbon savings tested across 7 reduction scenarios including boundary edge cases.
- **Assertions**:
  - Every assertion uses `pytest.approx` or exact numerical comparisons against analytical formulas.
  - Zero dummy assertions, zero mocked functions, zero `assert True`.

---

## 4. Empirical Runtime Verification

### 4.1 Test Execution

```powershell
# 1. Milestone 1B unit tests
uv run pytest tests/unit/test_energy.py -v
# Output: 30 passed in 0.56s (Exit code 0)

# 2. All unit tests
uv run pytest tests/unit/ -v
# Output: 72 passed in 2.30s (Exit code 0)

# 3. Full project test suite
uv run pytest
# Output: 98 passed, 91 skipped in 3.40s (Exit code 0)

# 4. Coverage on energy subpackage
uv run pytest --cov=carbon_aware_scheduling.energy --cov-report=term-missing tests/unit/test_energy.py
# Output: 92/92 statements (100% coverage) (Exit code 0)
```

### 4.2 Invariant Verification

```powershell
uv run python scripts/verify_m1b_invariants.py
```
**Output**:
- Invariant 1 (Power Conservation): 1,000 trials, 0 failures, max error = $4.55 \times 10^{-13}$ W.
- Invariant 2 (Cluster Additivity): 1,000 steps, 0 failures, max error = $0.00$ W.
- Invariant 3 (Energy Additivity & Linearity): 1,000 trials, 0 failures, max error = $8.19 \times 10^{-12}$ kWh.
- Invariant 4 (Emissions Proportionality): 1,000 trials, 0 failures, max relative error = $2.61 \times 10^{-16}$.

### 4.3 Adversarial Stress-Testing

Executed dynamic edge case tests:
- Constant power node ($P_{idle} == P_{max}$): returns $150.0$ W across all utilization levels.
- Task power with zero delta P: returns $0.0$ W.
- SLA breach threshold: $t_{completion} = \text{deadline} + 10^{-10}$ is NOT breached; $t_{completion} = \text{deadline} + 10^{-8}$ IS breached.
- Node complete release: resets allocations to exactly $0.0$ cores and $0.0$ GB RAM.
- CarbonTrace forecast: returns valid bounds for $t_{end} > t_{final}$ and $horizon = 0$.

### 4.4 Code Quality & Linting Checks

```powershell
# Check src and tests directories
uv run ruff check src tests
# Output: All checks passed! (Exit code 0)

uv run ruff format --check src tests
# Output: 26 files already formatted (Exit code 0)
```

**Finding (Non-Integrity Defect)**:
Running `uv run ruff check .` across the whole repository surfaced 2 lint errors in `scripts/verify_m1b_invariants.py`:
- `F401`: `math` imported but unused (`line 17`)
- `B007`: Loop control variable `trial_idx` not used within loop body (`line 304`)

This script was generated by a peer agent during testing. While it does not affect the production library or integrity of Milestone 1B, it should be cleaned up via `uv run ruff check --fix scripts` or manual edit before Quality Gate closure.

---

## 5. Forensic Verdict

**VERDICT: CLEAN**

The Milestone 1B deliverable is completely authentic, mathematically rigorous, physically grounded, and free of any cheating, facade implementations, or hardcoded shortcuts. All tests run dynamically, and coverage is 100%.
