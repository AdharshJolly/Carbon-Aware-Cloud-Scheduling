# Milestone 1C (Schedulers) Adversarial Review & Quality Report

**Agent**: `reviewer_m1c_2`  
**Role**: Reviewer, Adversarial Critic  
**Target Milestone**: Milestone 1C (Schedulers: BaseScheduler, FCFSScheduler, ThresholdScheduler)  
**Date**: 2026-09-08  
**Workspace Root**: `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling`  
**Working Directory**: `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/reviewer_m1c_2`  

---

## 1. Observation

### 1.1 Integrity Violation Assessment
An exhaustive line-by-line inspection of all source code files was performed to identify any prohibited patterns:
- **No hardcoded test outcomes**: No task IDs (e.g. `"t1"`, `"task-123"`), node IDs, or expected test outputs are embedded within `base.py`, `fcfs.py`, `threshold.py`, or `__init__.py`.
- **No dummy or facade logic**: All decision models, sorting routines, lookahead forecast evaluation, candidate node selection, and non-destructive virtual reservations implement genuine algorithmic operations.
- **No external shortcuts or bypasses**: Scheduling and lookahead logic are implemented natively from first principles without external third-party scheduling solvers.
- **No self-certifying artifacts or fabricated logs**: All test logs and coverage measurements were independently reproduced and executed via terminal commands.
- **Conclusion on Integrity**: **ZERO INTEGRITY VIOLATIONS DETECTED.**

### 1.2 Reviewed Codebase Artifacts
1. **`src/carbon_aware_scheduling/scheduler/base.py` (249 lines)**:
   - `DecisionType(StrEnum)`: Definitive canonical actions (`DISPATCH`, `SCHEDULE`, `DEFER`, `WAIT_CAPACITY`, `WAIT_RESOURCES`, `FORCE_RUN`).
   - `SchedulingDecision`: Structured immutable/auditable record capturing `task_id`, `timestamp`, `action`, `node_id`, `current_ci`, `threshold_ci`, `deadline`, `remaining_slack`, `selected_execution_time`, `deferral_duration`, `reason`. Provides `.to_dict()` and float-epsilon `__eq__` (lines 107–122).
   - Compatibility Aliases: `SchedulingDecisionRecord` and `DecisionRecord` mapped directly to `SchedulingDecision` (lines 126–127).
   - `BaseScheduler(ABC)`:
     * `bind(cluster, carbon_trace, trigger_cb=None)` (lines 151–161) binding simulation infrastructure.
     * `on_task_arrival` (lines 162–172) and `on_task_completion` (lines 173–179) managing queue state and invoking callbacks.
     * `select_node` (lines 180–223) performing First-Fit placement over `cluster.nodes.values()`, enforcing `task.region_constraints` (line 202), testing capacity against `virtual_allocations` with `1e-6` floating-point tolerance (lines 212–213), and breaking ties deterministically by `node.id` ascending (line 221).
     * Abstract methods: `schedule_queue(current_time)` and `get_next_wakeup_time(current_time)`.
     * Audit management: `record_decision`, `get_decision_records`, `clear_decision_records`, and `decision_log` property.

2. **`src/carbon_aware_scheduling/scheduler/fcfs.py` (102 lines)**:
   - `FCFSScheduler(BaseScheduler)`:
     * Deterministic sorting: `self.queue.sort(key=lambda t: (-t.priority, t.arrival_time, t.id))` (line 39).
     * Non-destructive virtual allocations: tracks `virtual_allocations` locally per scheduling pass (lines 43, 53–57). Physical node allocations remain strictly unmutated.
     * Work-conserving greedy dispatch: Placed tasks record `DecisionType.DISPATCH` (line 67); unplaced tasks record `DecisionType.WAIT_CAPACITY` and remain in queue (lines 80–94).
     * `get_next_wakeup_time`: Always returns `None` (line 101) as FCFS is purely event-driven.

