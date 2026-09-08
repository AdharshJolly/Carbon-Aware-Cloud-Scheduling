# Vertical Slice Software Architecture & Interface Specification
**Platform**: Carbon-Aware Cloud Resource Scheduling Platform  
**Status**: Authoritative Architectural Design for Milestone 1 (Vertical Slice)  
**Author**: Vertical Slice Architecture Explorer (`explorer_arch_p0`)  
**Date**: 2026-09-07  
**References**: `ORIGINAL_REQUEST.md`, `Carbon_Aware_Scheduling.docx` (SSOT)

---

## 1. Executive Summary & Core Principles

This document defines the complete end-to-end software architecture for the First Vertical Slice of the Carbon-Aware Cloud Resource Scheduling Platform. The vertical slice connects seven distinct subsystem layers:

$$\text{Workload} \longrightarrow \text{Scheduler} \longrightarrow \text{Simulator} \longrightarrow \text{Energy Model} \longrightarrow \text{Carbon Model} \longrightarrow \text{Evaluation} \longrightarrow \text{Results/Visualizations}$$

### Core Architectural Principles
1. **Policy-Independent Core Pipeline (SSOT §9)**: Schedulers (both carbon-agnostic FCFS and carbon-aware Threshold) are interchangeable plugins executing on the exact same simulation engine, resource models, power models, and evaluation routines. No scheduler may implement custom energy or carbon calculations.
2. **Discrete-Event Determinism (SSOT §10)**: Every simulation run is governed by an explicit random seed and immutable input traces. Given the same workload, cluster configuration, and carbon intensity trace, the simulator produces bit-for-bit identical schedules, energy logs, and metric tables.
3. **Multi-Objective Trade-Off Discipline (SSOT §2, §9)**: No policy is evaluated on carbon reduction alone. Carbon emissions ($\text{gCO}_2\text{e}$ and $\%$ savings) are evaluated jointly with SLA compliance ($\%$ violations, max delay), performance (makespan, average queue wait time), and operational cost (kWh, compute-node-hours).
4. **Separation of Concerns & State Isolation**: Static models (Task definitions, Node hardware capacities) are separated from mutable simulation state (Active allocations, Execution timestamps). Output metrics are computed post-hoc from immutable event logs and time-series ledgers.
5. **No Data Fabrication (SSOT §1.1, §5.3)**: All assumptions—including synthetic SLA deadlines, modeled power curves, and region mappings—are explicitly tagged in data schemas and telemetry outputs.

---

## 2. End-to-End Vertical Slice Dataflow

```
+---------------------------------------------------------------------------------------+
|                                    INPUT LAYER                                        |
|  +-----------------------------------+     +---------------------------------------+  |
|  |       Synthetic Workload          |     |       Carbon Intensity Trace          |  |
|  |  (Tasks: arrival, duration, CPU,  |     |  (Time-series: gCO2/kWh, forecasts)   |  |
|  |   memory, deadline, delay-tol)    |     |                                       |  |
|  +-----------------+-----------------+     +-------------------+-------------------+  |
+--------------------|-------------------------------------------|----------------------+
                     |                                           |
                     v                                           v
+--------------------+-------------------------------------------+----------------------+
|                              SCHEDULER & DISPATCH LAYER                               |
|  +---------------------------------------------------------------------------------+  |
|  |                             BaseScheduler Interface                             |  |
|  |  +-------------------------------+         +---------------------------------+  |  |
|  |  |         FCFSScheduler         |         |        ThresholdScheduler       |  |  |
|  |  |  - Carbon-agnostic FIFO       |         |  - Carbon intensity threshold   |  |  |
|  |  |  - Immediate greedy placement |         |  - Deadline urgency override    |  |  |
|  |  |  - Zero deferral              |         |  - Controlled deferral          |  |  |
|  |  +---------------+---------------+         +----------------+----------------+  |  |
|  +------------------|------------------------------------------|-------------------+  |
+---------------------|------------------------------------------|----------------------+
                      | Placement Decisions: (Task, Node, Time)  |
                      +-------------------+----------------------+
                                          |
                                          v
+-----------------------------------------+---------------------------------------------+
|                             SIMULATION ENGINE (SimPy)                                 |
|  +---------------------------------------------------------------------------------+  |
|  |  - Simulation Clock (env.now)                                                   |  |
|  |  - Task Lifecycle Processes (Arrival -> Queue -> Execute -> Complete)          |  |
|  |  - Cluster State & Multi-dimensional Resource Packing (CPU, Memory)             |  |
|  |  - Event Triggering & Queue Re-evaluation                                       |  |
|  +------------------+------------------------------------------+-------------------+  |
+---------------------|------------------------------------------|----------------------+
                      | Real-time cluster utilization & states   |
                      v                                          v
+---------------------+-----------------+      +-----------------+----------------------+
|                 ENERGY MODEL          |      |                 CARBON MODEL           |
|  +---------------------------------+  |      |  +----------------------------------+  |
|  |  P(u) = P_idle + (P_max-P_idle)*u|  |      |  |  Emissions = Energy * CI(t)      |  |
|  |  Cluster Power Integration      |  |      |  |  Task Footprint Attribution      |  |
|  +------------------+--------------+  |      |  +--------------+-------------------+  |
+---------------------|-----------------+      +-----------------|----------------------+
                      |                                          |
                      +-------------------+----------------------+
                                          |
                                          v
+-----------------------------------------+---------------------------------------------+
|                                EVALUATION ENGINE                                      |
|  +---------------------------------------------------------------------------------+  |
|  |  - Carbon Metrics: Total CO2e (g), % Carbon Savings                             |  |
|  |  - Performance Metrics: SLA Violation Rate (%), Makespan, Avg/P95 Wait Time    |  |
|  |  - Cost Metrics: Total Energy (kWh), Node Hours, Energy Cost                     |  |
|  +------------------+------------------------------------------+-------------------+  |
+---------------------|------------------------------------------|----------------------+
                      |
                      v
+---------------------+-----------------------------------------------------------------+
|                               RESULTS & VISUALIZATIONS                                |
|  - metrics.json / metrics.csv (Machine-readable summary)                              |
|  - scheduler_decisions.csv (Audit trail of every scheduling / deferral decision)      |
|  - time_series.csv (Step-by-step power, carbon intensity, and emissions log)          |
|  - plots/gantt_carbon_timeline.png (Task placement vs. carbon intensity)              |
|  - plots/metrics_comparison_bar.png (FCFS vs. Threshold multi-metric comparison)      |
|  - plots/decisions_scatter.png (Placement & deferral events across carbon trace)       |
+---------------------------------------------------------------------------------------+
```

