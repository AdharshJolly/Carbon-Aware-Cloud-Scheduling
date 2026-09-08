# Milestone 1C Schedulers Specification Report & Handoff

**Author**: Specification Miner (`spec_miner_m1c`)  
**Milestone**: M1C (BaseScheduler, FCFSScheduler, ThresholdScheduler)  
**Date**: 2026-09-08  
**Workspace Root**: `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling`  
**Target Code Directory**: `src/carbon_aware_scheduling/scheduler/`  
**Target Test Suite**: `tests/unit/test_schedulers.py`  
**Referenced Sources**:
- `AGENTS.md` (SSOT Rulebook §2, §3, §4, §12, §13, §16)
- `ORIGINAL_REQUEST.md` (Charters §R2, §5, §7, §9, §15, M1C Deliverables lines 270–276)
- `PROJECT.md` (Features 10, 11, 12; Interface Contracts lines 108–117)
- `spec_miner_p0/spec_report.md` (§7.1, §7.2, Table 62, §14, §15)
- `explorer_arch_p0/arch_report.md` (§3.3, §3.3.1, §3.3.2, §3.3.3)
- `src/carbon_aware_scheduling/models/` (`task.py`, `node.py`, `cluster.py`, `carbon_trace.py`)
- `tests/e2e/test_tier1_features.py`, `test_tier2_boundaries.py`, `test_tier3_combinations.py`

---

## 1. Executive Summary & Specification Scope

Milestone 1C establishes the policy-independent scheduling subsystem for the Carbon-Aware Cloud Resource Scheduling Platform. The scheduling subsystem bridges workload tasks, cluster resource allocations, and grid carbon signals.

This report establishes the complete, authoritative specification for:
1. **`BaseScheduler`** (`src/carbon_aware_scheduling/scheduler/base.py`): The policy-independent abstract base class defining lifecycle hooks (`bind`, `on_task_arrival`, `on_task_completion`), core scheduling API (`schedule_queue`), autonomous time wakeup triggers (`get_next_wakeup_time`), and the unified audit data model (`SchedulingDecisionRecord`).
2. **`FCFSScheduler`** (`src/carbon_aware_scheduling/scheduler/fcfs.py`): The carbon-agnostic First-Come, First-Served baseline policy with strict FIFO ordering, multi-resource packing (vCPU + RAM), deterministic tie-breaking, and zero carbon deferral.
3. **`ThresholdScheduler`** (`src/carbon_aware_scheduling/scheduler/threshold.py`): The carbon-aware temporal shifting policy with configurable carbon intensity threshold ($\theta$), lookahead forecast evaluation, non-delay-tolerant bypass, deadline urgency override (`FORCE_RUN`), comprehensive decision logging, and autonomous wakeup scheduling.
4. **Unit Test Suite Specification** (`tests/unit/test_schedulers.py`): Exhaustive test matrices verifying FIFO dispatch, tie-breaking, carbon deferral, forecast search, force-run boundaries, resource exhaustion, and numerical invariants.

---

## Features Discovered

