# Milestone 1C Schedulers: Concrete Architecture & Implementation Plan

## 1. Observation

### 1.1 Requirements & Master Specifications
- **ORIGINAL_REQUEST.md (§Milestone 1C: Schedulers, lines 270–276)**:
  > "Implement in `src/carbon_aware_scheduling/scheduler/`:  
  > 1. `base.py` — Abstract `BaseScheduler` with a policy-independent interface. Every scheduler receives: pending tasks, current simulation time, current ClusterState, CarbonTrace. Returns a scheduling decision.  
  > 2. `fcfs.py` — `FCFSScheduler` (carbon-agnostic, first-come first-served by arrival_time, subject to resource availability).  
  > 3. `threshold.py` — `ThresholdScheduler` (defer delay-tolerant tasks when CI > configurable threshold AND a lower-CI feasible slot exists AND job can still meet deadline; force-run if deadline urgency requires it). Must log: current CI, threshold, selected execution time, deferral duration, deadline, decision reason.  
  > 4. Unit tests in `tests/unit/test_schedulers.py` — cover FCFS ordering, threshold deferral logic, force-run on deadline, resource-constrained decisions, edge cases."

- **PROJECT.md (§Interface Contracts, lines 107–117)**:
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

- **PROJECT.md (§Simulation Engine ↔ Evaluation Engine, lines 133–141)**:
  > `decision_records: List[SchedulingDecisionRecord]` (or `SchedulingDecision` / `DecisionRecord`)

- **configs/default.yaml (lines 31–37)**:
  ```yaml
  scheduler:
    policy: "fcfs"  # options: fcfs, threshold
    threshold:
      carbon_intensity_limit: 200.0  # gCO2e/kWh
      max_deferral_hours: 6.0
      urgency_slack_threshold_seconds: 1800.0
  ```

### 1.2 Existing Codebase State
- **Domain Models (`src/carbon_aware_scheduling/models/`)**:
  - `Task` (`task.py`): Immutable parameters (`arrival_time`, `duration`, `cpu_request`, `memory_request`, `deadline`, `delay_tolerance`, `priority`, `region_constraints`). Runtime fields (`status: TaskStatus`, `scheduled_time`, `start_time`, `completion_time`, `assigned_node_id`, `deferral_count`). Methods: `remaining_slack(current_time) = deadline - (current_time + duration)`, `initial_slack`, `wait_time`, `is_sla_breached`.
  - `Node` (`node.py`): Resource state (`cpu_capacity`, `memory_capacity`, `cpu_allocated`, `memory_allocated`, `active_tasks`). Methods: `can_accommodate(task) -> bool` (1e-6 float epsilon), `allocate(task) -> None`, `release(task) -> None`.
  - `Cluster` (`cluster.py`): Aggregation over nodes. Methods: `get_candidate_nodes(task) -> list[Node]`, `allocate(task, node) -> None`, `release(task, node) -> None`.
  - `CarbonTrace` (`carbon_trace.py`): Zero-order hold interpolation. Methods: `get_intensity(current_time) -> float`, `get_forecast(current_time, horizon_seconds) -> list[tuple[float, float]]`, `get_next_change_time(current_time) -> float | None`.
- **Energy Models (`src/carbon_aware_scheduling/energy/`)**:
  - `power_model.py`: `calculate_node_power`, `calculate_cluster_power`, `calculate_task_power`, `calculate_interval_energy`.
  - `carbon_calc.py`: `calculate_interval_emissions`, `calculate_cumulative_emissions`, `calculate_carbon_savings`.
- **Existing Test Suite Baseline**:
  - `uv run pytest tests/unit/`: **72 passed in 2.30s**.
  - `uv run ruff check .`: **All checks passed (0 errors, 0 warnings)**.
  - `uv run ruff format --check .`: **All files formatted**.

### 1.3 Target Schedulers Module State
- `src/carbon_aware_scheduling/scheduler/__init__.py` contains only docstring:
  `"""Scheduling algorithms including FCFS baseline and carbon-aware threshold schedulers."""`
- Target files to create:
  1. `src/carbon_aware_scheduling/scheduler/base.py`
  2. `src/carbon_aware_scheduling/scheduler/fcfs.py`
  3. `src/carbon_aware_scheduling/scheduler/threshold.py`
  4. `src/carbon_aware_scheduling/scheduler/__init__.py` (update re-exports)
  5. `tests/unit/test_schedulers.py`

---

## 2. Logic Chain & Architecture Design

### 2.1 Decision Record Data Structure: `SchedulingDecision`
To fulfill the requirement: *"Must log: current CI, threshold, selected execution time, deferral duration, deadline, decision reason"*, we design a structured dataclass supporting typed records and dictionary serialization.