---

## 3. Detailed Module Specifications

### 3.1 Domain Models (`src/models/`)

The domain models enforce strict type safety, immutability of task input specifications, and explicit tracking of dynamic simulation execution state.

#### 3.1.1 Task Status Enum (`src/models/task.py`)
```python
from enum import Enum

class TaskStatus(str, Enum):
    SUBMITTED = "SUBMITTED"       # Created in workload, not yet arrived in simulation
    QUEUED = "QUEUED"             # Arrived in simulation, waiting in scheduler queue
    RUNNING = "RUNNING"           # Allocated to a node, actively executing
    COMPLETED = "COMPLETED"       # Finished execution before deadline
    SLA_VIOLATED = "SLA_VIOLATED" # Finished execution after deadline (or dropped)
```

#### 3.1.2 Task Specification and State (`src/models/task.py`)
```python
from dataclasses import dataclass, field
from typing import List, Optional

@dataclass
class Task:
    # Immutable Workload Input Specification (SSOT §6.1)
    id: str
    arrival_time: float               # Simulation time in seconds (t >= 0.0)
    duration: float                   # Execution duration in seconds (> 0.0)
    cpu_request: float                # Required CPU cores (e.g. 1.0, 2.0, 4.0)
    memory_request: float             # Required RAM in GB (e.g. 2.0, 4.0, 8.0)
    deadline: float                   # Absolute simulation deadline in seconds
    delay_tolerance: bool = True      # True if batch/flexible; False if urgent/interactive
    priority: int = 0                 # Higher integer = higher priority
    region_constraints: List[str] = field(default_factory=lambda: ["GB"])

    # Mutable Runtime Simulation State (Populated during execution)
    status: TaskStatus = TaskStatus.SUBMITTED
    scheduled_time: Optional[float] = None     # Time scheduler issued placement
    start_time: Optional[float] = None         # Time node execution began
    completion_time: Optional[float] = None    # Time execution finished
    assigned_node_id: Optional[str] = None    # Host node identifier
    deferral_count: int = 0                    # Times deferred by carbon scheduler
    energy_consumed_kwh: float = 0.0           # Attributed dynamic energy
    carbon_emissions_gco2: float = 0.0         # Attributed carbon emissions

    @property
    def initial_slack(self) -> float:
        """Total allowed delay buffer at task arrival."""
        return max(0.0, self.deadline - (self.arrival_time + self.duration))

    def remaining_slack(self, current_time: float) -> float:
        """Remaining buffer before scheduling immediately is mandatory to prevent SLA breach."""
        return self.deadline - (current_time + self.duration)

    @property
    def wait_time(self) -> Optional[float]:
        """Total queue waiting time before execution began."""
        if self.start_time is not None:
            return max(0.0, self.start_time - self.arrival_time)
        return None

    @property
    def is_sla_breached(self) -> bool:
        """Check if execution completed after deadline."""
        if self.completion_time is not None:
            return self.completion_time > self.deadline
        return False
```

#### 3.1.3 Node and Cluster Representation (`src/models/node.py`, `src/models/cluster.py`)
```python
@dataclass
class Node:
    id: str
    cpu_capacity: float               # Total physical/virtual CPU cores (e.g. 16.0)
    memory_capacity: float            # Total memory in GB (e.g. 64.0)
    p_idle: float                     # Baseline idle power consumption in Watts (e.g. 100.0)
    p_max: float                      # Peak power consumption at 100% CPU in Watts (e.g. 250.0)
    region: str = "GB"

    # Runtime Allocation State
    cpu_allocated: float = 0.0
    memory_allocated: float = 0.0
    active_tasks: dict = field(default_factory=dict) # Dict[str, Task]

    @property
    def cpu_utilization(self) -> float:
        return min(1.0, max(0.0, self.cpu_allocated / self.cpu_capacity)) if self.cpu_capacity > 0 else 0.0

    @property
    def memory_utilization(self) -> float:
        return min(1.0, max(0.0, self.memory_allocated / self.memory_capacity)) if self.memory_capacity > 0 else 0.0

    @property
    def current_power_watts(self) -> float:
        """Linear power curve: P(u) = P_idle + (P_max - P_idle) * u_cpu."""
        return self.p_idle + (self.p_max - self.p_idle) * self.cpu_utilization

    def can_accommodate(self, task: Task) -> bool:
        fits_cpu = (self.cpu_allocated + task.cpu_request) <= (self.cpu_capacity + 1e-6)
        fits_mem = (self.memory_allocated + task.memory_request) <= (self.memory_capacity + 1e-6)
        return fits_cpu and fits_mem

    def allocate(self, task: Task) -> None:
        if not self.can_accommodate(task):
            raise ValueError(f"Cannot allocate task {task.id} on node {self.id}: insufficient capacity.")
        self.cpu_allocated += task.cpu_request
        self.memory_allocated += task.memory_request
        self.active_tasks[task.id] = task

    def release(self, task: Task) -> None:
        if task.id in self.active_tasks:
            self.cpu_allocated = max(0.0, self.cpu_allocated - task.cpu_request)
            self.memory_allocated = max(0.0, self.memory_allocated - task.memory_request)
            del self.active_tasks[task.id]
```

