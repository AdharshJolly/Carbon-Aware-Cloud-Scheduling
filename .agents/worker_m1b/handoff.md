# Milestone 1B Handoff Report: Energy & Carbon Engines

## 1. Observation

### Codebase and Architecture State
- Inspected master project documents: `ORIGINAL_REQUEST.md`, `PROJECT.md`, `AGENTS.md`, and `arch_report.md` (§3.4 & §3.5).
- Existing baseline suite before modification:
  ```
  uv run pytest -> 68 passed, 91 skipped in 2.72s
  ```

### Files Created and Modified
1. `src/carbon_aware_scheduling/energy/power_model.py`:
   - `calculate_node_power(node: Node, model: str = "linear") -> float`: Implemented linear power curve $P(u) = P_{idle} + (P_{max} - P_{idle}) \cdot u_{cpu}$ and polynomial quadratic power curve $P(u) = P_{idle} + (P_{max} - P_{idle}) \cdot (u_{cpu})^2$.
   - `calculate_cluster_power(cluster: Cluster, model: str = "linear") -> float`: Computes aggregate instantaneous power across all cluster nodes (returns 0.0 for empty cluster).
   - `calculate_task_power(task: Task, node: Node) -> float`: Task dynamic attributable power $\frac{task.cpu\_request}{node.cpu\_capacity} \cdot (node.p\_max - node.p\_idle)$.
   - `calculate_interval_energy(power_watts: float, duration_seconds: float) -> float`: Integrates electrical energy to kWh: $(power\_watts \times duration\_seconds) / 3,600,000.0$.
   - `calculate_interval_energy_joules(power_watts: float, duration_seconds: float) -> float`: Integrates electrical energy to Joules: $power\_watts \times duration\_seconds$.
   - Helper conversion functions: `joules_to_kwh(joules: float) -> float`, `kwh_to_joules(kwh: float) -> float`, and constants `JOULES_PER_KWH = 3_600_000.0`, `SECONDS_PER_HOUR = 3_600.0`.
   - Comprehensive validation rejecting negative power, negative duration, negative energy, and non-positive node capacity.

2. `src/carbon_aware_scheduling/energy/carbon_calc.py`:
   - `calculate_interval_emissions(energy_kwh: float, carbon_intensity_gco2_kwh: float) -> float`: Computes emissions in grams $\text{CO}_2\text{e}$ via $energy\_kwh \times carbon\_intensity\_gco2\_kwh$. Rejects negative inputs; accurately handles zero carbon grids ($CI = 0$).
   - `calculate_cumulative_emissions(timeseries_records: Sequence[dict[str, Any]]) -> float`: Sums interval emissions across telemetry records. Supports schema keys `"interval_carbon_gco2"`, `"carbon_emissions_gco2"`, `"interval_emissions"`, or dynamically computes on the fly if `"interval_energy_kwh"` and `"carbon_intensity_gco2_kwh"` are present.
   - `calculate_carbon_savings(baseline_emissions: float, policy_emissions: float) -> float`: Computes relative reduction percentage $\frac{\text{baseline} - \text{policy}}{\text{baseline}} \times 100\%$. Safely guards against division by zero when $\text{baseline} = 0$, handles $100\%$ savings when policy emissions are 0, and returns negative percentage when policy exceeds baseline.

3. `src/carbon_aware_scheduling/energy/__init__.py`:
   - Clean public re-exports of all functions and constants with `__all__`.

4. Three Model Polish Refinements:
   - `src/carbon_aware_scheduling/models/carbon_trace.py`: Replaced overshooting `end_idx` calculation in `get_forecast` with bounded search:
     `end_idx = min(len(self.timestamps), max(start_idx + 1, int(np.searchsorted(self.timestamps, t_end, side="right"))))`
   - `src/carbon_aware_scheduling/models/task.py`: In `is_sla_breached`, added `1e-9` floating-point tolerance:
     `return self.completion_time > (self.deadline + 1e-9)`
   - `src/carbon_aware_scheduling/models/node.py`: In `release()`, added exact zero-reset when all active tasks have cleared:
     `if len(self.active_tasks) == 0: self.cpu_allocated = 0.0; self.memory_allocated = 0.0`

