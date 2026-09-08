## 2026-09-07T06:08:12Z

You are the Worker for Milestone 1B (Energy & Carbon Engines).
Your Working Directory: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/worker_m1b

MANDATORY FIRST STEP:
Read D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/ORIGINAL_REQUEST.md in full before starting work.
Also read:
- D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/PROJECT.md
- D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/AGENTS.md
- D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/explorer_arch_p0/arch_report.md (Sections 3.4 & 3.5)

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

SCOPE & EXCLUSIVE FILE OWNERSHIP:
You exclusively own and will create:
- src/carbon_aware_scheduling/energy/power_model.py
- src/carbon_aware_scheduling/energy/carbon_calc.py
- src/carbon_aware_scheduling/energy/__init__.py
- tests/unit/test_energy.py
And you are authorized to apply the three minor model polish fixes to:
- src/carbon_aware_scheduling/models/carbon_trace.py (slice index in get_forecast)
- src/carbon_aware_scheduling/models/task.py (float epsilon in is_sla_breached)
- src/carbon_aware_scheduling/models/node.py (zero reset on release when active_tasks is empty)

SPECIFICATIONS TO IMPLEMENT:
1. `src/carbon_aware_scheduling/energy/power_model.py`:
   - `calculate_node_power(node: Node) -> float`:
     Calculates instantaneous power draw in Watts: $P(u) = P_{idle} + (P_{max} - P_{idle}) \cdot u_{cpu}$.
   - `calculate_cluster_power(cluster: Cluster) -> float`:
     Sum of power across all cluster nodes.
   - `calculate_task_power(task: Task, node: Node) -> float`:
     Task dynamic attributable power: $\frac{task.cpu\_request}{node.cpu\_capacity} \cdot (node.p\_max - node.p\_idle)$.
   - `calculate_interval_energy(power_watts: float, duration_seconds: float) -> float`:
     Returns energy in kWh: $(power\_watts \times duration\_seconds) / 3,600,000.0$.
   - `calculate_interval_energy_joules(power_watts: float, duration_seconds: float) -> float`:
     Returns energy in Joules: $power\_watts \times duration\_seconds$.
2. `src/carbon_aware_scheduling/energy/carbon_calc.py`:
   - `calculate_interval_emissions(energy_kwh: float, carbon_intensity_gco2_kwh: float) -> float`:
     Returns carbon emissions in grams $\text{CO}_2\text{e}$: $energy\_kwh \times carbon\_intensity$.
   - `calculate_cumulative_emissions(timeseries_records: list[dict]) -> float`:
     Sums interval emissions across a list of telemetry records.
   - `calculate_carbon_savings(baseline_emissions: float, policy_emissions: float) -> float`:
     Returns relative reduction percentage: $\frac{\text{baseline} - \text{policy}}{\text{baseline}} \times 100\%$. Handles division by zero gracefully.
3. `src/carbon_aware_scheduling/energy/__init__.py`:
   - Clean public re-exports of all functions.
4. Apply the 3 advisory refinements:
   - In `carbon_trace.py:94`: fix `end_idx = min(len(self.timestamps), np.searchsorted(self.timestamps, t_end, side='right'))` to avoid overshooting.
   - In `task.py:101`: add `1e-9` epsilon tolerance in `is_sla_breached` (`self.completion_time > self.deadline + 1e-9`).
   - In `node.py`: in `release()`, if `len(self.active_tasks) == 0`: set `self.cpu_allocated = 0.0` and `self.memory_allocated = 0.0`.
5. `tests/unit/test_energy.py`:
   - Comprehensive unit tests:
     - Mathematical verification of power curves (0%, 25%, 50%, 75%, 100% load).
     - Task dynamic attribution vs idle power.
     - Interval energy conversions (Joules to kWh, dimensional correctness).
     - Step emissions calculations, zero carbon grid, negative intensity rejection.
     - Cumulative emission sums and relative carbon savings % (including edge cases: policy = baseline, policy = 0, baseline = 0).
6. Verification commands:
   - `uv run ruff check .`
   - `uv run ruff format --check .`
   - `uv run pytest tests/unit/test_energy.py -v`
   - `uv run pytest tests/unit/ -v`
   - `uv run pytest`

DELIVERABLE:
Write your handoff report to:
`D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/worker_m1b/handoff.md`
Update your progress in:
`D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/worker_m1b/progress.md`

When done, send a message to parent with your changes and test verification results.