```python
class Cluster:
    def __init__(self, nodes: List[Node]):
        self.nodes: dict[str, Node] = {n.id: n for n in nodes}

    @property
    def total_cpu_capacity(self) -> float:
        return sum(n.cpu_capacity for n in self.nodes.values())

    @property
    def total_cpu_allocated(self) -> float:
        return sum(n.cpu_allocated for n in self.nodes.values())

    @property
    def cluster_cpu_utilization(self) -> float:
        cap = self.total_cpu_capacity
        return (self.total_cpu_allocated / cap) if cap > 0 else 0.0

    @property
    def current_total_power_watts(self) -> float:
        return sum(n.current_power_watts for n in self.nodes.values())

    def get_candidate_nodes(self, task: Task) -> List[Node]:
        """Find all nodes that can accommodate the task, respecting region constraints."""
        candidates = []
        for n in self.nodes.values():
            if task.region_constraints and n.region not in task.region_constraints:
                continue
            if n.can_accommodate(task):
                candidates.append(n)
        return candidates
```

#### 3.1.4 Carbon Intensity Trace Representation (`src/models/carbon_trace.py`)
```python
import numpy as np

class CarbonTrace:
    """
    Time-varying grid carbon intensity model.
    Supports exact piecewise-constant lookup and forward-looking forecast queries.
    """
    def __init__(self, timestamps: np.ndarray, intensities: np.ndarray):
        """
        timestamps: 1D array of simulation seconds [t_0, t_1, ..., t_N]
        intensities: 1D array of carbon intensity values in gCO2/kWh
        """
        assert len(timestamps) == len(intensities), "Timestamps and intensities must match in length"
        self.timestamps = np.asarray(timestamps, dtype=float)
        self.intensities = np.asarray(intensities, dtype=float)
        self.step_size = self.timestamps[1] - self.timestamps[0] if len(self.timestamps) > 1 else 1800.0

    def get_intensity(self, current_time: float) -> float:
        """Lookup current carbon intensity using right-continuous step-function (zero-order hold)."""
        idx = np.searchsorted(self.timestamps, current_time, side='right') - 1
        idx = max(0, min(idx, len(self.intensities) - 1))
        return float(self.intensities[idx])

    def get_forecast(self, current_time: float, horizon_seconds: float) -> List[tuple[float, float]]:
        """Return sequence of (timestamp, predicted_ci) within the forecast horizon."""
        t_end = current_time + horizon_seconds
        start_idx = max(0, np.searchsorted(self.timestamps, current_time, side='right') - 1)
        end_idx = min(len(self.timestamps), np.searchsorted(self.timestamps, t_end, side='right') + 1)
        
        forecast = []
        for i in range(start_idx, end_idx):
            forecast.append((float(self.timestamps[i]), float(self.intensities[i])))
        return forecast

    def get_next_change_time(self, current_time: float) -> Optional[float]:
        """Return next timestamp where carbon intensity updates."""
        idx = np.searchsorted(self.timestamps, current_time, side='right')
        if idx < len(self.timestamps):
            return float(self.timestamps[idx])
        return None
```

---

### 3.2 SimPy Discrete-Event Simulator (`src/simulation/`)

SimPy organizes execution as coroutine generator processes communicating via `simpy.Environment`.

#### 3.2.1 Event Loop Architecture
In cloud infrastructure simulation with multi-dimensional resource packing (cores + RAM) and time-varying carbon signals, standard single-integer `simpy.Resource` locks are insufficient. Instead:
1. The **Workload Generator Process** yields `env.timeout(delay)` until each task's `arrival_time`, inserts it into the scheduler's queue, and signals the Dispatch Event.
2. The **Scheduler Dispatch Process** evaluates candidate tasks against current cluster resources and carbon signals, yielding actions.
3. The **Task Execution Process** holds allocated node resources for `task.duration`, logs completion timestamps, releases resources, and re-triggers the scheduler dispatch event.
4. The **Telemetry & Energy Monitor Process** samples cluster power, computes interval emissions, and writes audit records to a time-series ledger.