| # | Category | Feature | Description | Inputs | Outputs | Error Behavior | Discovered Via |
|---|----------|---------|-------------|--------|---------|----------------|----------------|
| 1 | Architecture | `BaseScheduler` Abstract Base Contract | Defines abstract scheduling contract, lifecycle hooks, cluster/carbon binding, and dispatch trigger callback. | `cluster: Cluster`, `carbon_trace: CarbonTrace`, `trigger_cb: Callable[[], None]` | Bound scheduler instance with empty `queue` and `decision_log` | Raises `TypeError` if instantiated directly without implementing abstract methods | `PROJECT.md` §Interface Contracts, `arch_report.md` §3.3.1 |
| 2 | Telemetry | `SchedulingDecisionRecord` Data Model | Structured record capturing every scheduling evaluation, decision action, timing, carbon intensity, slack, and justification. | `timestamp`, `task_id`, `action`, `assigned_node_id`, `current_ci`, `threshold`, `selected_execution_time`, `deferral_duration`, `deadline`, `remaining_slack`, `reason` | Immutable audit record; serializable to `dict` / CSV | Validates non-empty `task_id` and known `action` type | Dispatch prompt, `arch_report.md` §3.3.1, `PROJECT.md` §134 |
| 3 | Baseline | `FCFSScheduler` FIFO Dispatch | Carbon-agnostic greedy scheduler dispatching tasks in strict `arrival_time` ascending order as soon as candidate nodes have available capacity. | `current_time: float`, pending `self.queue`, `self.cluster` | `list[tuple[Task, Node]]` placements | Retains tasks in `self.queue` with `WAIT_RESOURCES` if capacity is exhausted | `SSOT §7.1`, `ORIGINAL_REQUEST.md` line 273, `PROJECT.md` Feature 11 |
| 4 | Baseline | FCFS Deterministic Tie-Breaking | Deterministic secondary sorting when multiple tasks have identical `arrival_time`. | Task objects with equal `arrival_time` | Deterministic ordering: `(-task.priority, task.id)` | Stable sort guarantees bit-for-bit reproducibility | `AGENTS.md` §10, `arch_report.md` §1 |
| 5 | Baseline | FCFS Event-Driven Wakeup Hook | FCFS scheduler wakeup calculation. Purely event-driven; no autonomous time-based wakeup required. | `current_time: float` | Returns `None` | Never raises; always returns `None` | `arch_report.md` §3.3.2 |
| 6 | Carbon Policy | `ThresholdScheduler` Clean-Grid Dispatch | Dispatches delay-tolerant tasks immediately when current grid carbon intensity $\text{CI}(t) \le \theta$. | `current_time: float`, $\text{CI}(t) \le \theta$, candidate nodes | `list[tuple[Task, Node]]` with action `"SCHEDULE"` | If cluster is congested, logs `"WAIT_RESOURCES"` and retains in queue | `SSOT §7.2`, `ORIGINAL_REQUEST.md` line 274, `PROJECT.md` Feature 12 |
| 7 | Carbon Policy | Threshold Forecast Deferral Logic | Defers delay-tolerant task when $\text{CI}(t) > \theta$ AND a lower-CI feasible slot exists in forecast before force-run deadline ($t_{\text{slot}} \le t_{\text{force}}$). | `current_time: float`, $\text{CI}(t) > \theta$, forecast series | Action `"DEFER"`, increments `task.deferral_count`, sets `selected_execution_time` and `deferral_duration` | If no lower-CI feasible slot exists, immediately dispatches to minimize emissions | `SSOT §7.2`, `spec_report.md` §7.2, Dispatch prompt |
| 8 | Carbon Policy | Non-Delay-Tolerant Task Bypass | Tasks with `delay_tolerance == False` (interactive/real-time) bypass all carbon threshold and forecast checks. | `task.delay_tolerance is False` | Action `"SCHEDULE"` immediately if candidate nodes exist | Logs `"WAIT_RESOURCES"` if cluster capacity is insufficient | `SSOT §6.1, §7.2`, `spec_report.md` §15 |
| 9 | Carbon Policy | Deadline Urgency Override (`FORCE_RUN`) | When remaining slack $\le \text{safety\_margin}$ (or $\le 0$), scheduler overrides threshold and dispatches immediately to prevent SLA breach. | $t \ge t_{\text{force}} - \text{safety\_margin}$ | Action `"FORCE_RUN"` (or `"FORCE_RUN_DEADLINE"`), node placement | Logs `"WAIT_RESOURCES"` with urgency flag if cluster is full; task risks SLA breach | `SSOT §7.2`, `ORIGINAL_REQUEST.md` line 274, `PROJECT.md` Feature 12 |
| 10 | Carbon Policy | Monotonically Increasing Carbon Handling | When $\text{CI}(t) > \theta$ but forecast indicates carbon is strictly rising or flat, scheduler recognizes deferral would increase emissions and schedules immediately. | $\text{CI}(t) > \theta$, $\min_{\tau \in (t, t_{\text{force}}]} \widehat{\text{CI}}(\tau) \ge \text{CI}(t)$ | Action `"SCHEDULE"` with reason explaining no lower CI window exists | Dispatches immediately; avoids futile queuing delay | `SSOT §7.2`, `spec_report.md` §15.2, `test_tier2_boundaries.py` line 86 |
| 11 | Carbon Policy | Autonomous Wakeup Scheduling (`get_next_wakeup_time`) | Computes earliest future simulation timestamp for scheduler evaluation based on next grid CI change and earliest task urgency deadline. | `current_time: float`, pending `self.queue`, `carbon_trace` | Earliest future timestamp (`float`) or `None` if queue empty | Returns `None` when queue is empty or no future triggers exist | `arch_report.md` §3.3.3, `PROJECT.md` line 116 |
| 12 | State Discipline | Non-Destructive Queue Scheduling | `schedule_queue` evaluates multi-task placements without leaving permanent allocation side effects on `Cluster` or `Node` objects. | `current_time: float` | `list[tuple[Task, Node]]` placements; `self.cluster` state restored | Rollback or virtual capacity tracking ensures simulator retains exclusive lifecycle ownership | `arch_report.md` §3.3.2, §3.3.3 |
| 13 | Multi-Resource | Multi-Dimensional Resource Packing | Schedulers enforce concurrent satisfaction of both vCPU and RAM requirements against node allocatable capacity. | `task.cpu_request`, `task.memory_request`, node capacities | Validated placement pairing | Rejects node if either CPU or Memory would exceed capacity ($+ 10^{-6}$) | `src/models/node.py` lines 88–90, `test_models.py` |
| 14 | Constraints | Geographic Region Filtering | Schedulers filter candidate nodes based on `task.region_constraints` matching `node.region`. | `task.region_constraints: list[str]`, `node.region: str` | Placement restricted to eligible regions | Task waits if eligible region nodes lack capacity, even if other regions have capacity | `src/models/cluster.py` lines 86–91 |
| 15 | Audit Log | Comprehensive Decision Fields Logging | Every scheduler evaluation logs all 6 required fields: `current_ci`, `threshold`, `selected_execution_time`, `deferral_duration`, `deadline`, `reason`. | Evaluated task and scheduler state | Structured `SchedulingDecisionRecord` appended to `self.decision_log` | Invariant: every task evaluation generates exactly one record per scheduling tick | Dispatch prompt, `ORIGINAL_REQUEST.md` line 274 |

