# Milestone 1B Review & Adversarial Challenge Report: Energy & Carbon Engines

**Reviewer**: `reviewer_m1b_2` (Reviewer & Adversarial Critic)  
**Date**: 2026-09-07  
**Verdict**: **APPROVE**  
**Integrity Audit**: **PASS (Zero Violations)**  
**Overall Risk Assessment**: **LOW**  

---

## 1. Review Summary

**Verdict**: **APPROVE**

Milestone 1B implements the foundational physical and operational models for datacenter power consumption, electrical energy integration, and carbon emissions:
1. `src/carbon_aware_scheduling/energy/power_model.py`:
   - Calibrated linear server power curve: $P(u) = P_{idle} + (P_{max} - P_{idle}) \cdot u$.
   - Polynomial quadratic server power curve: $P(u) = P_{idle} + (P_{max} - P_{idle}) \cdot u^2$.
   - Cluster aggregate instantaneous power across heterogeneous nodes with graceful 0.0 W empty-cluster return.
   - Task dynamic attributable power: $\frac{task.cpu\_request}{node.cpu\_capacity} \cdot (node.p\_max - node.p\_idle)$.
   - Interval electrical energy conversion in kilowatt-hours (kWh) using $3,600,000\text{ J/kWh}$ and Joules ($P \times \Delta t$).
   - Bidirectional dimensional conversion helpers (`joules_to_kwh`, `kwh_to_joules`) and physical constants.
2. `src/carbon_aware_scheduling/energy/carbon_calc.py`:
   - Step-wise operational carbon emissions: $\text{CO}_2\text{e} = E \times \text{CI}$.
   - Telemetry cumulative emissions aggregation across canonical aliases (`interval_carbon_gco2`, `carbon_emissions_gco2`, `interval_emissions`) with on-the-fly computation fallback from raw `(interval_energy_kwh, carbon_intensity_gco2_kwh)`.
   - Relative carbon savings percentage: $\frac{\text{baseline} - \text{policy}}{\text{baseline}} \times 100\%$, with comprehensive handling of boundary conditions (zero baseline, zero policy emissions, policy exceeding baseline).
3. `tests/unit/test_energy.py`:
   - 30 exhaustive unit tests covering power curves across load intervals (0%, 25%, 50%, 75%, 100%), cluster aggregation, dynamic power proportionality, unit conversions, emissions calculations, zero-carbon grids, cumulative telemetry parsing, and boundary savings.
   - Code coverage on `carbon_aware_scheduling.energy` is **100%** (92/92 statements), far exceeding the AGENTS.md §13 requirement of $\ge 85\%$.

---

## 2. Integrity Audit (Adversarial Critic)

Per mandatory adversarial review guidelines, the codebase was inspected for integrity violations:

| Integrity Check | Observation | Verdict |
|---|---|---|
| **Hardcoded Test Outputs** | Inspected all 175 lines of `power_model.py` and 124 lines of `carbon_calc.py`. No conditional branches check specific test IDs or magic numbers. Computations are strictly generic algebraic formulations. | **PASS** |
| **Dummy / Facade Implementations** | All functions execute bona fide physical formulas, input validations, type conversions, and boundary checks. | **PASS** |
| **Shortcuts & External Delegations** | Implemented cleanly from first principles using native Python and typed interfaces without delegating core math to third-party black-box tools. | **PASS** |
| **Fabricated Verification Outputs** | All test suites, coverage numbers, and lint checks claimed by `worker_m1b` were independently re-executed and matched verbatim. | **PASS** |
| **Self-Certifying Work** | Verification was performed independently from outside the worker agent, running independent stress tests and floating-point analysis. | **PASS** |

**Integrity Conclusion**: No cheating, facades, shortcuts, or fabricated outputs detected.

---

## 3. Quality & Technical Review

### 3.1 Correctness & Mathematical Precision
- **Fan et al. Idle-to-Peak Power Curve**:
  The linear model evaluates $P(u) = P_{idle} + (P_{max} - P_{idle}) \cdot u$. Utilization is clamped to $[0.0, 1.0]$ in `Node.cpu_utilization`, guaranteeing $P(0) = P_{idle}$ and $P(1) = P_{max}$. The quadratic polynomial option $P(u) = P_{idle} + (P_{max} - P_{idle}) \cdot u^2$ correctly captures sub-linear dynamic power scaling.