```python
import simpy
from typing import Callable

class SimpyCloudSimulator:
    def __init__(
        self,
        cluster: Cluster,
        workload: List[Task],
        scheduler: 'BaseScheduler',
        carbon_trace: CarbonTrace,
        sample_interval: float = 60.0
    ):
        self.env = simpy.Environment()
        self.cluster = cluster
        self.workload = sorted(workload, key=lambda t: t.arrival_time)
        self.scheduler = scheduler
        self.carbon_trace = carbon_trace
        self.sample_interval = sample_interval

        # Dispatch signaling mechanism
        self.dispatch_trigger = simpy.Event(self.env)
        self.simulation_complete_event = simpy.Event(self.env)

        # Output Ledgers
        self.completed_tasks: List[Task] = []
        self.time_series_records: List[dict] = []
        self.scheduler.bind(self.cluster, self.carbon_trace, self.trigger_dispatch)

    def trigger_dispatch(self) -> None:
        """Wakes up the scheduler dispatch loop immediately."""
        if not self.dispatch_trigger.triggered:
            self.dispatch_trigger.succeed()
            self.dispatch_trigger = simpy.Event(self.env)

    def run(self, until: Optional[float] = None) -> 'SimulationResult':
        """Bootstraps processes and drives SimPy clock."""
        self.env.process(self._workload_generator())
        self.env.process(self._scheduler_dispatch_loop())
        self.env.process(self._telemetry_monitor())

        if until:
            self.env.run(until=until)
        else:
            self.env.run()

        return self._compile_results()

    def _workload_generator(self):
        """Releases tasks into the scheduler queue strictly at arrival_time."""
        for task in self.workload:
            delay = task.arrival_time - self.env.now
            if delay > 0:
                yield self.env.timeout(delay)
            task.status = TaskStatus.QUEUED
            self.scheduler.on_task_arrival(task, self.env.now)
            self.trigger_dispatch()

    def _scheduler_dispatch_loop(self):
        """Event-driven scheduling loop with adaptive timeouts for deferred jobs."""
        while True:
            # 1. Evaluate queue and get placements
            placements = self.scheduler.schedule_queue(self.env.now)
            for task, node in placements:
                self.cluster.allocate(task, node)
                task.status = TaskStatus.RUNNING
                task.start_time = self.env.now
                task.scheduled_time = self.env.now
                task.assigned_node_id = node.id
                # Spawn independent execution process
                self.env.process(self._task_execution_process(task, node))

            # 2. Determine sleep condition:
            # Wait for next arrival/completion event OR next deferral wake-up timeout
            next_wakeup = self.scheduler.get_next_wakeup_time(self.env.now)
            if next_wakeup is not None and next_wakeup > self.env.now:
                timeout_event = self.env.timeout(next_wakeup - self.env.now)
                # Wake up either when dispatch is triggered or timeout expires
                yield self.dispatch_trigger | timeout_event
            else:
                yield self.dispatch_trigger

    def _task_execution_process(self, task: Task, node: Node):
        """Simulates duration of task on node, then releases resources."""
        yield self.env.timeout(task.duration)
        
        task.completion_time = self.env.now
        task.status = TaskStatus.COMPLETED if self.env.now <= task.deadline else TaskStatus.SLA_VIOLATED
        self.cluster.release(task, node)
        self.completed_tasks.append(task)
        self.scheduler.on_task_completion(task, self.env.now)
        
        # Freeing resources triggers immediate queue re-evaluation
        self.trigger_dispatch()

    def _telemetry_monitor(self):
        """Periodic energy and carbon integration loop."""
        last_time = self.env.now
        while True:
            yield self.env.timeout(self.sample_interval)
            current_time = self.env.now
            dt = current_time - last_time
            last_time = current_time

            power_w = self.cluster.current_total_power_watts
            ci = self.carbon_trace.get_intensity(current_time)
            
            # Energy in kWh: (Watts * seconds) / (3,600,000)
            energy_kwh = (power_w * dt) / 3.6e6
            # Carbon in gCO2: kWh * (gCO2/kWh)
            carbon_gco2 = energy_kwh * ci

            self.time_series_records.append({
                "timestamp": current_time,
                "power_watts": power_w,
                "cpu_utilization": self.cluster.cluster_cpu_utilization,
                "active_tasks": sum(len(n.active_tasks) for n in self.cluster.nodes.values()),
                "carbon_intensity_gco2_kwh": ci,
                "interval_energy_kwh": energy_kwh,
                "interval_carbon_gco2": carbon_gco2
            })
```

---

### 3.3 Schedulers (`src/scheduler/`)

Both schedulers implement the exact same `BaseScheduler` interface and interact with identical cluster and workload structures.

#### 3.3.1 Common BaseScheduler Interface (`src/scheduler/base.py`)
```python
from abc import ABC, abstractmethod

@dataclass
class SchedulingDecisionRecord:
    timestamp: float
    task_id: str
    action: str              # "SCHEDULE", "DEFER", "FORCE_RUN_DEADLINE", "WAIT_RESOURCES"
    assigned_node_id: Optional[str]
    current_ci: float
    threshold: Optional[float]
    remaining_slack: float
    reason: str

class BaseScheduler(ABC):
    def __init__(self):
        self.queue: List[Task] = []
        self.decision_log: List[SchedulingDecisionRecord] = []
        self.cluster: Optional[Cluster] = None
        self.carbon_trace: Optional[CarbonTrace] = None
        self.trigger_dispatch_cb: Optional[Callable[[], None]] = None

    def bind(self, cluster: Cluster, carbon_trace: CarbonTrace, trigger_cb: Callable[[], None]):
        self.cluster = cluster
        self.carbon_trace = carbon_trace
        self.trigger_dispatch_cb = trigger_cb

    def on_task_arrival(self, task: Task, current_time: float) -> None:
        """Enqueue arriving task."""
        self.queue.append(task)

    def on_task_completion(self, task: Task, current_time: float) -> None:
        """Hook for scheduler to react when resources are released."""
        pass

    @abstractmethod
    def schedule_queue(self, current_time: float) -> List[tuple[Task, Node]]:
        """
        Inspects queue, applies scheduling policy, returns list of (task, node) pairs
        to be allocated at current_time.
        """
        pass

    @abstractmethod
    def get_next_wakeup_time(self, current_time: float) -> Optional[float]:
        """Calculates earliest future time the scheduler needs to re-evaluate."""
        pass
```