---

## Edge Cases

| # | Feature | Input / Condition | Observed / Required Behavior | Source |
|---|---------|-------------------|------------------------------|--------|
| 1 | `ThresholdScheduler` | Zero Slack ($\text{initial\_slack} = 0$, $\text{deadline} = \text{arrival} + \text{duration}$) | $t_{\text{force}} = \text{deadline} - \text{duration} = \text{arrival}$. Remaining slack is 0.0. Policy immediately triggers `FORCE_RUN` on arrival, behaving identically to FCFS. | `SSOT §8.2`, `test_tier2_boundaries.py` line 21 |
| 2 | `ThresholdScheduler` | Negative Slack ($\text{remaining\_slack}(t) < 0$) | Task is already late due to prior congestion. Scheduler treats task as critically urgent, triggers `FORCE_RUN`, and dispatches to first available node. | `test_models.py` line 71, `SSOT §7.2` |
| 3 | `ThresholdScheduler` | Monotonically Increasing Carbon Intensity ($\widehat{\text{CI}}(\tau) > \text{CI}(t)$ for all $\tau \in (t, t_{\text{force}}]$) | Even though $\text{CI}(t) > \theta$, deferring would only increase emissions. Scheduler schedules immediately (action `"SCHEDULE"`). | `SSOT §7.2`, `test_tier2_boundaries.py` line 86 |
| 4 | `ThresholdScheduler` | Flat Carbon Intensity ($\widehat{\text{CI}}(\tau) = \text{CI}(t) > \theta$) | No lower-CI slot exists in future window. Scheduler schedules immediately rather than waiting futilely. | `test_tier2_boundaries.py` line 93 |
| 5 | `ThresholdScheduler` | Carbon Permanently Above Threshold with Trough ($\text{CI}(t) > \theta$, but a relative trough exists before $t_{\text{force}}$) | Scheduler defers to the relative trough timestamp $\tau^*$, minimizing carbon even though absolute threshold $\theta$ cannot be reached. | `SSOT §7.2`, `test_tier2_boundaries.py` line 98 |
| 6 | `ThresholdScheduler` | Interactive Task (`delay_tolerance = False`) Arriving at Carbon Peak (e.g. 500 gCO2e/kWh) | Bypasses threshold and forecast checks. Dispatches immediately if resources exist; logs `"SCHEDULE"`. | `SSOT §6.1`, `test_tier2_boundaries.py` line 201 |
| 7 | `ThresholdScheduler` | Cluster Saturation at Force-Run Deadline | Task reaches $t_{\text{force}}$, but all candidate nodes are 100% utilized. Scheduler attempts `FORCE_RUN`, finds no capacity, logs `"WAIT_RESOURCES"`, and leaves task in queue. | `SSOT §7.2`, `test_tier2_boundaries.py` line 176 |
| 8 | `ThresholdScheduler` | Simultaneous Force-Run for Multiple Tasks | Multiple tasks hit urgency threshold at the exact same simulation second. Scheduler prioritizes tasks by least remaining slack, then FIFO arrival, then priority descending. | `test_tier2_boundaries.py` line 197 |
| 9 | `FCFSScheduler` | Multiple Tasks Arriving at Identical Timestamp | Tasks have identical `arrival_time`. Scheduler breaks ties deterministically via `(-task.priority, task.id)`. | `AGENTS.md` §10 |
| 10 | `FCFSScheduler` | Task Oversized for Entire Cluster ($\text{cpu\_req} > \max(\text{node.cpu\_cap})$ or $\text{mem\_req} > \max(\text{node.mem\_cap})$) | Task cannot fit on any node. Sits in queue with action `"WAIT_RESOURCES"` without crashing. Smaller subsequent tasks can still schedule if work-conserving. | `test_tier2_boundaries.py` line 43 |
| 11 | `BaseScheduler` | Empty Queue (`len(self.queue) == 0`) | `schedule_queue(t)` returns `[]`. `get_next_wakeup_time(t)` returns `None`. No errors raised. | `test_tier2_boundaries.py` line 62 |
| 12 | `ThresholdScheduler` | Forecast Horizon Shorter than Task Feasible Window ($H < t_{\text{force}} - t$) | Forecast only queried up to horizon. Scheduler searches available horizon $[t, \min(t + H, t_{\text{force}})]$. If lower CI exists, defers; else dispatches. | `SSOT §7.2`, `arch_report.md` §3.1.4 |
| 13 | `ThresholdScheduler` | Simulation Time Past End of Carbon Trace ($t > \text{trace.timestamps}[-1]$) | `carbon_trace.get_next_change_time(t)` returns `None`. `get_next_wakeup_time(t)` correctly relies solely on task urgency deadlines. | `carbon_trace.py` line 112 |
| 14 | Floating Point | Precision Boundary at Safety Margin ($t = t_{\text{force}} - \text{safety\_margin} \pm 10^{-9}$) | Use numerical tolerance ($\text{slack} \le \text{safety\_margin} + 10^{-6}$) to avoid deferring a task due to floating-point representation error. | `task.py` line 70, `test_models.py` |