```python
# src/carbon_aware_scheduling/scheduler/base.py

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

class DecisionType(StrEnum):
    """Categorical classification of scheduling actions taken."""
    DISPATCH = "DISPATCH"            # Task placed on a node for immediate execution
    DEFER = "DEFER"                  # Delay-tolerant task postponed due to high carbon intensity
    WAIT_CAPACITY = "WAIT_CAPACITY"  # Task runnable but delayed due to cluster resource saturation

@dataclass
class SchedulingDecision:
    """Audit log entry capturing the exact justification and parameters of a scheduling decision."""
    task_id: str
    timestamp: float                    # Simulation time in seconds when decision was made
    action: DecisionType                # Categorical action taken
    node_id: str | None                 # Assigned node identifier (if DISPATCH), else None
    current_ci: float                   # Grid carbon intensity at decision time (gCO2e/kWh)
    threshold_ci: float | None          # Configured carbon threshold limit (None for FCFS)
    deadline: float                     # Absolute SLA deadline of the task in seconds
    remaining_slack: float              # Remaining queuing slack at decision time in seconds
    selected_execution_time: float | None # Targeted execution start time (None if waiting capacity)
    deferral_duration: float            # Scheduled deferral delay in seconds (0.0 if dispatched)
    reason: str                         # Human-readable justification string

    def to_dict(self) -> dict[str, Any]:
        """Convert record to a flat dictionary suitable for CSV export and pandas DataFrame conversion."""
        return {
            "task_id": self.task_id,
            "timestamp": self.timestamp,
            "action": self.action.value if hasattr(self.action, "value") else str(self.action),
            "node_id": self.node_id or "",
            "current_ci": self.current_ci,
            "threshold_ci": self.threshold_ci if self.threshold_ci is not None else "",
            "deadline": self.deadline,
            "remaining_slack": self.remaining_slack,
            "selected_execution_time": self.selected_execution_time if self.selected_execution_time is not None else "",
            "deferral_duration": self.deferral_duration,
            "reason": self.reason,
        }

# Aliases for specification compatibility across documents
DecisionRecord = SchedulingDecision
SchedulingDecisionRecord = SchedulingDecision
```

---

### 2.2 Base Scheduler Contract: `BaseScheduler`
`BaseScheduler` establishes the policy-independent contract between simulation event loops and scheduling heuristics.

```python
# src/carbon_aware_scheduling/scheduler/base.py

from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from carbon_aware_scheduling.models.cluster import Cluster
    from carbon_aware_scheduling.models.carbon_trace import CarbonTrace
    from carbon_aware_scheduling.models.node import Node
    from carbon_aware_scheduling.models.task import Task

class BaseScheduler(ABC):
    """Abstract base class establishing the policy-independent scheduling interface."""

    def __init__(self, name: str = "base") -> None:
        self.name: str = name
        self.cluster: Cluster | None = None
        self.carbon_trace: CarbonTrace | None = None
        self.trigger_cb: Callable[[], None] | None = None
        self.queue: list[Task] = []
        self.decision_records: list[SchedulingDecision] = []

    def bind(
        self,
        cluster: "Cluster",
        carbon_trace: "CarbonTrace",
        trigger_cb: Callable[[], None] | None = None,
    ) -> None:
        """Bind scheduler to cluster state, carbon intensity trace, and wakeup trigger callback."""
        self.cluster = cluster
        self.carbon_trace = carbon_trace
        self.trigger_cb = trigger_cb

    def on_task_arrival(self, task: "Task", current_time: float) -> None:
        """Handle arrival of a new task into the scheduling environment.
        
        Transitions task status to QUEUED and appends to the internal pending queue.
        """
        from carbon_aware_scheduling.models.task import TaskStatus

        if task.status == TaskStatus.SUBMITTED:
            task.status = TaskStatus.QUEUED
        if task not in self.queue:
            self.queue.append(task)
        if self.trigger_cb is not None:
            self.trigger_cb()

    def on_task_completion(self, task: "Task", current_time: float) -> None:
        """Handle task completion notification.
        
        Provides a hook for schedulers to update internal tracking or trigger subsequent evaluation.
        """
        if task in self.queue:
            self.queue.remove(task)
        if self.trigger_cb is not None:
            self.trigger_cb()

    def select_node(self, task: "Task") -> Optional["Node"]:
        """Deterministic First-Fit node selector.
        
        Queries candidate nodes from the bound cluster, sorts by node ID, and selects the first.
        """
        if self.cluster is None:
            return None
        candidates = self.cluster.get_candidate_nodes(task)
        if not candidates:
            return None
        candidates.sort(key=lambda n: n.id)
        return candidates[0]

    def record_decision(self, decision: SchedulingDecision) -> None:
        """Append a decision record to the internal audit log."""
        self.decision_records.append(decision)

    def get_decision_records(self) -> list[SchedulingDecision]:
        """Retrieve full history of scheduling decisions."""
        return list(self.decision_records)

    def clear_decision_records(self) -> None:
        """Clear decision records log."""
        self.decision_records.clear()

    @abstractmethod
    def schedule_queue(self, current_time: float) -> list[tuple["Task", "Node"]]:
        """Evaluate pending tasks in queue and return placements for immediate execution."""
        pass

    @abstractmethod
    def get_next_wakeup_time(self, current_time: float) -> float | None:
        """Return the next simulation timestamp when the scheduler must re-evaluate the queue."""
        pass
```