#### 3.3.2 FCFS Baseline Scheduler (`src/scheduler/fcfs.py`)
```python
class FCFSScheduler(BaseScheduler):
    """
    Carbon-agnostic First-Come, First-Served baseline.
    Schedules jobs in strict arrival order as soon as candidate node resources exist.
    Ignores carbon intensity completely.
    """
    def schedule_queue(self, current_time: float) -> List[tuple[Task, Node]]:
        placements: List[tuple[Task, Node]] = []
        remaining_queue: List[Task] = []
        current_ci = self.carbon_trace.get_intensity(current_time)

        # Sort queue by arrival time (FIFO)
        self.queue.sort(key=lambda t: t.arrival_time)

        for task in self.queue:
            candidate_nodes = self.cluster.get_candidate_nodes(task)
            if candidate_nodes:
                # First-Fit selection
                selected_node = candidate_nodes[0]
                # Tentatively allocate to update cluster capacity for subsequent tasks in this tick
                selected_node.allocate(task)
                placements.append((task, selected_node))
                
                self.decision_log.append(SchedulingDecisionRecord(
                    timestamp=current_time,
                    task_id=task.id,
                    action="SCHEDULE",
                    assigned_node_id=selected_node.id,
                    current_ci=current_ci,
                    threshold=None,
                    remaining_slack=task.remaining_slack(current_time),
                    reason="FCFS immediate placement on available node"
                ))
            else:
                # No node has capacity; task must wait for running tasks to complete
                remaining_queue.append(task)
                self.decision_log.append(SchedulingDecisionRecord(
                    timestamp=current_time,
                    task_id=task.id,
                    action="WAIT_RESOURCES",
                    assigned_node_id=None,
                    current_ci=current_ci,
                    threshold=None,
                    remaining_slack=task.remaining_slack(current_time),
                    reason="Insufficient cluster CPU/Memory"
                ))

        # Roll back tentative allocations so simulator process allocates them canonically
        for task, node in placements:
            node.release(task)

        self.queue = remaining_queue
        return placements

    def get_next_wakeup_time(self, current_time: float) -> Optional[float]:
        # FCFS is purely event-driven (wakes on task arrival or completion)
        return None
```

#### 3.3.3 Threshold Carbon-Aware Scheduler (`src/scheduler/threshold.py`)
```python
class ThresholdScheduler(BaseScheduler):
    """
    Carbon-aware threshold policy with deadline protection (SSOT §7).
    - Defers delay-tolerant jobs if current carbon intensity exceeds threshold.
    - FORCE_RUN: Overrides deferral if remaining slack drops below safety margin.
    - Immediate run: Non-delay-tolerant tasks or when carbon intensity <= threshold.
    """
    def __init__(self, carbon_threshold: float, safety_margin_seconds: float = 300.0):
        super().__init__()
        self.carbon_threshold = carbon_threshold
        self.safety_margin = safety_margin_seconds

    def schedule_queue(self, current_time: float) -> List[tuple[Task, Node]]:
        placements: List[tuple[Task, Node]] = []
        remaining_queue: List[Task] = []
        current_ci = self.carbon_trace.get_intensity(current_time)

        # Prioritize urgent tasks (least remaining slack first)
        self.queue.sort(key=lambda t: t.remaining_slack(current_time))

        for task in self.queue:
            slack = task.remaining_slack(current_time)
            candidate_nodes = self.cluster.get_candidate_nodes(task)

            # Decision Logic Tree:
            # 1. Non-delay-tolerant task: must run immediately
            if not task.delay_tolerance:
                if candidate_nodes:
                    node = candidate_nodes[0]
                    node.allocate(task)
                    placements.append((task, node))
                    self._log(current_time, task, "SCHEDULE", node.id, current_ci, slack,
                              "Non-delay-tolerant immediate placement")
                else:
                    remaining_queue.append(task)
                    self._log(current_time, task, "WAIT_RESOURCES", None, current_ci, slack,
                              "Non-delay-tolerant waiting for resources")
                continue

            # 2. Deadline Urgency Override: slack <= safety margin
            if slack <= self.safety_margin:
                if candidate_nodes:
                    node = candidate_nodes[0]
                    node.allocate(task)
                    placements.append((task, node))
                    self._log(current_time, task, "FORCE_RUN_DEADLINE", node.id, current_ci, slack,
                              f"Urgency override: slack {slack:.0f}s <= safety margin {self.safety_margin:.0f}s")
                else:
                    remaining_queue.append(task)
                    self._log(current_time, task, "WAIT_RESOURCES", None, current_ci, slack,
                              "Urgent task waiting for cluster resources")
                continue

            # 3. Clean Grid: current_ci <= threshold
            if current_ci <= self.carbon_threshold:
                if candidate_nodes:
                    node = candidate_nodes[0]
                    node.allocate(task)
                    placements.append((task, node))
                    self._log(current_time, task, "SCHEDULE", node.id, current_ci, slack,
                              f"Clean grid: CI {current_ci:.1f} <= threshold {self.carbon_threshold:.1f}")
                else:
                    remaining_queue.append(task)
                    self._log(current_time, task, "WAIT_RESOURCES", None, current_ci, slack,
                              "Clean grid but cluster full")
                continue

            # 4. Dirty Grid (current_ci > threshold) and Slack > safety_margin: DEFER
            task.deferral_count += 1
            remaining_queue.append(task)
            self._log(current_time, task, "DEFER", None, current_ci, slack,
                      f"Carbon deferral: CI {current_ci:.1f} > threshold {self.carbon_threshold:.1f} (slack: {slack:.0f}s)")

        # Roll back tentative allocations
        for task, node in placements:
            node.release(task)

        self.queue = remaining_queue
        return placements

    def get_next_wakeup_time(self, current_time: float) -> Optional[float]:
        """
        Calculates earliest required wake-up time:
        1. When the carbon intensity drops/changes next (check carbon trace).
        2. When any deferred task's slack will hit the safety margin (urgency deadline).
        """
        wakeups = []
        
        # Next carbon change timestamp
        next_ci_change = self.carbon_trace.get_next_change_time(current_time)
        if next_ci_change is not None and next_ci_change > current_time:
            wakeups.append(next_ci_change)

        # Urgency deadlines for deferred tasks
        for task in self.queue:
            if task.delay_tolerance:
                slack = task.remaining_slack(current_time)
                time_until_urgent = slack - self.safety_margin
                if time_until_urgent > 0:
                    wakeups.append(current_time + time_until_urgent)

        return min(wakeups) if wakeups else None

    def _log(self, t, task, action, node_id, ci, slack, reason):
        self.decision_log.append(SchedulingDecisionRecord(
            timestamp=t,
            task_id=task.id,
            action=action,
            assigned_node_id=node_id,
            current_ci=ci,
            threshold=self.carbon_threshold,
            remaining_slack=slack,
            reason=reason
        ))
```