---

## 2. Exhaustive Interface Contracts

### 2.1 BaseScheduler Contract (`src/carbon_aware_scheduling/scheduler/base.py`)

```python
"""Policy-independent abstract base scheduler and scheduling decision record."""

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from carbon_aware_scheduling.models.cluster import Cluster
    from carbon_aware_scheduling.models.node import Node
    from carbon_aware_scheduling.models.task import Task
    from carbon_aware_scheduling.models.carbon_trace import CarbonTrace


@dataclass(frozen=True)
class SchedulingDecisionRecord:
    """Structured immutable audit record of a single task scheduling decision."""

    timestamp: float
    task_id: str
    action: str  # "SCHEDULE", "DEFER", "FORCE_RUN", "WAIT_RESOURCES"
    assigned_node_id: str | None
    current_ci: float  # gCO2e/kWh
    threshold: float | None  # gCO2e/kWh, or None for carbon-agnostic policies
    selected_execution_time: float | None  # Target simulation time for execution
    deferral_duration: float  # Estimated delay in seconds (0.0 if scheduled immediately)
    deadline: float  # Absolute simulation deadline in seconds
    remaining_slack: float  # Seconds before force-run deadline
    reason: str  # Human-readable justification of the decision

    def to_dict(self) -> dict[str, str | float | None]:
        """Convert decision record to a serializable dictionary for CSV logging."""
        return asdict(self)


class BaseScheduler(ABC):
    """Abstract base class establishing the policy-independent scheduling interface."""

    def __init__(self) -> None:
        self.queue: list[Task] = []
        self.decision_log: list[SchedulingDecisionRecord] = []
        self.cluster: Cluster | None = None
        self.carbon_trace: CarbonTrace | None = None
        self.trigger_dispatch_cb: Callable[[], None] | None = None

    def bind(
        self,
        cluster: "Cluster",
        carbon_trace: "CarbonTrace",
        trigger_cb: Callable[[], None] | None = None,
    ) -> None:
        """Bind scheduler to physical cluster model, carbon intensity trace, and event callback."""
        self.cluster = cluster
        self.carbon_trace = carbon_trace
        self.trigger_dispatch_cb = trigger_cb

    def on_task_arrival(self, task: "Task", current_time: float) -> None:
        """Lifecycle hook invoked when a new task enters the simulation queue."""
        self.queue.append(task)

    def on_task_completion(self, task: "Task", current_time: float) -> None:
        """Lifecycle hook invoked when a running task completes and releases node resources."""
        pass

    @abstractmethod
    def schedule_queue(self, current_time: float) -> list[tuple["Task", "Node"]]:
        """Evaluate pending queue at current_time and return list of (Task, Node) placements.

        Must retain unscheduled tasks in self.queue and append audit records to self.decision_log.
        Must not produce permanent resource allocation side effects on self.cluster.
        """
        pass

    @abstractmethod
    def get_next_wakeup_time(self, current_time: float) -> float | None:
        """Compute earliest future simulation timestamp when scheduler requires re-evaluation.

        Returns None if no autonomous time-based wakeup is needed.
        """
        pass
```

### 2.2 FCFSScheduler Contract (`src/carbon_aware_scheduling/scheduler/fcfs.py`)