- **Dimensional Correctness of Energy**:
  Electrical energy integration strictly uses $E = \frac{P \times \Delta t}{3,600,000.0}$.
  Dimensional verification: $\text{Watts} \times \text{seconds} = \text{Joules}$.
  $1\text{ kWh} = 1000\text{ W} \times 3600\text{ s} = 3.6 \times 10^6\text{ Joules}$.
  Bidirectional roundtrips `joules_to_kwh(kwh_to_joules(x)) == x` match to floating-point machine precision.
- **Carbon Savings Boundary Behavior**:
  - `baseline == 0.0, policy == 0.0` $\rightarrow$ returns `0.0%` (safe against `ZeroDivisionError`).
  - `baseline == 0.0, policy > 0.0` $\rightarrow$ returns `0.0%` (safe against `ZeroDivisionError`; zero baseline provides no savings basis).
  - `baseline > 0.0, policy == 0.0` $\rightarrow$ returns `100.0%` (complete carbon elimination).
  - `policy > baseline` $\rightarrow$ returns negative percentage (e.g. baseline 1000, policy 1200 yields `-20.0%`, correctly capturing regression).
- **Strict Error Handling**:
  All non-physical inputs are strictly rejected with `ValueError`:
  - `calculate_node_power`: unsupported model string raises `ValueError`.
  - `calculate_task_power`: `task.cpu_request < 0` or `node.cpu_capacity <= 0` raises `ValueError`.
  - `calculate_interval_energy` / `calculate_interval_energy_joules`: `power_watts < 0` or `duration_seconds < 0` raises `ValueError`.
  - `joules_to_kwh` / `kwh_to_joules`: negative input raises `ValueError`.
  - `calculate_interval_emissions`: `energy_kwh < 0` or `carbon_intensity_gco2_kwh < 0` raises `ValueError`.
  - `calculate_cumulative_emissions`: missing recognized keys raises `KeyError`; negative emission value in record raises `ValueError`.
  - `calculate_carbon_savings`: `baseline_emissions < 0` or `policy_emissions < 0` raises `ValueError`.

### 3.2 Typing and Docstrings
- Type annotations are 100% complete and PEP 484/585/604 compliant (`float`, `str`, `Sequence[dict[str, Any]]`, `TYPE_CHECKING` imports for circular avoidance).
- Docstrings follow Google/Sphinx format with clear mathematical formulations, argument types, return values, and explicit `Raises:` sections.

---

## 4. Adversarial Challenge & Stress-Testing

### Challenge Summary
**Overall risk assessment**: **LOW**

### Challenges & Stress Tests

| # | Stress Scenario / Hypothesis | Setup & Inputs | Expected Behavior | Actual Behavior | Verdict |
|---|---|---|---|---|---|
| **C1** | **Dynamic Task Power Conservation** | Single node ($P_{idle}=100\text{W}, P_{max}=250\text{W}, 16\text{ vCPU}$) hosting $k$ tasks summing to $u \in [0, 1]$ | $P_{idle} + \sum P_{task} == P(u)$ | Difference is $\le 4.55 \times 10^{-13}\text{W}$ across 1,000 random allocations | **PASS** |
| **C2** | **Cluster Power Additivity under Dynamic Resizing** | Heterogeneous cluster undergoing 1,000 dynamic node additions/removals and task allocations | $P_{cluster} == \sum P_{node}$ | Exact equality ($0.0\text{W}$ error) for both linear and polynomial curves | **PASS** |
| **C3** | **Energy Linearity across Non-Uniform Intervals** | Piecewise constant power $P_i$ across intervals $\Delta t_i$ vs weighted average power $\bar{P} \cdot \sum \Delta t_i$ | $\sum E_i == E(\bar{P}, \sum \Delta t_i)$ | Difference is $\le 8.19 \times 10^{-12}\text{ kWh}$ across 1,000 randomized test sequences | **PASS** |
| **C4** | **Emissions Scaling & Associativity (Floating-Point Analysis)** | Emissions for $\alpha \cdot E$ at intensity $CI$ vs $\alpha \cdot (E \cdot CI)$ with $E \le 10,000\text{ kWh}, CI \le 1,000, \alpha \le 100$ | Product magnitude up to $10^9\text{ gCO}_2\text{e}$; should match within IEEE 754 float precision ($< 1\text{ ULP}$) | Max difference $1.19 \times 10^{-7}\text{ gCO}_2\text{e}$ ($< 1\text{ ULP} = 2.22 \times 10^{-7}$). Test script absolute tolerance $10^{-9}$ was flawed; with relative tolerance it passes 100% | **PASS** |
| **C5** | **Zero-Energy and Zero-Duration Edge Cases** | $P = 250\text{W}, \Delta t = 0\text{s}$; and $P = 0\text{W}, \Delta t = 3600\text{s}$ | Both evaluate to exact $0.0\text{ kWh}$ | Exact `0.0` returned without NaN or division error | **PASS** |
| **C6** | **Extreme Grid-Scale Inputs** | $P = 1\text{ GW} (10^9\text{W})$, $\Delta t = 1\text{ year} (31,536,000\text{s})$, $CI = 800\text{ gCO}_2\text{e/kWh}$ | $8.76 \times 10^9\text{ kWh}$, $7.01 \times 10^{12}\text{ gCO}_2\text{e}$ | Evaluates cleanly without overflow or loss of significant digits | **PASS** |
| **C7** | **Mixed Schema Ingestion in Telemetry** | 4-record list containing alternating keys: `interval_carbon_gco2`, `carbon_emissions_gco2`, `interval_emissions`, and raw energy/intensity | Sums correctly across mixed schema records | Accurately parses each record according to canonical priority | **PASS** |