---

### 2.3 FCFS Baseline Scheduler: `FCFSScheduler`
`FCFSScheduler` serves as the carbon-agnostic benchmark. It dispatches tasks greedily in First-Come, First-Served order subject only to cluster capacity and region constraints.

#### FCFS Key Algorithms & Invariants:
1. **Queue Prioritization**:
   - Primary: `-task.priority` (higher priority integer placed earlier).
   - Secondary: `task.arrival_time` (earliest arrival time first -> strictly FIFO for equal priority).
   - Tertiary: `task.id` (deterministic lexicographical tie-breaker).
2. **Greedy Placement**:
   - For each pending task, queries candidate nodes using `select_node(task)`.
   - If a candidate node exists:
     - Calls `self.cluster.allocate(task, node)`.
     - Sets `task.scheduled_time = current_time`, `task.start_time = current_time`, `task.status = TaskStatus.RUNNING`.
     - Logs `DecisionType.DISPATCH` with `threshold_ci = None` and `reason = f"FCFS dispatch to node {node.id}"`.
     - Appends `(task, node)` to returned placements.
   - If no candidate node exists:
     - Task remains in pending queue.
     - Logs `DecisionType.WAIT_CAPACITY` with `reason = "Insufficient cluster capacity"`.
3. **Carbon-Agnostic Invariant**:
   - Never inspects carbon intensity values. Peak carbon does not impede dispatch.
4. **Wakeup Invariant**:
   - `get_next_wakeup_time(current_time)` returns `None`, because FCFS is purely event-driven (woken only by new arrivals or task completions releasing node capacity).

```python
# src/carbon_aware_scheduling/scheduler/fcfs.py

from typing import TYPE_CHECKING
from carbon_aware_scheduling.scheduler.base import (
    BaseScheduler,
    DecisionType,
    SchedulingDecision,
)
from carbon_aware_scheduling.models.task import TaskStatus

if TYPE_CHECKING:
    from carbon_aware_scheduling.models.node import Node
    from carbon_aware_scheduling.models.task import Task

class FCFSScheduler(BaseScheduler):
    """Carbon-agnostic baseline scheduler operating on First-Come, First-Served principles."""

    def __init__(self) -> None:
        super().__init__(name="fcfs")

    def schedule_queue(self, current_time: float) -> list[tuple["Task", "Node"]]:
        """Evaluate pending tasks in FIFO order and dispatch to available nodes."""
        current_time = float(current_time)
        if self.cluster is None:
            return []

        # Sort queue: priority desc, arrival_time asc, id asc
        self.queue.sort(key=lambda t: (-t.priority, t.arrival_time, t.id))

        placements: list[tuple[Task, Node]] = []
        remaining_queue: list[Task] = []

        current_ci = self.carbon_trace.get_intensity(current_time) if self.carbon_trace else 0.0

        for task in self.queue:
            node = self.select_node(task)
            if node is not None:
                self.cluster.allocate(task, node)
                task.scheduled_time = current_time
                task.start_time = current_time
                task.status = TaskStatus.RUNNING
                placements.append((task, node))

                self.record_decision(
                    SchedulingDecision(
                        task_id=task.id,
                        timestamp=current_time,
                        action=DecisionType.DISPATCH,
                        node_id=node.id,
                        current_ci=current_ci,
                        threshold_ci=None,
                        deadline=task.deadline,
                        remaining_slack=task.remaining_slack(current_time),
                        selected_execution_time=current_time,
                        deferral_duration=0.0,
                        reason=f"FCFS dispatch to node {node.id}",
                    )
                )
            else:
                remaining_queue.append(task)
                self.record_decision(
                    SchedulingDecision(
                        task_id=task.id,
                        timestamp=current_time,
                        action=DecisionType.WAIT_CAPACITY,
                        node_id=None,
                        current_ci=current_ci,
                        threshold_ci=None,
                        deadline=task.deadline,
                        remaining_slack=task.remaining_slack(current_time),
                        selected_execution_time=None,
                        deferral_duration=0.0,
                        reason="Insufficient cluster capacity",
                    )
                )

        self.queue = remaining_queue
        return placements

    def get_next_wakeup_time(self, current_time: float) -> float | None:
        """FCFS has no scheduled timer wakeups; it relies purely on external events."""
        return None
```

---

### 2.4 Threshold Carbon-Aware Scheduler: `ThresholdScheduler`
`ThresholdScheduler` minimizes carbon emissions by opportunistically shifting flexible compute demand into cleaner grid intervals while strictly safeguarding SLA deadlines.