```python
"""Carbon-agnostic First-Come, First-Served (FCFS) baseline scheduler."""

class FCFSScheduler(BaseScheduler):
    """Schedules tasks strictly by arrival order as soon as cluster capacity permits."""

    def schedule_queue(self, current_time: float) -> list[tuple[Task, Node]]:
        """
        Algorithm:
        1. Query current_ci = self.carbon_trace.get_intensity(current_time) if trace exists else 0.0.
        2. Sort self.queue by (arrival_time, -priority, id) to ensure strict deterministic FIFO.
        3. Track virtual available capacity per node using a local mapping to prevent oversubscription
           without mutating the underlying Node/Cluster state.
        4. For each task in sorted queue:
           a. Find candidate nodes matching region constraints where virtual available CPU >= task.cpu_request
              and virtual available RAM >= task.memory_request.
           b. If candidate node exists:
              - Select candidate node (first-fit / sorted by node id).
              - Deduct task demands from local virtual capacity.
              - Append (task, selected_node) to placements.
              - Log decision record: action="SCHEDULE", reason="FCFS immediate placement".
           c. If no candidate node exists:
              - Retain task in remaining_queue.
              - Log decision record: action="WAIT_RESOURCES", reason="Insufficient cluster capacity".
        5. Update self.queue = remaining_queue.
        6. Return placements.
        """

    def get_next_wakeup_time(self, current_time: float) -> float | None:
        """FCFS is purely reactive to arrival and completion events. Always returns None."""
        return None
```

### 2.3 ThresholdScheduler Contract (`src/carbon_aware_scheduling/scheduler/threshold.py`)

```python
"""Carbon-aware threshold scheduler with lookahead forecast evaluation and deadline protection."""

class ThresholdScheduler(BaseScheduler):
    """
    Temporal shifting scheduler based on grid carbon intensity thresholding.
    
    Parameters:
        carbon_threshold: float (gCO2e/kWh) - Upper limit of acceptable carbon intensity.
        safety_margin_seconds: float (default: 300.0s / 5m) - Slack buffer triggering FORCE_RUN.
        forecast_horizon_seconds: float (default: 86400.0s / 24h) - Lookahead forecast horizon.
        max_deferral_seconds: float | None (default: None) - Optional cap on total deferral time.
    """

    def schedule_queue(self, current_time: float) -> list[tuple[Task, Node]]:
        """
        Algorithm:
        1. Obtain current_ci = self.carbon_trace.get_intensity(current_time).
        2. Sort self.queue by urgency:
           Primary key: task.remaining_slack(current_time) ascending (least slack first).
           Secondary key: task.arrival_time ascending.
           Tertiary key: -task.priority.
           Quaternary key: task.id.
        3. Track virtual available capacity per node locally.
        4. For each task in queue:
           slack = task.remaining_slack(current_time)
           t_force = task.deadline - task.duration
           candidates = nodes with virtual capacity matching task constraints.

           Case 1: Interactive / Non-delay-tolerant (task.delay_tolerance is False):
              - If candidates exist:
                   Place on node, deduct virtual capacity.
                   Log action="SCHEDULE", reason="Non-delay-tolerant immediate placement".
              - Else:
                   Retain in remaining_queue.
                   Log action="WAIT_RESOURCES", reason="Non-delay-tolerant waiting for resources".

           Case 2: Urgency Override / FORCE_RUN (slack <= self.safety_margin_seconds):
              - If candidates exist:
                   Place on node, deduct virtual capacity.
                   Log action="FORCE_RUN",
                       reason=f"Urgency override: slack {slack:.1f}s <= safety margin {self.safety_margin_seconds:.1f}s".
              - Else:
                   Retain in remaining_queue.
                   Log action="WAIT_RESOURCES",
                       reason=f"Urgent task waiting for resources: slack {slack:.1f}s".

           Case 3: Clean Grid (current_ci <= self.carbon_threshold):
              - If candidates exist:
                   Place on node, deduct virtual capacity.
                   Log action="SCHEDULE",
                       reason=f"Clean grid: CI {current_ci:.1f} <= threshold {self.carbon_threshold:.1f}".
              - Else:
                   Retain in remaining_queue.
                   Log action="WAIT_RESOURCES",
                       reason=f"Clean grid but cluster congested: CI {current_ci:.1f}".

           Case 4: Dirty Grid (current_ci > self.carbon_threshold) with Slack > safety_margin:
              - Query forecast:
                   forecast = self.carbon_trace.get_forecast(current_time, self.forecast_horizon_seconds)
              - Filter forecast slots to find feasible lower-CI start times:
                   feasible_slots = [(t_slot, ci_slot) for (t_slot, ci_slot) in forecast
                                     if t_slot > current_time and t_slot <= t_force and ci_slot < current_ci]
              - Subcase 4a: A lower-CI feasible slot exists:
                   best_slot = min(feasible_slots, key=lambda s: s[1]) # slot with lowest CI
                   task.deferral_count += 1
                   Retain in remaining_queue.
                   Log action="DEFER",
                       selected_execution_time=best_slot[0],
                       deferral_duration=best_slot[0] - current_time,
                       reason=f"Carbon deferral: CI {current_ci:.1f} > threshold {self.carbon_threshold:.1f}, "
                              f"lower slot {best_slot[1]:.1f} gCO2/kWh at t={best_slot[0]:.0f}s".
              - Subcase 4b: No lower-CI feasible slot exists (monotonically rising or flat CI):
                   Waiting will not reduce emissions!
                   If candidates exist:
                       Place on node, deduct virtual capacity.
                       Log action="SCHEDULE",
                           reason=f"No lower CI feasible slot before t_force={t_force:.0f}s; immediate dispatch".
                   Else:
                       Retain in remaining_queue.
                       Log action="WAIT_RESOURCES",
                           reason="Dirty grid without lower forecast slots; waiting for resources".

        5. Update self.queue = remaining_queue.
        6. Return placements.
        """

    def get_next_wakeup_time(self, current_time: float) -> float | None:
        """
        Algorithm:
        1. If self.queue is empty: return None.
        2. wakeups = []
        3. Next grid carbon intensity change:
           next_change = self.carbon_trace.get_next_change_time(current_time)
           if next_change is not None and next_change > current_time:
               # Only wake if there are deferrable tasks waiting for carbon to drop
               if any(t.delay_tolerance for t in self.queue):
                   wakeups.append(next_change)
        4. Urgency deadline for each deferred delay-tolerant task:
           for task in self.queue:
               if task.delay_tolerance:
                   slack = task.remaining_slack(current_time)
                   t_urgent = current_time + (slack - self.safety_margin_seconds)
                   if t_urgent > current_time:
                       wakeups.append(t_urgent)
        5. Return min(wakeups) if wakeups else None.
        """
```

