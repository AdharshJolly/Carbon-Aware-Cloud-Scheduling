# Milestone 1B Empirical Challenge Report: Energy & Carbon Engines

**Evaluator**: Challenger 1 (Empirical Challenger)  
**Target Milestone**: Milestone 1B (Energy & Carbon Engines)  
**Date**: 2026-09-07  
**Artifact Path**: `.agents/challenger_m1b_1/challenge_report.md`  

---

## 1. Challenge Summary

**Overall Risk Assessment**: **MEDIUM**  
The core domain models and mathematical calculation functions implemented in `src/carbon_aware_scheduling/energy/` (`power_model.py` and `carbon_calc.py`) are mathematically sound, physically well-bounded, robust against malformed telemetry, and operate at double-precision limits (IEEE 754). However, the invariant verification harness script `scripts/verify_m1b_invariants.py` committed alongside Milestone 1B contains **2 Ruff lint violations** and **unformatted code**, causing `uv run ruff check .` and `uv run ruff format --check .` to fail with exit code 1, violating AGENTS.md Quality Gate 0.

---

## 2. Empirical Challenges & Stress Tests

### [High] Challenge 1: Repository Quality Gate Failure in `scripts/verify_m1b_invariants.py`

- **Assumption Challenged**: Worker handoff claimed:
  ```
  uv run ruff check . -> All checks passed!
  uv run ruff format --check . -> 26 files already formatted
  ```
- **Empirical Observation**:
  Executing `uv run ruff check .` failed with exit code 1:
  ```
  F401 [*] `math` imported but unused
    --> scripts\verify_m1b_invariants.py:17:8
     |
  17 | import math
     |        ^^^^
  help: Remove unused import: `math`

  B007 Loop control variable `trial_idx` not used within loop body
     --> scripts\verify_m1b_invariants.py:304:9
      |
  304 |     for trial_idx in range(n_trials):
      |         ^^^^^^^^^
  help: Rename unused `trial_idx` to `_trial_idx`

  Found 2 errors.
  ```
  Executing `uv run ruff format --check .` failed with exit code 1:
  ```
  1 file would be reformatted, 26 files already formatted (scripts/verify_m1b_invariants.py)
  ```
- **Blast Radius**: Breaks CI/CD lint pipeline and violates AGENTS.md §7 & §16 (Quality Gate 0: zero ruff errors or formatting deviations).
- **Mitigation**:
  1. Remove `import math` in `scripts/verify_m1b_invariants.py:17`.
  2. Rename loop variable `trial_idx` to `_trial_idx` at line 304.
  3. Execute `uv run ruff format scripts/verify_m1b_invariants.py`.

---

### [Low / Theoretical] Challenge 2: Floating-Point Roundtrip Bitwise Inequality Across Random Samples

- **Assumption Challenged**: Testing `joules_to_kwh(kwh_to_joules(x)) == x` across 10,000 random samples.
- **Empirical Observation**:
  Tested $N = 10,000$ random samples spanning $10^{-6}\text{ kWh}$ to $10^9\text{ kWh}$:
  - Exact bitwise equality (`roundtrip == x`): **8,888 / 10,000 (88.88%)**.
  - 1,112 samples (11.12%) had non-zero bitwise discrepancy due to the division constant:
    $$\text{JOULES\_PER\_KWH} = 3,600,000.0 = 2^7 \times 3^2 \times 5^5$$
    Because $3,600,000$ is not a power of 2, multiplying by $3.6 \times 10^6$ and dividing by $3.6 \times 10^6$ incurs standard floating-point representation error in the least significant bits.
  - Maximum relative error: $1.905759 \times 10^{-16}$.
  - Double precision machine epsilon $\epsilon_{\text{mach}} \approx 2.220446 \times 10^{-16}$.
  - Toleranced equality (`math.isclose(roundtrip, x, rel_tol=1e-12)`): **10,000 / 10,000 (100.00%)**.
  - Reverse roundtrip (Joules $\to$ kWh $\to$ Joules): **9,081 / 10,000 exact (90.81%)**, 100.00% close.
- **Blast Radius**: Unit tests that naively assert strict bitwise `assert roundtrip == x` will intermittently fail (~11% failure rate).
- **Mitigation**: Any test verifying unit conversions must use `pytest.approx` or `math.isclose(..., rel_tol=1e-12)`. (Existing tests in `tests/unit/test_energy.py` correctly use `pytest.approx`).

---

### [Low / Advisory] Challenge 3: Lack of Defensive Bounds Checking in `calculate_node_power`

