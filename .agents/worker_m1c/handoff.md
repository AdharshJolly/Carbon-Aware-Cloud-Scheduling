# Milestone 1C (Schedulers) Handoff Report

**Agent**: `worker_m1c`  
**Role**: Implementer, QA, Specialist  
**Milestone**: Milestone 1C (Schedulers: BaseScheduler, FCFSScheduler, ThresholdScheduler)  
**Date**: 2026-09-08  
**Workspace Root**: `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling`  
**Target Files Owned & Modified**:
- `src/carbon_aware_scheduling/scheduler/base.py`
- `src/carbon_aware_scheduling/scheduler/fcfs.py`
- `src/carbon_aware_scheduling/scheduler/threshold.py`
- `src/carbon_aware_scheduling/scheduler/__init__.py`
- `tests/unit/test_schedulers.py`

---

## 1. Observation

1. **Existing Baseline State**:
   - Models (`Task`, `Node`, `Cluster`, `CarbonTrace`) and Energy engines (`power_model`, `carbon_calc`) from M1A/M1B were operational with 72 passing unit tests.
   - `src/carbon_aware_scheduling/scheduler/` existed with only an empty docstring in `__init__.py`.
   - `tests/e2e/test_tier1_features.py` and `tests/e2e/test_tier2_boundaries.py` contained skeleton classes with skipped placeholders for `FCFSScheduler` and `ThresholdScheduler`.

2. **Implemented Modules**:
   - `src/carbon_aware_scheduling/scheduler/base.py` (249 lines):
     - `DecisionType(StrEnum)`: `DISPATCH`, `SCHEDULE`, `DEFER`, `WAIT_CAPACITY`, `WAIT_RESOURCES`, `FORCE_RUN`.
     - `SchedulingDecision`: Structured audit record capturing `task_id`, `timestamp`, `action`, `node_id` (and alias `assigned_node_id`), `current_ci`, `threshold_ci` (and alias `threshold`), `deadline`, `remaining_slack`, `selected_execution_time`, `deferral_duration`, `reason`. Includes `.to_dict()`, `__eq__`, and `__repr__`.
     - Aliases: `SchedulingDecisionRecord = SchedulingDecision`, `DecisionRecord = SchedulingDecision`.
     - `BaseScheduler(ABC)`:
       * `bind(cluster, carbon_trace, trigger_cb=None)`
       * `on_task_arrival(task, current_time)`
       * `on_task_completion(task, current_time)`
       * `select_node(task, virtual_allocations=None) -> Node | None`: First-fit candidate selector sorted deterministically by `node.id`, enforcing region constraints and allocatable capacity (physical + virtual reservations).
       * Abstract methods: `schedule_queue(current_time) -> list[tuple[Task, Node]]`, `get_next_wakeup_time(current_time) -> float | None`.
       * Audit management: `record_decision`, `get_decision_records`, `clear_decision_records`, and `decision_log` property.
   - `src/carbon_aware_scheduling/scheduler/fcfs.py` (102 lines):
     - `FCFSScheduler(BaseScheduler)`:
       * Deterministic sorting: `(-task.priority, task.arrival_time, task.id)`.
       * Non-destructive virtual allocations during `schedule_queue` pass.
       * Work-conserving greedy dispatch: logs `DISPATCH` upon placement or `WAIT_CAPACITY` upon capacity exhaustion.
       * `get_next_wakeup_time` always returns `None` (purely event-driven).
   - `src/carbon_aware_scheduling/scheduler/threshold.py` (418 lines):
     - `ThresholdScheduler(BaseScheduler)`:
       * Configurable: `carbon_intensity_limit`, `urgency_slack_threshold_seconds`, `max_deferral_seconds` (with aliases `carbon_threshold`, `safety_margin_seconds`, `forecast_horizon_seconds`).
       * Multi-tier queue sorting: urgent `FORCE_RUN` tasks first, then delay-intolerant, then normal batch tasks, with secondary sorting on `(-priority, remaining_slack, arrival_time, id)`.
       * Decision pipeline:
         1. `FORCE_RUN` urgency override when `remaining_slack <= urgency_slack_threshold_seconds` (or `<= 0`).
         2. Delay-intolerant immediate dispatch (`delay_tolerance is False`).
         3. Clean grid immediate dispatch (`current_ci <= carbon_intensity_limit`).
         4. Dirty grid forecast lookahead: defers if strictly cleaner future slot exists; dispatches immediately if forecast is flat or rising (avoids futile delay).
         5. Records `WAIT_CAPACITY` when cluster capacity is saturated.
       * `get_next_wakeup_time`: computes minimum of next carbon signal change, earliest urgency deadline ($t + \text{slack} - \text{threshold}$), and target execution times. Returns `None` if queue is empty.
   - `src/carbon_aware_scheduling/scheduler/__init__.py` (22 lines):
     - Cleanly exports `BaseScheduler`, `FCFSScheduler`, `ThresholdScheduler`, `SchedulingDecision`, `DecisionType`, `SchedulingDecisionRecord`, `DecisionRecord`.
   - `tests/unit/test_schedulers.py` (862 lines):
     - 40 comprehensive unit tests across 4 test classes (`TestBaseScheduler`, `TestFCFSScheduler`, `TestThresholdScheduler`, `TestSchedulerEdgeCases`).