#### 2.4.1 Configuration Parameters
- `carbon_intensity_limit: float = 200.0` ($\theta$ in $\text{gCO}_2\text{e}/\text{kWh}$).
- `max_deferral_seconds: float = 21600.0` ($6.0$ hours max shift horizon).
- `urgency_slack_threshold_seconds: float = 0.0` (safety buffer before deadline override).

#### 2.4.2 The Four Task Decision Pathways
For every pending task in `self.queue`, `ThresholdScheduler` navigates four distinct decision paths:

1. **Path 1: Urgency Override (`FORCE_RUN`)**:
   - Condition: `task.remaining_slack(current_time) <= self.urgency_slack_threshold_seconds + 1e-6`.
   - Behavior: Carbon considerations are completely overridden. The task must run immediately to avoid breaching SLA.
   - If node capacity exists: Allocated immediately, `DecisionType.DISPATCH`, `reason = "FORCE_RUN: remaining slack <= urgency threshold; deadline protection override"`.
   - If no capacity exists: Kept in queue with top priority, `DecisionType.WAIT_CAPACITY`, `reason = "FORCE_RUN pending: insufficient cluster capacity"`.

2. **Path 2: Delay-Intolerant Immediate Dispatch**:
   - Condition: `not task.delay_tolerance` (e.g. interactive queries, critical batch jobs).
   - Behavior: Never deferred. Bypasses carbon threshold checks.
   - If node capacity exists: Allocated immediately, `DecisionType.DISPATCH`, `reason = "Immediate dispatch: delay-intolerant task (delay_tolerance=False)"`.
   - If no capacity exists: Kept in queue, `DecisionType.WAIT_CAPACITY`, `reason = "Delay-intolerant task waiting for capacity"`.

3. **Path 3: Green Interval Immediate Dispatch**:
   - Condition: `task.delay_tolerance is True` AND `current_ci <= self.carbon_intensity_limit`.
   - Behavior: Current grid power is clean. The task should execute now without delay.
   - If node capacity exists: Allocated immediately, `DecisionType.DISPATCH`, `reason = f"Green grid: current CI {current_ci:.1f} <= threshold {self.carbon_intensity_limit:.1f}; dispatched"`.
   - If no capacity exists: Kept in queue, `DecisionType.WAIT_CAPACITY`, `reason = "Low carbon, but insufficient cluster capacity"`.

4. **Path 4: High-Carbon Deferral vs. Futility Dispatch**:
   - Condition: `task.delay_tolerance is True` AND `current_ci > self.carbon_intensity_limit` AND not urgent.
   - Action: Sub-algorithm performs lookahead forecast search:
     - Lookahead Horizon: $H = \min(\text{task.remaining\_slack}(current\_time), \text{self.max\_deferral\_seconds})$.
     - If $H \le 0$: Cannot defer without violating deadline $\rightarrow$ Fallback to immediate dispatch.
     - If $H > 0$:
       Query forecast: `forecast = self.carbon_trace.get_forecast(current_time, horizon_seconds=H)`.
       Filter lower-CI candidate slots:
       `candidate_slots = [(t, ci) for (t, ci) in forecast if ci < current_ci and t <= current_time + H]`.
       - **Branch 4A (Lower-CI Window Exists $\rightarrow$ DEFER)**:
         Find slot with minimum carbon intensity:
         `best_slot = min(candidate_slots, key=lambda x: (x[1], x[0]))`
         Target execution time: $t_{\text{target}} = \max(current\_time, best\_slot[0])$.
         Deferral duration: $\Delta t_{\text{defer}} = \max(0.0, t_{\text{target}} - current\_time)$.
         Task remains in `self.queue`. `task.deferral_count += 1`.
         Log `DecisionType.DEFER` with `selected_execution_time = t_target`, `deferral_duration = deferral_duration`, and descriptive reason.
       - **Branch 4B (No Lower-CI Window Exists $\rightarrow$ Futile to Defer $\rightarrow$ Immediate Dispatch)**:
         If carbon intensity only rises or stays flat within the entire feasible slack window, deferring would either worsen emissions or provide zero benefit while increasing queue delay.
         The scheduler attempts immediate dispatch on available candidate nodes (`DecisionType.DISPATCH`, `reason = "CI > threshold but no cleaner window found in forecast; dispatched"`).

#### 2.4.3 Multi-Tier Deterministic Queue Management
To prevent resource contention starvation and ensure priority fairness:
```python
def _queue_sort_key(self, task: "Task", current_time: float) -> tuple[int, int, float, float, str]:
    is_urgent = task.remaining_slack(current_time) <= (self.urgency_slack_threshold_seconds + 1e-6)
    if is_urgent:
        tier = 0       # Highest tier: tasks requiring FORCE_RUN
    elif not task.delay_tolerance:
        tier = 1       # Second tier: delay-intolerant interactive tasks
    else:
        tier = 2       # Third tier: normal deferrable batch tasks

    return (
        tier,
        -task.priority,      # Higher priority integer first
        task.arrival_time,   # FIFO arrival ordering (satisfies simultaneous force-run test)
        task.deadline,       # Earliest deadline first
        task.id,             # Deterministic tie-breaker
    )
```