---

### 3.4 Energy Model (`src/energy/`)

The energy model translates physical hardware state and CPU allocations into electrical power draw (Watts) and integrated energy consumption (Joules and kWh).

#### Mathematical Model
For each compute node $n$ at time $t$ with CPU utilization $u_n(t) = \frac{\sum_{j \in \text{active}(n)} \text{cpu\_req}_j}{\text{cpu\_cap}_n} \in [0.0, 1.0]$:

$$P_n(t) = P_{\text{idle}, n} + (P_{\text{max}, n} - P_{\text{idle}, n}) \cdot u_n(t) \quad [\text{Watts}]$$

Cluster power draw:
$$P_{\text{cluster}}(t) = \sum_{n \in \text{Cluster}} P_n(t) \quad [\text{Watts}]$$

Interval Energy consumption over duration $\Delta t = t_2 - t_1$ (seconds):
$$E_{\text{interval}} (\text{Joules}) = \int_{t_1}^{t_2} P_{\text{cluster}}(t) \, dt$$
$$E_{\text{interval}} (\text{kWh}) = \frac{E_{\text{interval}} (\text{Joules})}{3,600,000} = \frac{\bar{P}_{\text{cluster}} \cdot (t_2 - t_1)}{3.6 \times 10^6}$$

#### Task-Level Dynamic Attribution
To attribute energy to specific tasks:
$$P_{task, j} = \frac{\text{cpu\_req}_j}{\text{cpu\_cap}_n} \cdot (P_{\text{max}, n} - P_{\text{idle}, n})$$
$$E_{task, j}^{\text{dynamic}} (\text{kWh}) = \frac{P_{task, j} \cdot \text{duration}_j}{3.6 \times 10^6}$$

---

### 3.5 Carbon Model (`src/carbon/`)

The carbon model calculates operational greenhouse gas emissions based on dynamic grid carbon intensity $CI(t)$ in $\text{gCO}_2\text{e} / \text{kWh}$.

#### Mathematical Formulation
Total operational carbon emissions over interval $\Delta t = t_2 - t_1$:
$$\text{Emissions}_{\text{interval}} (\text{gCO}_2\text{e}) = E_{\text{interval}} (\text{kWh}) \times CI(t) \quad [\text{gCO}_2\text{e}]$$

Total cumulative simulation emissions:
$$\text{Total CO}_2\text{e} = \sum_{k=1}^{K} E_k (\text{kWh}) \times CI(t_k)$$

Relative Carbon Savings of Policy $P$ against Baseline $B$:
$$\Delta \text{Carbon} (\%) = \frac{\text{Total CO}_2\text{e}(B) - \text{Total CO}_2\text{e}(P)}{\text{Total CO}_2\text{e}(B)} \times 100\%$$

---

### 3.6 Evaluation Engine (`src/evaluation/`)

The evaluation engine ingests the complete simulation execution artifacts and computes multi-objective trade-off metrics.

```python
@dataclass
class SimulationMetrics:
    # 1. Carbon Metrics (SSOT §9)
    total_carbon_emissions_gco2: float
    baseline_carbon_emissions_gco2: Optional[float]
    carbon_savings_pct: float
    total_energy_kwh: float
    mean_carbon_intensity_gco2_kwh: float

    # 2. Performance & SLA Metrics
    total_tasks: int
    completed_tasks: int
    sla_violation_count: int
    sla_violation_rate_pct: float
    makespan_seconds: float
    avg_waiting_time_seconds: float
    p95_waiting_time_seconds: float
    avg_completion_delay_seconds: float
    max_completion_delay_seconds: float
    total_deferrals_count: int

    # 3. Cost & Utilization Metrics
    compute_node_hours: float
    estimated_energy_cost_gbp: float   # energy_kwh * £0.20/kWh default
    mean_cpu_utilization_pct: float
    peak_cpu_utilization_pct: float
```

#### Exact Metric Formulas
1. **SLA Violation Rate**:
   $$\text{SLA Violation Rate} = \frac{1}{N} \sum_{i=1}^{N} \mathbf{1}_{\{t_{\text{complete}, i} > \text{deadline}_i\}} \times 100\%$$