3. **Tool Commands and Results**:
   - `uv run pytest tests/unit/test_schedulers.py -v`: 40 passed in 0.29s.
   - `uv run pytest tests/unit/ -v`: 112 passed in 0.99s.
   - `uv run pytest`: 138 passed, 91 skipped in 1.23s.
   - `uv run pytest --cov=carbon_aware_scheduling.scheduler`: 97% coverage on scheduler package.
   - `uv run pytest --cov=carbon_aware_scheduling`: 98% overall repository coverage.
   - `uv run ruff check .`: All checks passed (0 errors, 0 warnings).
   - `uv run ruff format --check .`: 31 files already formatted (0 formatting diffs).

---

## 2. Logic Chain

1. **Policy-Independent Architecture**:
   - `BaseScheduler` defines the abstract interface connecting workloads and cluster resources. The simulation engine interacts with schedulers exclusively through `schedule_queue(current_time)` and `get_next_wakeup_time(current_time)`.
2. **Non-Destructive Scheduling Discipline**:
   - `schedule_queue` must evaluate multiple tasks in a single simulation tick without prematurely calling `cluster.allocate` or `node.allocate`.
   - To prevent oversubscription without mutating physical nodes, `BaseScheduler.select_node` accepts `virtual_allocations: dict[str, tuple[float, float]]`.
   - As tasks are placed, virtual reservations are tracked locally. The physical `Node.cpu_allocated` and `Node.active_tasks` remain pristine, allowing the SimPy simulator (M1D) to maintain exclusive lifecycle ownership when starting tasks.
3. **FCFS Baseline Discipline**:
   - FCFS implements strict FIFO arrival ordering with priority tie-breaking `(-task.priority, task.arrival_time, task.id)`.
   - FCFS is carbon-agnostic: peak grid carbon (e.g. 800 gCO2e/kWh) does not impede execution.
   - FCFS is purely event-driven: `get_next_wakeup_time` returns `None`.
4. **Threshold Carbon-Aware Discipline**:
   - ThresholdScheduler evaluates clean-grid opportunities while strictly safeguarding deadlines.
   - If remaining slack $\le$ urgency threshold, `FORCE_RUN` overrides carbon checks and attempts immediate dispatch.
   - In dirty grid intervals, lookahead search identifies the minimum CI slot in the forecast within feasible slack. If a cleaner slot exists, the task is deferred.
   - If the forecast is flat or monotonically rising, deferring would either produce zero savings or worsen emissions; the scheduler therefore dispatches immediately, preventing futile queue delay.
   - Autonomous wakeups synchronize simulation progress with grid carbon transitions and deadline urgency horizons.

---

## 3. Caveats

1. **Preemption**: Schedulers assume tasks are non-preemptible cloud jobs, consistent with AGENTS.md §15. Once dispatched, tasks run to completion without eviction.
2. **Resource Dimensions**: Schedulers pack multi-dimensional vCPU and Memory GB resources. Network and disk I/O constraints are abstracted in this phase per the SSOT.
3. **E2E Integration Skipped Tests**: `tests/e2e/test_tier1_features.py` and `tests/e2e/test_tier2_boundaries.py` have skeleton E2E placeholders marked with `@pytest.mark.skip(reason="Pending M1C: ...")`. Modifying those files was outside exclusive ownership of Worker M1C; they will be populated during Milestone 1D/1F when the discrete-event simulator is wired.

---

## 4. Conclusion

Milestone 1C (Schedulers) is fully implemented, verified, and complete:
- `BaseScheduler`, `FCFSScheduler`, and `ThresholdScheduler` strictly adhere to the SSOT, AGENTS.md rulebook, and interface contracts.
- The 40 unit tests in `tests/unit/test_schedulers.py` achieve 97% line coverage across the scheduler subsystem with 100% test pass rate.
- All code passes `ruff check` and `ruff format` with zero warnings.

---

## 5. Verification Method

To independently verify the implementation, execute the following commands in the workspace root:

```powershell
# 1. Run the scheduler unit test suite with verbose output
uv run pytest tests/unit/test_schedulers.py -v

# 2. Verify all unit tests across the entire platform pass
uv run pytest tests/unit/ -v

# 3. Verify entire test suite passes without regressions
uv run pytest

# 4. Verify test coverage on the scheduler module (>= 90% required; 97% achieved)
uv run pytest --cov=carbon_aware_scheduling.scheduler --cov-report=term-missing tests/unit/test_schedulers.py

# 5. Verify zero lint errors or warnings
uv run ruff check .

# 6. Verify formatting compliance
uv run ruff format --check .
```