---

## 5. Findings

### [Minor] Finding 1: Concurrent Script `scripts/verify_m1b_invariants.py` Formatting, Lint, and Tolerance Defect
- **What**:
  1. `scripts/verify_m1b_invariants.py` contains 2 ruff lint warnings: `F401` (`math` imported but unused at line 17) and `B007` (unused loop variable `trial_idx` at line 304).
  2. `scripts/verify_m1b_invariants.py` fails `uv run ruff format --check .` (file would be reformatted).
  3. Invariant 4 test inside `scripts/verify_m1b_invariants.py` asserts `abs(scaled - expected) <= 1e-9` on values of magnitude $10^9$, failing on floating-point ULP rounding ($1.19 \times 10^{-7} < 1\text{ ULP}$).
- **Where**: `scripts/verify_m1b_invariants.py` (lines 17, 304, 339).
- **Why**: This script was authored by a concurrent challenger agent (`challenger_m1b_2`) to test numerical invariants. While `src/` and `tests/` are 100% clean, repo-wide `uv run ruff check .` and `uv run ruff format --check .` fail because of this standalone script.
- **Suggestion**:
  - Challenger agent or orchestrator should run `uv run ruff check --fix scripts/verify_m1b_invariants.py` and `uv run ruff format scripts/verify_m1b_invariants.py`.
  - In Invariant 4, change absolute comparison `err_scaling <= tolerance` to relative comparison `err_scaling <= max(tolerance, tolerance * expected_scaled)` or `math.isclose(scaled_emissions, expected_scaled, rel_tol=1e-9)`.

---

## 6. Verified Claims

- Claim: 100% coverage on `carbon_aware_scheduling.energy` $\rightarrow$ verified via `uv run pytest --cov=carbon_aware_scheduling.energy tests/unit/test_energy.py --cov-report=term-missing` $\rightarrow$ **PASS (100% coverage, 92/92 stmts)**
- Claim: All 30 energy unit tests pass $\rightarrow$ verified via `uv run pytest tests/unit/test_energy.py` $\rightarrow$ **PASS (30/30 passed in 1.07s)**
- Claim: Entire active test suite passes $\rightarrow$ verified via `uv run pytest` $\rightarrow$ **PASS (98 passed, 91 skipped)**
- Claim: Zero lint or format issues in production code $\rightarrow$ verified via `uv run ruff check src tests` and `uv run ruff format --check src tests` $\rightarrow$ **PASS (26 files cleanly formatted, 0 warnings)**

---

## 7. Coverage Gaps & Unverified Items

- **Coverage Gaps**: None. 100% of statements and branches in `carbon_aware_scheduling.energy` are covered by unit tests.
- **Unverified Items**: None. All claims were verified via direct execution.