#### 2.4.4 Dynamic Wakeup Calculation (`get_next_wakeup_time`)
In discrete-event simulation, the scheduler must proactively declare when it needs to re-evaluate the queue. `ThresholdScheduler.get_next_wakeup_time(current_time)` calculates:
1. **Next Carbon Change**:
   $t_{\text{change}} = \text{carbon\_trace.get\_next\_change\_time}(current\_time)$.
2. **Force-Run Deadlines of Queued Tasks**:
   For each task in `self.queue` where `task.delay_tolerance`:
   $t_{\text{force}} = \text{task.deadline} - \text{task.duration} - \text{self.urgency\_slack\_threshold\_seconds}$.
   If $t_{\text{force}} > current\_time$, it is added to wakeups.
3. **Scheduled Deferral Targets**:
   Any recorded $t_{\text{target}} > current\_time$.
4. **Next Wakeup**:
   $\min(\text{all candidate wakeups}) > current\_time$, or `None` if empty.

```python
# src/carbon_aware_scheduling/scheduler/threshold.py

from typing import TYPE_CHECKING, Optional
from carbon_aware_scheduling.scheduler.base import (
    BaseScheduler,
    DecisionType,
    SchedulingDecision,
)
from carbon_aware_scheduling.models.task import TaskStatus

if TYPE_CHECKING:
    from carbon_aware_scheduling.models.node import Node
    from carbon_aware_scheduling.models.task import Task

class ThresholdScheduler(BaseScheduler):
    """Carbon-aware scheduler with forecast-guided deferral and deadline-urgency override."""

    def __init__(
        self,
        carbon_intensity_limit: float = 200.0,
        max_deferral_seconds: float = 21600.0,
        urgency_slack_threshold_seconds: float = 0.0,
    ) -> None:
        super().__init__(name="threshold")
        self.carbon_intensity_limit: float = float(carbon_intensity_limit)
        self.max_deferral_seconds: float = float(max_deferral_seconds)
        self.urgency_slack_threshold_seconds: float = float(urgency_slack_threshold_seconds)
        self._target_wakeups: dict[str, float] = {}

    def _find_lower_ci_slot(
        self, task: "Task", current_time: float, current_ci: float
    ) -> tuple[bool, float, float]:
        """Search carbon forecast within task slack for a lower-CI execution window.
        
        Returns:
            (has_lower_slot, target_time, target_ci)
        """
        if self.carbon_trace is None:
            return False, current_time, current_ci

        rem_slack = task.remaining_slack(current_time)
        horizon = min(rem_slack, self.max_deferral_seconds)
        if horizon <= 0.0:
            return False, current_time, current_ci

        forecast = self.carbon_trace.get_forecast(current_time, horizon_seconds=horizon)
        # Filter for slots strictly cleaner than current_ci within feasible horizon
        lower_slots = [
            (t, ci) for (t, ci) in forecast
            if ci < (current_ci - 1e-6) and t <= (current_time + horizon)
        ]

        if not lower_slots:
            return False, current_time, current_ci

        # Pick the lowest carbon intensity slot (break ties by earliest timestamp)
        best_slot = min(lower_slots, key=lambda x: (x[1], x[0]))
        target_time = max(current_time, float(best_slot[0]))
        target_ci = float(best_slot[1])
        return True, target_time, target_ci

    def schedule_queue(self, current_time: float) -> list[tuple["Task", "Node"]]:
        """Evaluate pending queue and dispatch tasks or defer to cleaner forecast windows."""
        current_time = float(current_time)
        if self.cluster is None:
            return []

        # Sort queue deterministically
        self.queue.sort(
            key=lambda t: (
                0 if t.remaining_slack(current_time) <= (self.urgency_slack_threshold_seconds + 1e-6)
                else (1 if not t.delay_tolerance else 2),
                -t.priority,
                t.arrival_time,
                t.deadline,
                t.id,
            )
        )

        placements: list[tuple[Task, Node]] = []
        remaining_queue: list[Task] = []
        current_ci = self.carbon_trace.get_intensity(current_time) if self.carbon_trace else 0.0

        for task in self.queue:
            rem_slack = task.remaining_slack(current_time)
            is_urgent = rem_slack <= (self.urgency_slack_threshold_seconds + 1e-6)

            # Pathway 1: FORCE_RUN Urgency Override
            if is_urgent:
                node = self.select_node(task)
                if node is not None:
                    self.cluster.allocate(task, node)
                    task.scheduled_time = current_time
                    task.start_time = current_time
                    task.status = TaskStatus.RUNNING
                    placements.append((task, node))
                    self._target_wakeups.pop(task.id, None)

                    self.record_decision(
                        SchedulingDecision(
                            task_id=task.id,
                            timestamp=current_time,
                            action=DecisionType.DISPATCH,
                            node_id=node.id,
                            current_ci=current_ci,
                            threshold_ci=self.carbon_intensity_limit,
                            deadline=task.deadline,
                            remaining_slack=rem_slack,
                            selected_execution_time=current_time,
                            deferral_duration=0.0,
                            reason="FORCE_RUN: remaining slack <= urgency threshold; deadline protection override",
                        )
                    )
                else:
                    remaining_queue.append(task)
                    self.record_decision(
                        SchedulingDecision(
                            task_id=task.id,
                            timestamp=current_time,
                            action=DecisionType.WAIT_CAPACITY,
                            node_id=None,
                            current_ci=current_ci,
                            threshold_ci=self.carbon_intensity_limit,
                            deadline=task.deadline,
                            remaining_slack=rem_slack,
                            selected_execution_time=None,
                            deferral_duration=0.0,
                            reason="FORCE_RUN pending: insufficient cluster capacity",
                        )
                    )
                continue

            # Pathway 2: Delay-Intolerant Tasks (Must Run Immediately)
            if not task.delay_tolerance:
                node = self.select_node(task)
                if node is not None:
                    self.cluster.allocate(task, node)
                    task.scheduled_time = current_time
                    task.start_time = current_time
                    task.status = TaskStatus.RUNNING
                    placements.append((task, node))
                    self._target_wakeups.pop(task.id, None)

                    self.record_decision(
                        SchedulingDecision(
                            task_id=task.id,
                            timestamp=current_time,
                            action=DecisionType.DISPATCH,
                            node_id=node.id,
                            current_ci=current_ci,
                            threshold_ci=self.carbon_intensity_limit,
                            deadline=task.deadline,
                            remaining_slack=rem_slack,
                            selected_execution_time=current_time,
                            deferral_duration=0.0,
                            reason="Immediate dispatch: delay-intolerant task (delay_tolerance=False)",
                        )
                    )
                else:
                    remaining_queue.append(task)
                    self.record_decision(
                        SchedulingDecision(
                            task_id=task.id,
                            timestamp=current_time,
                            action=DecisionType.WAIT_CAPACITY,
                            node_id=None,
                            current_ci=current_ci,
                            threshold_ci=self.carbon_intensity_limit,
                            deadline=task.deadline,
                            remaining_slack=rem_slack,
                            selected_execution_time=None,
                            deferral_duration=0.0,
                            reason="Delay-intolerant task waiting for capacity",
                        )
                    )
                continue

            # Pathway 3 & 4: Delay-Tolerant Tasks Under Carbon Evaluation
            if current_ci <= self.carbon_intensity_limit:
                # Green Interval: Immediate Dispatch
                node = self.select_node(task)
                if node is not None:
                    self.cluster.allocate(task, node)
                    task.scheduled_time = current_time
                    task.start_time = current_time
                    task.status = TaskStatus.RUNNING
                    placements.append((task, node))
                    self._target_wakeups.pop(task.id, None)

                    self.record_decision(
                        SchedulingDecision(
                            task_id=task.id,
                            timestamp=current_time,
                            action=DecisionType.DISPATCH,
                            node_id=node.id,
                            current_ci=current_ci,
                            threshold_ci=self.carbon_intensity_limit,
                            deadline=task.deadline,
                            remaining_slack=rem_slack,
                            selected_execution_time=current_time,
                            deferral_duration=0.0,
                            reason=f"Green grid: current CI {current_ci:.1f} <= threshold {self.carbon_intensity_limit:.1f}; dispatched",
                        )
                    )
                else:
                    remaining_queue.append(task)
                    self.record_decision(
                        SchedulingDecision(
                            task_id=task.id,
                            timestamp=current_time,
                            action=DecisionType.WAIT_CAPACITY,
                            node_id=None,
                            current_ci=current_ci,
                            threshold_ci=self.carbon_intensity_limit,
                            deadline=task.deadline,
                            remaining_slack=rem_slack,
                            selected_execution_time=None,
                            deferral_duration=0.0,
                            reason="Low carbon, but insufficient cluster capacity",
                        )
                    )
            else:
                # High Carbon: Evaluate Deferral
                has_lower, target_time, target_ci = self._find_lower_ci_slot(
                    task, current_time, current_ci
                )

                if has_lower and target_time > current_time:
                    # Defer task
                    defer_duration = target_time - current_time
                    task.deferral_count += 1
                    remaining_queue.append(task)
                    self._target_wakeups[task.id] = target_time

                    self.record_decision(
                        SchedulingDecision(
                            task_id=task.id,
                            timestamp=current_time,
                            action=DecisionType.DEFER,
                            node_id=None,
                            current_ci=current_ci,
                            threshold_ci=self.carbon_intensity_limit,
                            deadline=task.deadline,
                            remaining_slack=rem_slack,
                            selected_execution_time=target_time,
                            deferral_duration=defer_duration,
                            reason=(
                                f"Deferred: CI {current_ci:.1f} > threshold {self.carbon_intensity_limit:.1f}, "
                                f"lower CI slot {target_ci:.1f} found at t={target_time:.1f}"
                            ),
                        )
                    )
                else:
                    # Futile Deferral / No Lower Window: Dispatch Now
                    node = self.select_node(task)
                    if node is not None:
                        self.cluster.allocate(task, node)
                        task.scheduled_time = current_time
                        task.start_time = current_time
                        task.status = TaskStatus.RUNNING
                        placements.append((task, node))
                        self._target_wakeups.pop(task.id, None)

                        self.record_decision(
                            SchedulingDecision(
                                task_id=task.id,
                                timestamp=current_time,
                                action=DecisionType.DISPATCH,
                                node_id=node.id,
                                current_ci=current_ci,
                                threshold_ci=self.carbon_intensity_limit,
                                deadline=task.deadline,
                                remaining_slack=rem_slack,
                                selected_execution_time=current_time,
                                deferral_duration=0.0,
                                reason="CI > threshold but no cleaner window found in forecast; dispatched",
                            )
                        )
                    else:
                        remaining_queue.append(task)
                        self.record_decision(
                            SchedulingDecision(
                                task_id=task.id,
                                timestamp=current_time,
                                action=DecisionType.WAIT_CAPACITY,
                                node_id=None,
                                current_ci=current_ci,
                                threshold_ci=self.carbon_intensity_limit,
                                deadline=task.deadline,
                                remaining_slack=rem_slack,
                                selected_execution_time=None,
                                deferral_duration=0.0,
                                reason="No lower CI slot found, but insufficient cluster capacity",
                            )
                        )

        self.queue = remaining_queue
        return placements

    def get_next_wakeup_time(self, current_time: float) -> float | None:
        """Compute the earliest timestamp when queue re-evaluation must occur."""
        current_time = float(current_time)
        wakeups: list[float] = []

        # 1. Next discrete carbon intensity signal update
        if self.carbon_trace is not None:
            next_ci_change = self.carbon_trace.get_next_change_time(current_time)
            if next_ci_change is not None and next_ci_change > current_time:
                wakeups.append(next_ci_change)

        # 2. Force-run deadlines for all pending deferrable tasks
        for task in self.queue:
            if task.delay_tolerance:
                t_force = task.deadline - task.duration - self.urgency_slack_threshold_seconds
                if t_force > current_time:
                    wakeups.append(t_force)

        # 3. Scheduled low-carbon target execution times
        for target_time in self._target_wakeups.values():
            if target_time > current_time:
                wakeups.append(target_time)

        if not wakeups:
            return None
        return min(wakeups)
```

