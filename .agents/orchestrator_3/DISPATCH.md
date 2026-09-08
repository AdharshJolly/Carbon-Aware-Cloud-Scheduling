# DISPATCH — orchestrator_3

## 2026-09-08T03:26:25Z

You are the Project Orchestrator for the Carbon-Aware Cloud Resource Scheduling Platform.

Working Directory: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling
Your Agent Working Directory: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/orchestrator_3
Authoritative Request: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/ORIGINAL_REQUEST.md
Authoritative Rulebook: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/AGENTS.md

## CONTEXT & CURRENT STATE
You are resuming a partially-completed project build.
The following milestones are COMPLETE and MUST NOT be touched or rewritten:
- M0: Repository scaffold, AGENTS.md, pyproject.toml, configs, tests structure — DONE
- M1A: Core domain models (task.py, node.py, cluster.py, carbon_trace.py in src/carbon_aware_scheduling/models/) — DONE (35 unit tests passing)
- M1B: Energy & Carbon engines (power_model.py, carbon_calc.py in src/carbon_aware_scheduling/energy/) — DONE (30 unit tests passing)

Current test run: 98 passed, 91 skipped (e2e stubs). All ruff checks pass.

## WHAT REMAINS — Implement these in order, do NOT skip ahead:

### Milestone 1C: Schedulers
Implement in `src/carbon_aware_scheduling/scheduler/`:
1. `base.py` — Abstract `BaseScheduler` with a policy-independent interface. Every scheduler receives: pending tasks, current simulation time, current ClusterState, CarbonTrace. Returns a scheduling decision.
2. `fcfs.py` — `FCFSScheduler` (carbon-agnostic, first-come first-served by arrival_time, subject to resource availability)
3. `threshold.py` — `ThresholdScheduler` (defer delay-tolerant tasks when CI > configurable threshold AND a lower-CI feasible slot exists AND job can still meet deadline; force-run if deadline urgency requires it). Must log: current CI, threshold, selected execution time, deferral duration, deadline, decision reason.
4. Unit tests in `tests/unit/test_schedulers.py` — cover FCFS ordering, threshold deferral logic, force-run on deadline, resource-constrained decisions, edge cases.

### Milestone 1D: SimPy Simulation Engine
Implement in `src/carbon_aware_scheduling/simulation/`:
1. `engine.py` — Discrete-event SimPy simulation. Models: workload arrival, resource allocation/release, scheduling decisions, execution, completion, deadline evaluation, energy/carbon tracking per interval. Must be deterministic given same input + seed.
2. `monitor.py` — Telemetry monitor: records per-timestep node power, energy, emissions, allocation state. Writes to structured logs.
3. Must be 100% policy-independent — scheduler is injected, not hardcoded.
4. Unit + integration tests.

### Milestone 1E: Synthetic Data Generator, Evaluation Engine, Visualizations, CLI
1. `src/carbon_aware_scheduling/data/synthetic.py` — Deterministic synthetic workload generator (configurable: n_tasks, seed, CPU/mem distributions, arrival rate, deadline slack distribution). Output: list of Task objects.
2. `src/carbon_aware_scheduling/data/carbon_synthetic.py` — Deterministic synthetic carbon intensity timeseries generator (configurable: duration_hours, seed, base CI, variation pattern). Output: CarbonTrace.
3. `src/carbon_aware_scheduling/evaluation/engine.py` — Common evaluation engine consuming simulation results. Calculates:
   - Carbon: total CO2e, carbon savings %, carbon savings grams vs baseline
   - Performance: SLA violation rate %, avg wait time, avg deferral time, makespan
   - Cost: compute-hours proxy
   ALL policies evaluated using IDENTICAL engine — no per-scheduler metrics logic.
4. `src/carbon_aware_scheduling/evaluation/visualizations.py` — Headless matplotlib plots: carbon timeline, FCFS vs Threshold emissions bar, SLA violation comparison, average delay comparison, carbon savings comparison, carbon vs SLA trade-off scatter. All saved to `results/` dir.
5. Update `src/carbon_aware_scheduling/cli.py` — Full working CLI that reads `configs/default.yaml`, runs both FCFS and Threshold through the same simulator, writes metrics CSV + scheduler log CSV + carbon timeseries CSV + plots to `results/<run_id>/`.
6. Update `configs/default.yaml` with all required parameters: n_tasks, seed, simulation duration, node specs, threshold, deadline slack, output dir.
7. Unit + integration tests for all of the above.

### Milestone 1F: End-to-End Vertical Slice Verification
1. Run the full demo pipeline: `uv run carbon-sim --config configs/default.yaml`
2. Verify it produces metrics.csv, job_results.csv, scheduler_log.csv, carbon_timeseries.csv, and plots/ in results/demo/
3. Fix the 91 skipped e2e tests — they should now pass with real implementation in place.
4. Run `uv run pytest` — ALL tests must pass (0 skipped that aren't explicitly marked as requiring real external data).
5. Run `uv run ruff check .` and `uv run ruff format --check .` — zero violations.
6. Update `docs/PROJECT_STATUS.md` to reflect Milestone 1 COMPLETE.
7. Update `AGENTS.md` if any commands changed.