3. **`src/carbon_aware_scheduling/scheduler/threshold.py` (418 lines)**:
   - `ThresholdScheduler(BaseScheduler)`:
     * Constructor supports parameters with full backwards-compatibility aliases: `carbon_intensity_limit` (`carbon_threshold`), `urgency_slack_threshold_seconds` (`safety_margin_seconds`), `max_deferral_seconds` (`forecast_horizon_seconds`).
     * Deterministic multi-tier queue sorting (lines 117–128):
       $$\text{tier} = \begin{cases} 0, & \text{if } \text{remaining\_slack} \le \text{urgency\_slack\_threshold} + 10^{-6} \ (\text{urgent}) \\ 1, & \text{if } \neg\text{delay\_tolerance} \ (\text{interactive}) \\ 2, & \text{otherwise (delay-tolerant batch)} \end{cases}$$
       Sub-sorting: `(-t.priority, t.remaining_slack(current_time), t.arrival_time, t.id)`.
     * Decision Pathways in `schedule_queue` (lines 138–374):
       1. **Pathway 1 (Urgency Override / `FORCE_RUN`)**: If `rem_slack <= self.urgency_slack_threshold_seconds + 1e-6`, attempts immediate placement with action `FORCE_RUN` (line 161) or `WAIT_CAPACITY` if cluster saturated (line 181).
       2. **Pathway 2 (Non-Delay-Tolerant Tasks)**: If `not task.delay_tolerance`, attempts immediate placement with action `DISPATCH` (line 213) or `WAIT_CAPACITY` (line 230). Never defers.
       3. **Pathway 3 (Clean Grid)**: If `current_ci <= self.carbon_intensity_limit + 1e-6`, attempts immediate placement with action `DISPATCH` (line 262) or `WAIT_CAPACITY` (line 282).
       4. **Pathway 4 (Dirty Grid Lookahead Evaluation)**: Searches carbon forecast within horizon $\min(\text{slack}, \text{max\_deferral})$ via `_find_lower_ci_slot` (lines 56–98).
          - If strictly lower CI slot exists ($t > t_{\text{curr}} + 10^{-6}$, $t \le t_{\text{curr}} + \text{horizon} + 10^{-6}$, $\text{CI} < \text{CI}_{\text{curr}} - 10^{-6}$), picks minimum CI slot (tie-broken by earliest timestamp), increments `task.deferral_count`, sets `_target_wakeups[task.id] = target_time`, and records `DEFER` (lines 301–324).
          - If forecast is flat or monotonically rising, scheduler avoids futile delay and dispatches immediately with `DISPATCH` (lines 326–354) or `WAIT_CAPACITY` if saturated (lines 356–371).
     * `get_next_wakeup_time` (lines 376–417): Calculates minimum of:
       1. Next discrete carbon signal transition `carbon_trace.get_next_change_time(current_time)` (line 393) if any delay-tolerant tasks are queued.
       2. Earliest urgency deadline $t_{\text{force}} = \text{deadline} - \text{duration} - \text{urgency\_slack\_threshold}$ (line 404) for queued delay-tolerant tasks.
       3. Earliest deferred target execution time `_target_wakeups.get(task.id)` (line 410).
       Returns `None` if queue is empty or all potential wakeups are $\le t_{\text{curr}} + 10^{-6}$.

4. **`src/carbon_aware_scheduling/scheduler/__init__.py` (22 lines)**:
   - Exposes clean, typed public API: `BaseScheduler`, `DecisionRecord`, `DecisionType`, `FCFSScheduler`, `SchedulingDecision`, `SchedulingDecisionRecord`, `ThresholdScheduler`.

5. **`tests/unit/test_schedulers.py` (879 lines)**:
   - 40 unit tests structured into 4 classes (`TestBaseScheduler`, `TestFCFSScheduler`, `TestThresholdScheduler`, `TestSchedulerEdgeCases`).

### 1.3 Direct Execution Verification Results
- **Command**: `uv run pytest tests/unit/test_schedulers.py -v`
  * Result: `40 passed in 0.21s` (Exit code: 0)
- **Command**: `uv run pytest tests/unit/ -v`
  * Result: `112 passed in 0.98s` (Exit code: 0)
- **Command**: `uv run pytest --cov=carbon_aware_scheduling.scheduler --cov-report=term-missing tests/unit/test_schedulers.py`
  * Result: `97% coverage` on scheduler package (278 statements, 9 missed)
- **Command**: `uv run ruff check .`
  * Result: `All checks passed!` (Exit code: 0)
- **Command**: `uv run ruff format --check .`
  * Result: `31 files already formatted` (Exit code: 0)
- **Stress-Test Command 1**: 1,000 tasks queued simultaneously under high carbon with lookahead forecast.
  * Result: Correctly deferred 1,000 tasks without memory leak or performance degradation; wakeup set to earliest clean slot (1800.0s).
- **Stress-Test Command 2**: Task arrival past the final timestamp of a carbon trace.
  * Result: Zero-order hold clamps to last known carbon intensity; scheduler correctly dispatches without hanging; wakeup returns `None`.

---

## 2. Logic Chain