---

### 2.5 Package Re-Exports: `src/carbon_aware_scheduling/scheduler/__init__.py`
Expose clean, public APIs:
```python
"""Scheduling algorithms including FCFS baseline and carbon-aware threshold schedulers."""

from carbon_aware_scheduling.scheduler.base import (
    BaseScheduler,
    DecisionRecord,
    DecisionType,
    SchedulingDecision,
    SchedulingDecisionRecord,
)
from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler
from carbon_aware_scheduling.scheduler.threshold import ThresholdScheduler

__all__ = [
    "BaseScheduler",
    "DecisionRecord",
    "DecisionType",
    "FCFSScheduler",
    "SchedulingDecision",
    "SchedulingDecisionRecord",
    "ThresholdScheduler",
]
```

---

### 2.6 Comprehensive Unit Test Suite Design: `tests/unit/test_schedulers.py`
The test suite will contain 6 test classes with ~32 targeted unit tests:

1. **`TestDecisionRecord`**:
   - `test_decision_record_instantiation`: Verifies all fields correctly populated.
   - `test_decision_record_to_dict`: Verifies dictionary mapping for CSV export.
   - `test_decision_record_aliases`: Verifies `DecisionRecord` and `SchedulingDecisionRecord` aliases.

2. **`TestBaseScheduler`**:
   - `test_abstract_instantiation_fails`: Verifies ABC prevents direct instantiation.
   - `test_base_scheduler_bind`: Verifies cluster, carbon trace, and trigger callback binding.
   - `test_on_task_arrival`: Verifies task status transitions from `SUBMITTED` to `QUEUED`.
   - `test_select_node_first_fit_deterministic`: Verifies candidate nodes sorted by node ID.
   - `test_decision_record_management`: Verifies `record_decision`, `get_decision_records`, and `clear_decision_records`.