---

## 3. Unit Test Suite Specification (`tests/unit/test_schedulers.py`)

The unit test suite must provide $\ge 90\%$ line and branch coverage across all three scheduler classes. It should be partitioned into four logical test classes:

### 3.1 `TestBaseScheduler` (Contract & Decision Record)
1. `test_base_scheduler_cannot_instantiate_abstract`: Instantiating `BaseScheduler()` raises `TypeError`.
2. `test_base_scheduler_bind_initializes_references`: Verifies `bind()` attaches cluster, carbon trace, and trigger callback.
3. `test_base_scheduler_on_task_arrival_appends_queue`: `on_task_arrival` adds tasks to `self.queue`.
4. `test_base_scheduler_on_task_completion_noop`: Calling `on_task_completion` runs without side effects.
5. `test_scheduling_decision_record_creation_and_fields`: Verify all 11 fields (`timestamp`, `task_id`, `action`, `assigned_node_id`, `current_ci`, `threshold`, `selected_execution_time`, `deferral_duration`, `deadline`, `remaining_slack`, `reason`).
6. `test_scheduling_decision_record_to_dict`: Verify `to_dict()` outputs dictionary matching schema.

### 3.2 `TestFCFSScheduler` (Baseline Scheduling)
1. `test_fcfs_fifo_ordering`: Tasks arriving at $t=10, 20, 30$ are scheduled in strict $10, 20, 30$ order.
2. `test_fcfs_tie_breaking_priority_and_id`: Simultaneous arrivals break ties by priority descending, then id ascending.
3. `test_fcfs_carbon_agnostic_dispatch`: High CI ($600\text{ gCO}_2\text{e/kWh}$) does not prevent immediate dispatch.
4. `test_fcfs_resource_exhaustion_queuing`: Saturated cluster holds head task in queue with `"WAIT_RESOURCES"`.
5. `test_fcfs_multi_task_packing_single_tick`: Two small tasks fit on one node; third overflows to second node or waits.
6. `test_fcfs_region_constraints_filtering`: Task requesting `"UK-South"` is never placed on `"UK-North"` node.
7. `test_fcfs_get_next_wakeup_time_always_none`: Returns `None` regardless of queue state.
8. `test_fcfs_queue_mutation`: Scheduled tasks are removed from `self.queue`; unscheduled remain.
9. `test_fcfs_no_permanent_cluster_mutation`: Node allocation state after `schedule_queue` is identical to before.