- **Assumption Challenged**: `calculate_node_power(node)` assumes the input node's `cpu_utilization` is clamped to $[0.0, 1.0]$.
- **Attack Scenario**:
  If a caller passes a mock node or duck-typed object where `cpu_utilization` is not clamped (e.g. `mock_node.cpu_utilization = 1.5`), `calculate_node_power(mock_node)` returns:
  $$P = 100.0 + (250.0 - 100.0) \times 1.5 = 325.0\text{ W} > P_{max}$$
  Similarly, if `cpu_utilization = -0.5`, it returns $25.0\text{ W} < P_{idle}$.
- **Empirical Assessment**:
  For real `Node` dataclass instances, `Node.cpu_utilization` internally executes:
  `min(1.0, max(0.0, self.cpu_allocated / self.cpu_capacity))`
  Thus, real `Node` instances are safely clamped. However, `calculate_node_power` itself does not validate or clamp `u_cpu`.
- **Mitigation**:
  In `calculate_node_power`:
  ```python
  u_cpu = min(1.0, max(0.0, float(node.cpu_utilization)))
  ```
  This adds zero-cost defense-in-depth against duck-typed or mutated node objects.

---

### [Low / Advisory] Challenge 4: NaN and Non-Finite Number Propagation

- **Assumption Challenged**: Validation guards reject non-physical inputs ($< 0$).
- **Attack Scenario**:
  Pass `float('nan')` or `float('+inf')` to energy/carbon functions:
  ```python
  calculate_interval_energy(float('nan'), 10.0) -> returns nan
  calculate_interval_energy(float('+inf'), 10.0) -> returns inf
  calculate_cumulative_emissions([{'interval_carbon_gco2': float('nan')}]) -> returns nan
  calculate_carbon_savings(float('inf'), 100.0) -> returns nan
  ```
- **Empirical Assessment**:
  In Python, `float('nan') < 0.0` evaluates to `False`. Therefore, guards like `if power_watts < 0.0:` do not trigger for `nan`. Non-finite numbers silently propagate as `nan` or `inf`.
- **Mitigation**:
  For future data pipeline milestones (Milestone 2 real data ingestion), ensure telemetry parsers clean/filter NaN records before feeding energy integrators, or add `math.isnan()` checks where appropriate.

---

## 3. Stress Test Results Matrix