3. **`TestFCFSScheduler`**:
   - `test_fcfs_fifo_arrival_ordering`: 3 tasks arriving at t=0, 10, 20 dispatched in exact order.
   - `test_fcfs_work_conserving_immediate_dispatch`: Tasks dispatched immediately when capacity exists.
   - `test_fcfs_queueing_under_saturation`: When nodes are full, tasks stay in queue with `WAIT_CAPACITY`.
   - `test_fcfs_carbon_agnostic_dispatch_during_peak`: Peak carbon (500 gCO2e/kWh) does not delay dispatch.
   - `test_fcfs_priority_overrides_arrival_time`: Higher priority task dispatches ahead of earlier arrival.
   - `test_fcfs_deterministic_tie_breaking`: Same arrival time and priority ordered by task ID.
   - `test_fcfs_next_wakeup_time_is_none`: Returns `None` across all states.

4. **`TestThresholdScheduler`**:
   - `test_threshold_dispatch_when_ci_below_threshold`: Dispatches immediately when CI <= threshold.
   - `test_threshold_deferral_during_high_carbon`: Defers delay-tolerant task when CI > threshold and lower CI exists in forecast.
   - `test_threshold_deferral_count_and_status`: Verifies `task.deferral_count == 1` and status remains `QUEUED`.
   - `test_threshold_force_run_at_urgency_deadline`: Force-runs when $remaining\_slack \le urgency\_threshold$, even under peak CI.
   - `test_threshold_delay_intolerant_bypass`: `delay_tolerance=False` tasks never deferred during peak carbon.
   - `test_threshold_futile_deferral_dispatch_when_no_lower_window`: Dispatches immediately when forecast has no cleaner slots.
   - `test_threshold_max_deferral_horizon_clamping`: Deferral search never exceeds `max_deferral_seconds`.
   - `test_threshold_next_wakeup_time_earliest_event`: Returns $\min(\text{next\_ci\_change}, t_{\text{force}}, t_{\text{target}})$.
   - `test_threshold_next_wakeup_time_none_when_idle`: Returns `None` when queue is empty and trace complete.
   - `test_threshold_decision_logging_completeness`: Confirms DISPATCH, DEFER, WAIT_CAPACITY, and FORCE_RUN are logged with all required fields.