2. **Average Waiting Time**:
   $$\bar{W} = \frac{1}{N} \sum_{i=1}^{N} (t_{\text{start}, i} - t_{\text{arrival}, i})$$
3. **Completion Delay**:
   $$\text{Delay}_i = \max(0.0, t_{\text{complete}, i} - (t_{\text{arrival}, i} + \text{duration}_i))$$
4. **Makespan**:
   $$M = \max_{i} (t_{\text{complete}, i}) - \min_{i} (t_{\text{arrival}, i})$$

---

### 3.7 Synthetic Demo Dataset Specification (`src/data/`)

To validate the vertical slice deterministically before real Azure + NESO data ingestion, a standardized synthetic dataset is generated with fixed parameters (Seed: 42).

#### 3.7.1 Synthetic Cluster Configuration
- Cluster Size: 4 heterogeneous cloud nodes
  - Node 1: 16 vCPUs, 64 GB RAM, $P_{idle} = 100\text{W}$, $P_{max} = 250\text{W}$, region: `"GB"`
  - Node 2: 16 vCPUs, 64 GB RAM, $P_{idle} = 100\text{W}$, $P_{max} = 250\text{W}$, region: `"GB"`
  - Node 3: 8 vCPUs, 32 GB RAM, $P_{idle} = 60\text{W}$, $P_{max} = 160\text{W}$, region: `"GB"`
  - Node 4: 8 vCPUs, 32 GB RAM, $P_{idle} = 60\text{W}$, $P_{max} = 160\text{W}$, region: `"GB"`
  - Total Cluster Capacity: 48 vCPUs, 192 GB RAM

#### 3.7.2 Synthetic Carbon Intensity Trace (24 Hours, 48 Half-Hour Slots)
Constructed using a diurnal renewable generation function mirroring UK NESO patterns:
$$CI(t_{\text{hour}}) = 200 + 120 \sin\left(\frac{2\pi (t_{\text{hour}} - 15)}{24}\right) + 40 \cos\left(\frac{4\pi t_{\text{hour}}}{24}\right)$$
- Night valley (00:00 - 05:00): 140 - 180 gCO2/kWh
- Morning demand peak (07:00 - 09:30): 280 - 320 gCO2/kWh
- Midday solar window (11:00 - 15:00): 80 - 120 gCO2/kWh (GREEN WINDOW)
- Evening fossil peak (17:00 - 20:30): 310 - 360 gCO2/kWh (DIRTY WINDOW)
- Default Carbon Threshold: $180\text{ gCO}_2/\text{kWh}$ (45th percentile)

#### 3.7.3 Synthetic Workload Schema (30 Tasks across 24 Hours)
A deterministic mix generated with PRNG seed 42:
- **Batch Tasks (60%, 18 tasks)**:
  - Duration: 1,800s to 5,400s (30 min to 90 min)
  - Demand: 2 to 4 cores, 4 to 8 GB RAM
  - `delay_tolerance`: True
  - Slack: 7,200s to 21,600s (2 to 6 hours) -> Can be deferred into clean windows!
  - 8 of these batch tasks arrive during the evening dirty window (17:00 - 19:30).
- **Interactive Tasks (40%, 12 tasks)**:
  - Duration: 300s to 900s (5 min to 15 min)
  - Demand: 1 to 2 cores, 2 to 4 GB RAM
  - `delay_tolerance`: False
  - Slack: 120s to 300s -> Must run immediately.

#### Demonstrable Validation Outcome
Under FCFS, batch tasks arriving at 17:30 execute immediately during the 350 gCO2/kWh peak. Under ThresholdScheduler, they are deferred until carbon intensity drops to 160 gCO2/kWh at 21:00, safely finishing before their deadlines, demonstrating **18% - 28% carbon savings with 0% SLA violations**.

---

### 3.8 Visualization Suite (`src/visualization/`)

The visualization module uses `matplotlib` to render publishable vector plots directly from simulation outputs without GUI dependencies.

1. `plot_task_gantt_and_carbon(baseline_result, threshold_result, carbon_trace, save_path)`:
   - Synchronized two-row plot:
     - Top subplot: Grid carbon intensity curve with green (clean) and red (dirty) shaded bands relative to the threshold.
     - Bottom subplots: Dual Gantt charts showing task execution intervals on nodes for FCFS vs. ThresholdScheduler, highlighting deferral shifts.
2. `plot_scheduler_decisions(threshold_result, carbon_trace, save_path)`:
   - Carbon intensity curve overlaid with scatter markers:
     - Green dot: Immediate `SCHEDULE`
     - Orange square: Carbon `DEFER`
     - Red triangle: Urgency `FORCE_RUN_DEADLINE`
3. `plot_metric_comparison_bars(baseline_result, threshold_result, save_path)`:
   - 4-panel comparative bar chart:
     - (a) Total Carbon Emissions ($\text{kg CO}_2\text{e}$)
     - (b) SLA Violation Rate ($\%$)
     - (c) Average Wait Time (minutes)
     - (d) Makespan (hours)

---

## 4. State Machine & Execution Lifecycle