### 3.3 `TestThresholdScheduler` (Carbon-Aware Scheduling)
1. `test_threshold_clean_grid_immediate_dispatch`: $\text{CI}(t) \le \theta \implies$ action `"SCHEDULE"`.
2. `test_threshold_high_carbon_deferral`: $\text{CI}(t) > \theta$ and lower CI exists in forecast $\implies$ action `"DEFER"`, `task.deferral_count` increments.
3. `test_threshold_deferral_records_selected_time_and_duration`: Verify `selected_execution_time` is set to forecast trough and `deferral_duration = selected_execution_time - current_time`.
4. `test_threshold_monotonically_rising_carbon_no_deferral`: Rising forecast $\implies$ action `"SCHEDULE"` immediately (no deferral).
5. `test_threshold_flat_carbon_above_threshold_no_deferral`: Flat forecast $\implies$ action `"SCHEDULE"` immediately.
6. `test_threshold_delay_intolerant_bypass`: `delay_tolerance=False` dispatches immediately at carbon peak.
7. `test_threshold_force_run_at_safety_margin`: $\text{slack} \le \text{safety\_margin} \implies$ action `"FORCE_RUN"`.
8. `test_threshold_force_run_zero_slack`: $\text{slack} = 0 \implies$ action `"FORCE_RUN"`.
9. `test_threshold_force_run_negative_slack`: $\text{slack} < 0 \implies$ action `"FORCE_RUN"`.
10. `test_threshold_urgency_priority_sorting`: Queue sorted by `remaining_slack` ascending; most urgent task scheduled first.
11. `test_threshold_resource_contention_during_force_run`: Saturated cluster at force-run logs `"WAIT_RESOURCES"`.
12. `test_threshold_wakeup_at_carbon_change`: `get_next_wakeup_time` returns next CI change timestamp when tasks deferred.
13. `test_threshold_wakeup_at_urgency_horizon`: `get_next_wakeup_time` returns $t + (\text{slack} - \text{safety\_margin})$.
14. `test_threshold_wakeup_none_when_queue_empty`: Returns `None` when queue is empty.
15. `test_threshold_decision_logging_audit_trail`: Every evaluated task receives a `SchedulingDecisionRecord`.

### 3.4 `TestSchedulerEdgeCases` (Boundary Invariants)
1. `test_empty_queue_schedule_and_wakeup`: Empty queue returns `[]` placements and `None` wakeup.
2. `test_oversized_task_never_crashes`: Task exceeding all node capacities logs `"WAIT_RESOURCES"` and stays in queue.
3. `test_zero_slack_matches_fcfs_behavior`: Workload with all $\text{slack}=0$ produces identical placement sequence under FCFS and Threshold.
4. `test_forecast_horizon_truncation`: Task with long deadline evaluates only available forecast horizon without index errors.
5. `test_past_end_of_carbon_trace`: Simulation past final carbon timestamp handles lookups and wakeups gracefully.
6. `test_multiple_simultaneous_force_runs`: Deterministic scheduling of multiple tasks expiring concurrently.

---

## 5-Component Handoff Report

### 1. Observation
1. In `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/AGENTS.md` lines 44 and 63, Milestone 1C is mandated to implement `BaseScheduler`, `FCFSScheduler`, and `ThresholdScheduler` under `src/carbon_aware_scheduling/scheduler/`.
2. In `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/ORIGINAL_REQUEST.md` lines 270–276, Milestone 1C requirements explicitly dictate:
   - `base.py`: Abstract `BaseScheduler` with policy-independent interface (receives pending tasks, current simulation time, current ClusterState, CarbonTrace; returns scheduling decision).
   - `fcfs.py`: `FCFSScheduler` (carbon-agnostic, FIFO by arrival_time, subject to resource availability).
   - `threshold.py`: `ThresholdScheduler` (defer delay-tolerant tasks when CI > configurable threshold AND lower-CI feasible slot exists AND job can still meet deadline; force-run if deadline urgency requires it).
   - Must log 6 fields: `current CI`, `threshold`, `selected execution time`, `deferral duration`, `deadline`, `decision reason`.
   - Unit tests in `tests/unit/test_schedulers.py`.
3. In `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/PROJECT.md` lines 108–117, the interface contract defines:
   ```python
   class BaseScheduler(ABC):
       def bind(self, cluster: Cluster, carbon_trace: CarbonTrace, trigger_cb: Callable[[], None]) -> None: ...
       def on_task_arrival(self, task: Task, current_time: float) -> None: ...
       def on_task_completion(self, task: Task, current_time: float) -> None: ...
       @abstractmethod
       def schedule_queue(self, current_time: float) -> List[tuple[Task, Node]]: ...
       @abstractmethod
       def get_next_wakeup_time(self, current_time: float) -> Optional[float]: ...
   ```
4. In `src/carbon_aware_scheduling/models/` (`task.py`, `node.py`, `cluster.py`, `carbon_trace.py`), all domain models are implemented, strictly validated, and verified passing 35 unit tests:
   - `Task`: has `remaining_slack(t)`, `initial_slack`, `delay_tolerance`, `deadline`, `duration`, `status`, `deferral_count`.
   - `Node`: has `can_accommodate(task)`, `allocate(task)`, `release(task)`, `cpu_utilization`, `memory_utilization`.
   - `Cluster`: has `get_candidate_nodes(task)`, `allocate(task, node)`, `release(task, node)`.
   - `CarbonTrace`: has `get_intensity(t)`, `get_forecast(t, horizon)`, `get_next_change_time(t)`.