5. `tests/unit/test_energy.py`:
   - 30 comprehensive unit tests covering power curves (0%, 25%, 50%, 75%, 100%), polynomial scaling, cluster summation, task dynamic power attribution, interval energy conversions, dimensional roundtrips, step emissions, zero-carbon grid, negative intensity/energy rejections, telemetry cumulative emissions, and carbon savings edge cases.

### Tool Verifications & Test Results
- `uv run ruff check .`:
  ```
  All checks passed!
  ```
- `uv run ruff format --check .`:
  ```
  26 files already formatted
  ```
- `uv run pytest tests/unit/test_energy.py -v`:
  ```
  30 passed in 0.51s
  ```
- `uv run pytest tests/unit/ -v`:
  ```
  72 passed in 2.18s
  ```
- `uv run pytest`:
  ```
  98 passed, 91 skipped in 2.98s
  ```
- `uv run pytest --cov=carbon_aware_scheduling.energy tests/unit/test_energy.py`:
  ```
  src\carbon_aware_scheduling\energy\__init__.py          3      0   100%
  src\carbon_aware_scheduling\energy\carbon_calc.py      38      0   100%
  src\carbon_aware_scheduling\energy\power_model.py      51      0   100%
  TOTAL                                                  92      0   100%
  ```

---

## 2. Logic Chain

1. **Mathematical Accuracy**: The specifications dictate standard linear power curves $P(u) = P_{idle} + (P_{max} - P_{idle}) \cdot u$ and interval energy integration $E = \frac{P \cdot \Delta t}{3,600,000}$. By validating each term and enforcing non-negativity, the energy model guarantees physical invariants (energy $\ge 0$, power $\ge 0$).
2. **Task Dynamic Attribution**: Dynamic task power measures only the active incremental CPU burden imposed on top of the idle baseline: $\frac{task.cpu}{node.cpu} \times (P_{max} - P_{idle})$. When summed across all co-located tasks, this precisely recovers $(P_{max} - P_{idle}) \cdot u$, ensuring mathematical conservation.
3. **Carbon Calculation and Robust Ingestion**: Carbon emissions follow piecewise-constant integration $E \times CI$. Simulation monitors may log records with diverse field names depending on whether emissions are precomputed or raw energy/intensity pairs are logged. The cumulative calculator inspects canonical aliases before falling back to raw integration, ensuring forward compatibility with Milestone 1D/1E simulation loops.
4. **Division by Zero Protection in Carbon Savings**: In scenarios where baseline emissions are zero (e.g. 100% renewable or zero-task intervals), calculating $\frac{0 - P}{0}$ would raise `ZeroDivisionError`. The function safely maps this to $0.0\%$, while correctly assigning $100.0\%$ when policy emissions are zero against a positive baseline.
5. **Model Polish Integration**: The three advisory fixes eliminate known edge case vulnerabilities (floating-point residual allocations in nodes, lookahead slice overshoots in carbon trace forecasts, and precision-induced false SLA breaches in task completions). All 37 existing model unit tests continue to pass without regression.

---

## 3. Caveats

- **Power Curves**: Currently supports linear and quadratic polynomial models. Empirical server power curves from specific hardware architectures (e.g. SPECpower curves) can be added in Phase 3 without breaking existing signatures.
- **Constant Idle Power**: Server idle power is modelled as continuous while the node is online. Dynamic node sleeping/power-capping policies are deferred to future milestones.
- **No Caveats on Implementation**: 100% test coverage achieved with zero external test skips or hacks.

---

## 4. Conclusion

Milestone 1B (Energy & Carbon Engines) is **FULLY IMPLEMENTED AND VERIFIED**.
All required mathematical models, unit conversion helpers, emission integrators, carbon savings metrics, model polish fixes, and 30 rigorous unit tests are in place. The codebase adheres strictly to the integrity mandate, passes all lint and formatting checks with zero errors, and achieves 100% test coverage across the entire `carbon_aware_scheduling.energy` subpackage.

---

## 5. Verification Method

To independently reproduce and verify this work:

```powershell
# 1. Lint check
uv run ruff check .

# 2. Format check
uv run ruff format --check .

# 3. Milestone 1B specific unit tests
uv run pytest tests/unit/test_energy.py -v

# 4. All unit tests
uv run pytest tests/unit/ -v

# 5. Full test suite with coverage report on energy subpackage
uv run pytest --cov=carbon_aware_scheduling.energy --cov-report=term-missing
```
