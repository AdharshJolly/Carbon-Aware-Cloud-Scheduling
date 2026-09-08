## 2026-09-08T03:32:26Z

You are the Worker agent responsible for implementing Milestone 1C: Schedulers for the Carbon-Aware Cloud Resource Scheduling Platform.

Working Directory: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/worker_m1c
Authoritative Request: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/ORIGINAL_REQUEST.md
Authoritative Rulebook: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/AGENTS.md
Project Document: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/PROJECT.md

Explorer & Specification Reports (MUST READ FIRST):
1. D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/explorer_m1c_1/handoff.md
2. D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/spec_miner_m1c/handoff.md
3. D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/explorer_m1c_2/handoff.md

Files You Own Exclusively:
- src/carbon_aware_scheduling/scheduler/base.py
- src/carbon_aware_scheduling/scheduler/fcfs.py
- src/carbon_aware_scheduling/scheduler/threshold.py
- src/carbon_aware_scheduling/scheduler/__init__.py
- tests/unit/test_schedulers.py

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

Scope & Implementation Instructions:
1. `src/carbon_aware_scheduling/scheduler/base.py`:
   - `DecisionType` enum (`DISPATCH` / `SCHEDULE`, `DEFER`, `WAIT_CAPACITY` / `WAIT_RESOURCES`).
   - `SchedulingDecision` (and aliases `SchedulingDecisionRecord`, `DecisionRecord`) capturing all required audit fields:
     `task_id`, `timestamp`, `action`, `node_id` (or `assigned_node_id`), `current_ci`, `threshold_ci` (or `threshold`), `deadline`, `remaining_slack`, `selected_execution_time`, `deferral_duration`, `reason`. Include `.to_dict()`.
   - `BaseScheduler(ABC)`:
     * `__init__(name: str)`
     * `bind(cluster: Cluster, carbon_trace: CarbonTrace, trigger_cb: Callable[[], None] | None = None) -> None`
     * `on_task_arrival(task: Task, current_time: float) -> None`
     * `on_task_completion(task: Task, current_time: float) -> None`
     * `select_node(task: Task, virtual_allocations: dict[str, tuple[float, float]] | None = None) -> Node | None` (deterministic candidate node selection, e.g. sorted by node.id)
     * `@abstractmethod def schedule_queue(current_time: float) -> list[tuple[Task, Node]]`
     * `@abstractmethod def get_next_wakeup_time(current_time: float) -> float | None`
     * Non-destructive queue scheduling discipline (use virtual reservations during schedule_queue to avoid polluting physical node allocations before simulator starts tasks).

2. `src/carbon_aware_scheduling/scheduler/fcfs.py`:
   - `FCFSScheduler(BaseScheduler)`:
     * Carbon-agnostic baseline policy.
     * Sorts queue deterministically: `(-task.priority, task.arrival_time, task.id)`.
     * Work-conserving greedy placement on candidate nodes.
     * Logs `DISPATCH` when placed, or `WAIT_CAPACITY` when cluster capacity is exhausted.
     * `get_next_wakeup_time(current_time: float) -> None` (event-driven, no autonomous wakeups).

3. `src/carbon_aware_scheduling/scheduler/threshold.py`:
   - `ThresholdScheduler(BaseScheduler)`:
     * Configurable parameters: `carbon_intensity_limit: float = 200.0`, `urgency_slack_threshold_seconds: float = 0.0` (safety margin), `max_deferral_seconds: float | None = None`.
     * Decision pipeline for each task in queue:
       - If `remaining_slack(current_time) <= urgency_slack_threshold_seconds`: `FORCE_RUN` urgency override. Attempt immediate dispatch regardless of carbon intensity.
       - If not `task.delay_tolerance`: Immediate dispatch attempt.
       - If `current_ci <= carbon_intensity_limit`: Immediate dispatch attempt.
       - If `current_ci > carbon_intensity_limit`:
         Lookahead forecast search over $[current_time, current_time + remaining_slack(current_time)]$ (bounded by `max_deferral_seconds`).
         If a future timestamp exists with strictly lower CI: defer task (`DEFER`), increment `task.deferral_count += 1`, set `selected_execution_time` to future lower-CI timestamp.
         If NO cleaner slot exists (forecast is strictly rising or flat): dispatch immediately (`DISPATCH`) to prevent futile delay.
       - If runnable but cluster has insufficient capacity: record `WAIT_CAPACITY`, keep in queue.
     * `get_next_wakeup_time(current_time: float) -> float | None`:
       Calculates minimum of:
       - Next carbon intensity transition from `carbon_trace.get_next_change_time(current_time)`.
       - Earliest urgency deadline ($t + remaining_slack - urgency_slack_threshold$) among deferred tasks in queue.
       - Returns `None` if queue is empty or no future events exist.

4. `src/carbon_aware_scheduling/scheduler/__init__.py`:
   - Export `BaseScheduler`, `FCFSScheduler`, `ThresholdScheduler`, `SchedulingDecision`, `DecisionType`, `SchedulingDecisionRecord`, `DecisionRecord`.

5. `tests/unit/test_schedulers.py`:
   - Comprehensive unit test suite covering:
     * FCFS strict arrival ordering, priority tie-breaking, capacity exhaustion & queuing.
     * Threshold clean grid dispatch, high CI deferral, lookahead lower-slot selection.
     * Non-delay-tolerant bypass.
     * Urgency override (`FORCE_RUN`) on zero slack, negative slack, and near-deadline.
     * Monotonically rising / flat carbon immediate dispatch (no futile delay).
     * Multi-resource packing (vCPU and Memory limits).
     * Geographic region filtering.
     * Wakeup calculations (`get_next_wakeup_time`).
     * Boundary & edge cases (empty queue, oversized tasks, cluster saturation).