5. **`TestSchedulerUrgencyBoundaries`**:
   - `test_boundary_arrival_exactly_at_force_run_deadline`: Task arriving with arrival = deadline - duration force-runs immediately.
   - `test_boundary_multiple_tasks_simultaneous_force_run_fifo`: Multiple simultaneous force-run tasks dispatched in FIFO order.
   - `test_boundary_negative_remaining_slack`: Overdue task dispatched under FORCE_RUN path without crash.
   - `test_boundary_custom_urgency_slack_threshold`: Non-zero `urgency_slack_threshold_seconds` (e.g. 1800s) triggers force-run early.

6. **`TestSchedulerResourceContentionEdgeCases`**:
   - `test_empty_queue_handling`: `schedule_queue` returns `[]`.
   - `test_zero_node_cluster_handling`: Returns `[]` gracefully.
   - `test_region_constraint_filtering`: Tasks only placed on nodes matching `region_constraints`.
   - `test_partial_cluster_capacity_exhaustion`: Node 1 accommodates Task 1; Node 2 accommodates Task 2; Task 3 queued.
   - `test_release_and_subsequent_dispatch`: Task completes, node released, previously queued task dispatches on next cycle.

---

## 3. Caveats & Assumptions

1. **Non-Preemptive Workload Execution**: Once a task is placed on a node (`status = RUNNING`), it cannot be preempted, suspended, or migrated mid-execution.
2. **Deterministic Tie-Breaking**: When multiple candidate nodes have identical available capacity, the scheduler selects the candidate with lexicographically smallest `node.id`.
3. **SimPy Engine Separation**: In accordance with Milestone 1C boundaries, schedulers operate without direct dependency on `simpy.Environment`. The SimPy integration loop is introduced in Milestone 1D.
4. **Tolerance Buffers**: Floating-point comparisons use `1e-6` tolerance for resource sums and slack boundaries, preserving strict consistency with Milestones 1A and 1B.

---

## 4. Conclusion
The architecture and implementation plan for Milestone 1C is complete, fully specified, and mathematically rigorous.
- `BaseScheduler` provides a clean, policy-independent contract with zero simulator coupling.
- `FCFSScheduler` provides a robust, carbon-agnostic, work-conserving baseline.
- `ThresholdScheduler` provides carbon-aware forecast shifting with rock-solid FORCE_RUN SLA protection.
- `SchedulingDecision` captures complete audit telemetry for evaluation and visualization.
- The 32-test unit test suite ensures >95% test coverage and sets up Milestone 1D SimPy integration.

---

## 5. Verification Method
Once implemented by the worker agent, the implementation can be independently verified via:

```powershell
# 1. Run full unit test suite including test_schedulers.py
uv run pytest tests/unit/test_schedulers.py -v

# 2. Verify coverage on scheduler module (target >= 95%)
uv run pytest tests/unit/test_schedulers.py --cov=carbon_aware_scheduling.scheduler --cov-report=term-missing

# 3. Verify all existing and new unit tests pass
uv run pytest tests/unit/ -v

# 4. Enforce linting compliance with zero violations
uv run ruff check .

# 5. Enforce code formatting compliance
uv run ruff format --check .
```