1. **Policy-Independence & Clean Contracts**:
   - `BaseScheduler` defines the abstract interface (`schedule_queue`, `get_next_wakeup_time`, `on_task_arrival`, `on_task_completion`).
   - Neither `FCFSScheduler` nor `ThresholdScheduler` leaks policy-specific state into the underlying cluster or task models.
   - Non-destructive queue scheduling via `virtual_allocations` guarantees that multiple candidate placements evaluated in a single simulation tick do not commit state to `Node.cpu_allocated` until the SimPy simulator actually launches the task.

2. **Deadline Protection & Slack Preservation**:
   - In `ThresholdScheduler`, urgency override (`FORCE_RUN`) takes highest queue priority (tier 0).
   - Even when grid carbon is extreme (e.g., 500 gCO2e/kWh), tasks with remaining slack $\le \text{urgency\_slack\_threshold}$ bypass carbon deferrals to guarantee SLA compliance.
   - For overdue tasks ($\text{slack} < 0$), `rem_slack <= urgency_slack_threshold + 1e-6` evaluates to `True`, triggering immediate `FORCE_RUN`.
   - Wakeup calculation explicitly computes $t_{\text{force}} = \text{deadline} - \text{duration} - \text{urgency\_slack\_threshold}$, guaranteeing that the discrete-event simulator will re-evaluate the task exactly when it reaches its urgency horizon.

3. **No-Futile-Delay Invariant in Carbon Lookahead**:
   - When grid carbon is dirty ($\text{CI} > \text{limit}$), deferral is justified *only* if a future slot within feasible slack offers strictly lower carbon intensity ($\text{CI}_{\text{future}} < \text{CI}_{\text{curr}} - 10^{-6}$).
   - If the forecast is flat or monotonically rising, deferring would waste task slack while providing zero carbon benefit. `ThresholdScheduler` identifies this condition and immediately executes or queues for capacity, strictly preserving the no-futile-delay invariant.

4. **Multi-Tier Determinism**:
   - Ties in FCFS are broken deterministically by `(-priority, arrival_time, id)`.
   - Ties in Threshold are broken deterministically by `(tier, -priority, remaining_slack, arrival_time, id)`.
   - Ties in candidate node placement are broken deterministically by `node.id`.
   - Lookahead search ties across equal minimal CI slots are broken deterministically by earliest start time.
   - Total determinism is preserved across all execution paths, satisfying AGENTS.md §10.

5. **Numerical Robustness**:
   - Floating-point arithmetic tolerances ($10^{-6}$ epsilon) are systematically applied in node capacity checks, slack threshold evaluations, carbon intensity comparisons, and simulation wakeup timestamps.

---

## 3. Caveats

1. **Preemption**: Schedulers operate under a non-preemptible cloud execution model per AGENTS.md §15. Once dispatched to a node, tasks run to completion without interruption.
2. **Resource Dimensions**: Placements consider vCPU cores and Memory GB. Disk I/O and network topology are abstracted out for Milestone 1 per the SSOT.
3. **SimPy Integration**: Full end-to-end discrete-event loop integration will be verified during Milestone 1D. The skipped tests in `tests/e2e/test_tier1_features.py` and `tests/e2e/test_tier2_boundaries.py` remain skipped pending simulator implementation.

---

## 4. Conclusion

**Verdict: APPROVE**

Milestone 1C (Schedulers) has been thoroughly and adversarially reviewed. The implementation of `BaseScheduler`, `FCFSScheduler`, and `ThresholdScheduler` strictly satisfies all requirements of `ORIGINAL_REQUEST.md`, `AGENTS.md`, and `PROJECT.md`:
- Zero integrity violations.
- Correct, deterministic, and work-conserving dispatch.
- Robust handling of zero/negative slack, flat/rising forecasts, delay-intolerant bypass, and cluster saturation.
- 100% test pass rate across 40 scheduler unit tests and 112 repository-wide unit tests.
- 97% line coverage on the scheduler package with zero `ruff` lint or formatting violations.

The work is approved without requested changes and is ready to proceed to Milestone 1D (SimPy Discrete-Event Core & Telemetry Monitor).

---

## 5. Verification Method

Independent reproduction of all findings can be achieved by running the following commands from the workspace root:

```powershell
# 1. Execute scheduler unit tests with verbose reporting
uv run pytest tests/unit/test_schedulers.py -v

# 2. Execute all repository unit tests
uv run pytest tests/unit/ -v

# 3. Verify scheduler module coverage (>= 90% required; 97% achieved)
uv run pytest --cov=carbon_aware_scheduling.scheduler --cov-report=term-missing tests/unit/test_schedulers.py

# 4. Verify zero lint errors
uv run ruff check .

# 5. Verify zero formatting diffs
uv run ruff format --check .
```