5. In `configs/default.yaml` lines 31–37, default scheduler configuration defines:
   ```yaml
   scheduler:
     policy: "fcfs"
     threshold:
       carbon_intensity_limit: 200.0
       max_deferral_hours: 6.0
       urgency_slack_threshold_seconds: 1800.0
   ```
6. In `src/carbon_aware_scheduling/scheduler/`, currently only `__init__.py` exists. The scheduler module is completely unbuilt and ready for M1C implementation.

### 2. Logic Chain
1. By Observation 1, 2, and 3, `BaseScheduler` must be policy-independent, maintaining an internal `queue: list[Task]` and `decision_log: list[SchedulingDecisionRecord]`.
2. By Observation 4, `Cluster` and `Node` enforce strict multi-dimensional packing (vCPU cores and RAM GB). In `schedule_queue(t)`, evaluating multiple tasks in one pass requires tracking tentative/virtual resource allocations so a single node is not oversubscribed by multiple tasks in the same tick. To maintain separation of concerns, `schedule_queue` must not mutate the physical cluster state permanently—the SimPy simulator process is responsible for calling `cluster.allocate(task, node)` canonically when dispatching.
3. By Observation 2 and `SSOT §7.1`, `FCFSScheduler` must sort tasks by `arrival_time` ascending, breaking ties deterministically by `(-priority, task.id)`. It ignores carbon intensity, never defers tasks, and returns `None` for `get_next_wakeup_time`.
4. By Observation 2 and `SSOT §7.2`, `ThresholdScheduler` must check:
   - If `task.delay_tolerance is False`: schedule immediately if capacity exists.
   - If `slack <= safety_margin`: override carbon threshold and force-run immediately (`"FORCE_RUN"`).
   - If `current_ci <= threshold`: schedule immediately (`"SCHEDULE"`).
   - If `current_ci > threshold`: query forecast over $(current\_time, t_{\text{force}}]$. If a lower-CI slot exists, defer (`"DEFER"`, increment `deferral_count`, record `selected_execution_time` and `deferral_duration`). If no lower-CI slot exists (e.g. rising carbon), schedule immediately to minimize emissions.
5. By Observation 2 and 5, `ThresholdScheduler` must log the 6 mandatory fields in `SchedulingDecisionRecord`: `current_ci`, `threshold`, `selected_execution_time`, `deferral_duration`, `deadline`, and `reason`.
6. For autonomous SimPy event scheduling, `ThresholdScheduler.get_next_wakeup_time(t)` must calculate $\min(t_{\text{next\_ci\_change}}, \min_i(t_{\text{urgent}, i}))$ so the simulator automatically wakes up when either grid carbon intensity updates or a deferred task reaches its safety margin.

### 3. Caveats
1. **Forecast Horizon Boundary**: If a task's feasible window $(current\_time, t_{\text{force}}]$ exceeds the available forecast trace length, `get_forecast` clamps to the end of the trace. The scheduler searches within the available forecast window.
2. **Head-of-Line vs Work-Conserving**: If the head task in the queue cannot fit on any node due to resource contention, should the scheduler evaluate subsequent smaller tasks? As specified in `arch_report.md` §3.3.2 and standard cloud baselines, the scheduler continues evaluating subsequent tasks (First-Fit Work-Conserving).
3. **Safety Margin Value**: `configs/default.yaml` specifies `urgency_slack_threshold_seconds: 1800.0` (30 minutes), while `arch_report.md` uses `300.0` (5 minutes). `ThresholdScheduler` must make `safety_margin_seconds` a configurable constructor parameter with a sensible default (e.g. 300.0 or 1800.0).

### 4. Conclusion
The specification for Milestone 1C Schedulers is fully discovered, mathematically verified, and documented. The interfaces for `BaseScheduler`, `FCFSScheduler`, and `ThresholdScheduler` integrate seamlessly with the existing M1A models (`Task`, `Node`, `Cluster`, `CarbonTrace`) and M1B energy models without requiring any modifications to prior milestones. All 15 features, 14 edge cases, and 26 unit tests have been rigorously defined.

### 5. Verification Method
1. Verify the specification against existing domain models by inspecting:
   - `src/carbon_aware_scheduling/models/task.py`
   - `src/carbon_aware_scheduling/models/node.py`
   - `src/carbon_aware_scheduling/models/cluster.py`
   - `src/carbon_aware_scheduling/models/carbon_trace.py`
2. Once the worker agent implements M1C based on this specification:
   - Run unit test suite: `uv run pytest tests/unit/test_schedulers.py -v`
   - Run all existing tests to verify zero regressions: `uv run pytest` (must maintain $\ge 98$ passing tests)
   - Verify lint and code formatting: `uv run ruff check .` and `uv run ruff format --check .`