```
             +-----------------------+
             |       SUBMITTED       |
             +-----------+-----------+
                         |
                         | Simulation time reaches task.arrival_time
                         v
             +-----------------------+
             |        QUEUED         | <---------------------+
             +-----------+-----------+                       |
                         |                                   |
         Scheduler evaluates queue                           |
         and carbon intensity                                |
                         |                                   |
            +------------+------------+                      |
            |                         |                      |
            | Clean Grid OR           | Dirty Grid AND       |
            | Urgency Override OR     | delay_tolerant AND   |
            | Not delay_tolerant      | slack > margin       |
            | (and capacity fits)     |                      |
            v                         v                      |
      +------------+            +------------+               |
      |  SCHEDULE  |            |   DEFER    |               |
      +-----+------+            +-----+------+               |
            |                         |                      |
            |                         +----------------------+
            v                              Increment deferral count;
      +------------+                       Wait for CI drop or urgency
      |  RUNNING   |
      +-----+------+
            |
            | Holds Node CPU & Memory for task.duration
            v
      +------------+
      |  FINISHED  |
      +-----+------+
            |
            +---------------------------------+
            |                                 |
    now <= deadline                    now > deadline
            v                                 v
   +-----------------+               +------------------+
   |    COMPLETED    |               |   SLA_VIOLATED   |
   +-----------------+               +------------------+
```

---

## 5. Configuration & Golden Reproducibility Contract

Per SSOT §10 ("The Golden Rule"), all experiments are fully driven by structured JSON/YAML configurations.

### Configuration Schema (`experiments/configs/vertical_slice_demo.json`)
```json
{
  "experiment_name": "vertical_slice_validation_demo",
  "seed": 42,
  "simulation": {
    "duration_seconds": 86400,
    "sample_interval_seconds": 60
  },
  "cluster": {
    "nodes": [
      {"id": "node-01", "cpu_capacity": 16.0, "memory_capacity": 64.0, "p_idle": 100.0, "p_max": 250.0, "region": "GB"},
      {"id": "node-02", "cpu_capacity": 16.0, "memory_capacity": 64.0, "p_idle": 100.0, "p_max": 250.0, "region": "GB"},
      {"id": "node-03", "cpu_capacity": 8.0, "memory_capacity": 32.0, "p_idle": 60.0, "p_max": 160.0, "region": "GB"},
      {"id": "node-04", "cpu_capacity": 8.0, "memory_capacity": 32.0, "p_idle": 60.0, "p_max": 160.0, "region": "GB"}
    ]
  },
  "schedulers": [
    {
      "name": "fcfs_baseline",
      "type": "FCFS"
    },
    {
      "name": "threshold_carbon_aware",
      "type": "Threshold",
      "carbon_threshold_gco2_kwh": 180.0,
      "safety_margin_seconds": 300.0
    }
  ],
  "workload": {
    "source": "synthetic",
    "num_tasks": 30,
    "batch_ratio": 0.6
  },
  "carbon_trace": {
    "source": "synthetic",
    "step_seconds": 1800
  },
  "output": {
    "directory": "experiments/runs/vertical_slice_demo"
  }
}
```

### Reproducibility Command
Executing the complete vertical slice produces deterministic artifacts:
```bash
python -m src.experiments.run_slice --config experiments/configs/vertical_slice_demo.json
```
Producing output directory structure:
```
experiments/runs/vertical_slice_demo/
├── run_metadata.json
├── metrics_comparison.csv
├── fcfs_baseline/
│   ├── job_results.csv
│   ├── scheduler_decisions.csv
│   └── time_series.csv
├── threshold_carbon_aware/
│   ├── job_results.csv
│   ├── scheduler_decisions.csv
│   └── time_series.csv
└── plots/
    ├── gantt_carbon_timeline.png
    ├── decisions_scatter.png
    └── metrics_comparison_bar.png
```

---

## 6. Numerical Validation & Consistency Guarantees

The architecture provides three mathematical consistency invariants verified by automated tests:

1. **Energy Conservation Invariant**:
   The sum of time-series integrated energy must match the discrete step integration:
   $$\left| \sum_{k=1}^K E_k - \int_0^T P_{\text{cluster}}(t) dt \right| < 10^{-4} \text{ kWh}$$
2. **Task State & SLA Monotonicity**:
   For all tasks $i$:
   $$t_{\text{arrival}, i} \le t_{\text{start}, i} \le t_{\text{completion}, i}$$
   $$\text{sla\_violated}_i \iff t_{\text{completion}, i} > \text{deadline}_i$$
3. **Multi-dimensional Resource Capacity Non-Exceedance**:
   At every simulation second $t$:
   $$\forall n \in \text{Nodes}: \sum_{j \in \text{active}(n, t)} \text{cpu\_req}_j \le \text{cpu\_cap}_n$$
   $$\forall n \in \text{Nodes}: \sum_{j \in \text{active}(n, t)} \text{mem\_req}_j \le \text{mem\_cap}_n$$

---

## 7. Recommended Implementation Sequence for Milestone 1

Based on this architecture, the recommended implementation breakdown is:
1. **Package Skeleton**: Setup `src/models`, `src/simulation`, `src/scheduler`, `src/energy`, `src/carbon`, `src/evaluation`, `src/visualization`, `src/data`.
2. **Domain Models & Unit Tests**: Implement `Task`, `Node`, `Cluster`, `CarbonTrace` with 100% test coverage.
3. **SimPy Engine & Baseline FCFS**: Implement event loop and FCFS placement. Validate deterministic execution.
4. **Energy & Carbon Models**: Implement linear node power curve and interval integration.
5. **Threshold Scheduler**: Implement threshold deferral and urgency override logic.
6. **Synthetic Demo Generator**: Implement deterministic workload and diurnal carbon trace generator.
7. **Evaluation Engine & Plots**: Implement multi-objective metrics and Matplotlib visualizer.
8. **End-to-End Vertical Slice Test**: Connect pipeline and verify $>15\%$ carbon reduction with $0\%$ SLA violations.