| # | Test Scenario | Expected Behavior | Actual Behavior | Result |
|---|---------------|-------------------|-----------------|:------:|
| **1.1** | `Node(cpu_capacity=0.0)` | Reject with `ValueError` | Raised `ValueError` ("cpu_capacity must be strictly positive") | **PASS** |
| **1.2** | `Node(cpu_capacity=-16.0)` | Reject with `ValueError` | Raised `ValueError` ("cpu_capacity must be strictly positive") | **PASS** |
| **1.3** | `Node(memory_capacity=0.0)` | Reject with `ValueError` | Raised `ValueError` ("memory_capacity must be strictly positive") | **PASS** |
| **1.4** | `calculate_task_power` with `node.cpu_capacity=0.0` | Reject with `ValueError` | Raised `ValueError` ("node.cpu_capacity must be strictly positive") | **PASS** |
| **1.5** | `calculate_task_power` with `task.cpu_request < 0` | Reject with `ValueError` | Raised `ValueError` ("task.cpu_request cannot be negative") | **PASS** |
| **1.6** | `calculate_task_power` with `cpu_request > cpu_capacity` | Calculate proportional power | Returned proportional dynamic power ($2.0 \times \Delta P = 300\text{ W}$) | **PASS** |
| **1.7** | Node utilization $> 1.0$ (over-allocation 32/16 vCPU) | Clamped to $P_{max}$ | `cpu_utilization = 1.0`, power = 250.0 W ($P_{max}$) | **PASS** |
| **1.8** | Node utilization $< 0.0$ (negative allocation -8 vCPU) | Clamped to $P_{idle}$ | `cpu_utilization = 0.0`, power = 100.0 W ($P_{idle}$) | **PASS** |
| **1.9** | Unknown power model name (`model="exponential"`) | Reject with `ValueError` | Raised `ValueError` ("Unsupported power model 'exponential'") | **PASS** |
| **1.10** | Cluster power with unknown model name | Reject with `ValueError` | Propagated `ValueError` | **PASS** |
| **1.11** | Power model names: `""`, `None`, `123`, `"linear "` | Reject with `ValueError`/`TypeError` | All rejected with error | **PASS** |
| **2.1** | Extreme large power ($10^9\text{ W}$, 1h) | $10^6\text{ kWh}$, $3.6 \times 10^{12}\text{ J}$ | $1.000000 \times 10^6\text{ kWh}$, $3.600000 \times 10^{12}\text{ J}$ | **PASS** |
| **2.2** | Microscopic duration ($250\text{ W}$, $10^{-6}\text{ s}$) | $6.944444 \times 10^{-11}\text{ kWh}$ | $6.944444 \times 10^{-11}\text{ kWh}$, $2.5 \times 10^{-4}\text{ J}$ | **PASS** |
| **2.3** | Multi-day durations (30 days @ 250 W) | $180.0\text{ kWh}$ | Exactly $180.00\text{ kWh}$ | **PASS** |
| **2.4** | Multi-year duration (10 years @ 500 W) | $43,830.0\text{ kWh}$ | Exactly $43,830.00\text{ kWh}$ | **PASS** |
| **2.5** | Extreme Petawatt ($10^{15}\text{ W}$ for $10^9\text{ s}$) | Finite float | $2.777778 \times 10^{17}\text{ kWh}$ (finite) | **PASS** |
| **2.6** | Roundtrip 10,000 samples ($10^{-6}$ to $10^9$ kWh) | Toleranced match ($< 10^{-12}$) | 100% within $1.91 \times 10^{-16}$ relative error; 88.88% exact bitwise match | **PASS** |
| **2.7** | Negative power input rejection | Reject with `ValueError` | Raised `ValueError` | **PASS** |
| **2.8** | Negative duration input rejection | Reject with `ValueError` | Raised `ValueError` | **PASS** |
| **2.9** | Negative energy input rejection | Reject with `ValueError` | Raised `ValueError` | **PASS** |
| **3.1** | Zero-carbon grid ($CI = 0.0\text{ gCO}_2/\text{kWh}$) | Emissions $= 0.0\text{ gCO}_2\text{e}$ | Exactly $0.0\text{ gCO}_2\text{e}$ | **PASS** |
| **3.2** | Zero baseline in `calculate_carbon_savings` (0, 0) | $0.0\%$, no division by zero | Exactly $0.0\%$ | **PASS** |
| **3.3** | Zero baseline with positive policy (0, 150) | $0.0\%$, no division by zero | Exactly $0.0\%$ | **PASS** |
| **3.4** | 100% savings with zero policy emissions (1000, 0) | $100.0\%$ | Exactly $100.0\%$ | **PASS** |
| **3.5** | Negative savings when policy $>$ baseline (1000, 1200) | $-20.0\%$ | Exactly $-20.0\%$ | **PASS** |
| **3.6** | Negative baseline / policy rejection | Reject with `ValueError` | Raised `ValueError` | **PASS** |
| **3.7** | Empty telemetry list | $0.0\text{ gCO}_2\text{e}$ | Exactly $0.0\text{ gCO}_2\text{e}$ | **PASS** |
| **3.8** | Missing required emission keys in telemetry | Raise `KeyError` | Raised `KeyError` with detailed field list | **PASS** |
| **3.9** | Telemetry with extraneous / unknown fields | Parse valid emission keys | Computed exact sum ($150.0\text{ gCO}_2\text{e}$) | **PASS** |
| **3.10**| Mixed telemetry schemas in single stream | Accumulate all formats | Computed exact sum ($250.0\text{ gCO}_2\text{e}$) | **PASS** |
| **3.11**| String-formatted numbers in telemetry | Parse floats cleanly | Computed exact sum ($192.5\text{ gCO}_2\text{e}$) | **PASS** |
| **3.12**| Incomplete raw pair (`energy` without `ci`) | Raise `KeyError` | Raised `KeyError` | **PASS** |
| **3.13**| Negative emissions in telemetry record | Raise `ValueError` | Raised `ValueError` | **PASS** |
| **3.14**| Scalability: 10,000 cluster nodes power sum | $O(N)$ fast execution | 9.45 ms | **PASS** |
| **3.15**| Scalability: 100,000 telemetry records emissions | $O(M)$ fast execution | 26.36 ms | **PASS** |
| **4.1** | Repository Lint Quality Gate (`ruff check .`) | 0 errors | **2 errors** in `scripts/verify_m1b_invariants.py` | **FAIL** |
| **4.2** | Repository Format Quality Gate (`ruff format --check .`) | 0 reformats | **1 file** needs reformat (`scripts/verify_m1b_invariants.py`) | **FAIL** |

---

## 4. Unchallenged Areas

- **Dynamic Server Power-Capping / Sleep States**: Server idle power is modelled as constant while online. Dynamic frequency scaling (DVFS) and sleep states are outside Milestone 1B scope.
- **SpecPower Empirical Non-Linear Curves**: Milestone 1B specifies linear and polynomial models. Empirical curves are deferred to Phase 3.
- **Multivariate Memory Power**: Memory power draw is currently bundled into server base $P_{idle}$ and $P_{max}$. Explicit per-GB DRAM dynamic power is out of Milestone 1 scope.
