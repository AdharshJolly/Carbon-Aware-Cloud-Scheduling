# Handoff Report: Domain & Energy Model Investigation for Milestone 1C Schedulers

**Agent**: `explorer_m1c_1` (Explorer)  
**Milestone**: 1C (Schedulers)  
**Target File**: `.agents/explorer_m1c_1/handoff.md`  
**Date**: 2026-09-08  

---

## 1. Observation

Direct code and architectural observations were gathered by inspecting the codebase and existing test suites:

### 1.1 Task Model (`src/carbon_aware_scheduling/models/task.py`)
- **Immutability vs Mutability**:
  - Inputs (lines 22-30): `id: str`, `arrival_time: float` ($\ge 0$), `duration: float` ($> 0$), `cpu_request: float` ($> 0$), `memory_request: float` ($> 0$), `deadline: float` ($\ge \text{arrival\_time} + \text{duration}$), `delay_tolerance: bool = True`, `priority: int = 0`, `region_constraints: list[str] = ["GB"]`.
  - Mutable simulation state (lines 33-40):
    - `status: TaskStatus = TaskStatus.SUBMITTED` (`SUBMITTED`, `QUEUED`, `RUNNING`, `COMPLETED`, `SLA_VIOLATED`).
    - `scheduled_time: float | None = None` (timestamp when placement was decided).
    - `start_time: float | None = None` (timestamp when execution began on node).
    - `completion_time: float | None = None` (timestamp when execution finished).
    - `assigned_node_id: str | None = None` (node identifier).
    - `deferral_count: int = 0` (counter incremented by carbon-aware scheduler upon deferral).
    - `energy_consumed_kwh: float = 0.0` and `carbon_emissions_gco2: float = 0.0`.
- **Key Methods**:
  - `remaining_slack(current_time: float) -> float` (lines 83-88):
    $$\text{remaining\_slack}(t) = \text{self.deadline} - (t + \text{self.duration})$$
    Can be positive (buffer exists), zero (run immediately or violate SLA), or negative (SLA breach already mathematically unavoidable).
  - `initial_slack` (line 79): $\max(0.0, \text{deadline} - (\text{arrival\_time} + \text{duration}))$.
  - `wait_time` (lines 91-95): $\max(0.0, \text{start\_time} - \text{arrival\_time})$ when `start_time` is set, else `None`.
  - `is_sla_breached` (lines 98-102): checks $\text{completion\_time} > \text{deadline} + 10^{-9}$ or `status == TaskStatus.SLA_VIOLATED`.

### 1.2 Node Model (`src/carbon_aware_scheduling/models/node.py`)
- **Capacity and Allocation**:
  - Hardware characteristics (lines 14-19): `id: str`, `cpu_capacity: float` ($> 0$), `memory_capacity: float` ($> 0$), `p_idle: float` ($\ge 0$), `p_max: float` ($\ge p_{\text{idle}}$), `region: str = "GB"`.
  - State attributes (lines 22-24): `cpu_allocated: float`, `memory_allocated: float`, `active_tasks: dict[str, Task]`.
  - `can_accommodate(task: Task) -> bool` (lines 86-90):
    Checks `(cpu_allocated + task.cpu_request) <= (cpu_capacity + 1e-6)` and `(memory_allocated + task.memory_request) <= (memory_capacity + 1e-6)`.
  - `allocate(task: Task) -> None` (lines 92-111):
    Raises `ValueError` if `task.id in active_tasks` or not `can_accommodate(task)`.
    Increments `cpu_allocated` and `memory_allocated`, inserts `active_tasks[task.id] = task`, and sets `task.assigned_node_id = self.id`.
  - `release(task: Task) -> None` (lines 112-127):
    Raises `KeyError` if `task.id not in active_tasks`.
    Decrements `cpu_allocated` and `memory_allocated`, deletes `active_tasks[task.id]`, and clamps to $0.0$ when empty.
  - Utilization and Power Properties (lines 57-84):
    - `cpu_utilization = min(1.0, max(0.0, cpu_allocated / cpu_capacity))`
    - `current_power_watts = p_idle + (p_max - p_idle) * cpu_utilization`
    - `available_cpu = max(0.0, cpu_capacity - cpu_allocated)`
    - `available_memory = max(0.0, memory_capacity - memory_allocated)`

### 1.3 Cluster Model (`src/carbon_aware_scheduling/models/cluster.py`)
- **Aggregation and Candidate Discovery**:
  - Container: `self.nodes: dict[str, Node]` (line 16).
  - `get_candidate_nodes(task: Task) -> list[Node]` (lines 76-91):
    Filters nodes where `task.region_constraints` allows `node.region` AND `node.can_accommodate(task)` is True.
  - `allocate(task: Task, node: Node) -> None` (lines 93-103):
    Validates `node.id in self.nodes` (raises `KeyError` if alien), delegates to `self.nodes[node.id].allocate(task)`.
  - `release(task: Task, node: Node) -> None` (lines 104-113):
    Validates `node.id in self.nodes` (raises `KeyError` if alien), delegates to `self.nodes[node.id].release(task)`.
  - Cluster aggregates (lines 35-74): `total_cpu_capacity`, `total_memory_capacity`, `total_cpu_allocated`, `total_memory_allocated`, `cluster_cpu_utilization`, `cluster_memory_utilization`, `current_total_power_watts`, `active_task_count`.

### 1.4 CarbonTrace Model (`src/carbon_aware_scheduling/models/carbon_trace.py`)
- **Lookup and Forecast APIs**:
  - `get_intensity(current_time: float) -> float` (lines 51-67):
    Zero-order hold (ZOH) lookup: index found via `np.searchsorted(timestamps, current_time, side="right") - 1`. Clamps to first intensity if before start, holds last if beyond end.
  - `get_forecast(current_time: float, horizon_seconds: float) -> list[tuple[float, float]]` (lines 69-99):
    Validates `horizon_seconds >= 0.0`. Returns list of `(timestamp, intensity)` tuples spanning $[t_{\text{current}}, t_{\text{current}} + \text{horizon}]$.
  - `get_next_change_time(current_time: float) -> float | None` (lines 101-114):
    Finds earliest timestamp in trace strictly greater than `current_time`. Returns `None` if at or past final timestamp.
  - Summary metrics (lines 116-126): `mean_intensity()`, `min_intensity()`, `max_intensity()`.

### 1.5 Energy & Carbon Calculation Models (`src/carbon_aware_scheduling/energy/`)
- `calculate_node_power(node, model="linear")` (lines 14-44 of `power_model.py`):
  Linear: $P(u) = P_{\text{idle}} + (P_{\text{max}} - P_{\text{idle}}) \times u$.
- `calculate_task_power(task, node)` (lines 61-87 of `power_model.py`):
  Dynamic attributable power: $\frac{\text{task.cpu\_request}}{\text{node.cpu\_capacity}} \times (P_{\text{max}} - P_{\text{idle}})$.
- `calculate_interval_energy(power_watts, duration_seconds)` (lines 89-113):
  $E = \frac{P \times \Delta t}{3,600,000} \text{ kWh}$.
- `calculate_interval_emissions(energy_kwh, carbon_intensity_gco2_kwh)` (lines 7-34 of `carbon_calc.py`):
  $\text{Emissions} = E \times \text{CI} \text{ gCO}_2\text{e}$.
- `calculate_carbon_savings(baseline_emissions, policy_emissions)` (lines 88-124 of `carbon_calc.py`):
  $\text{Savings} \% = \frac{\text{baseline} - \text{policy}}{\text{baseline}} \times 100$. Handles 0 baseline without division by zero.

### 1.6 Architectural Interface Contracts (`PROJECT.md` Lines 107-117 & `ORIGINAL_REQUEST.md` Lines 270-276)
- Schedulers must implement:
  - `bind(cluster, carbon_trace, trigger_cb)`
  - `on_task_arrival(task, current_time)`
  - `on_task_completion(task, current_time)`
  - `schedule_queue(current_time) -> list[tuple[Task, Node]]`
  - `get_next_wakeup_time(current_time) -> float | None`
- Decision logging requirement:
  Must log: `current CI`, `threshold`, `selected execution time`, `deferral duration`, `deadline`, and `decision reason`.

---

## 2. Logic Chain

From these direct observations, the exact scheduling interactions, data flows, invariants, and side-effect boundaries are deduced:

### 2.1 Task Interaction & Lifecycle Flow
1. **Workload to Scheduler (`on_task_arrival`)**:
   - When the simulation releases a task at its arrival time, `task.status` transitions from `TaskStatus.SUBMITTED` to `TaskStatus.QUEUED`.
   - The scheduler appends `task` to its internal FIFO queue (`self.queue`).
2. **Scheduling Evaluation (`schedule_queue`)**:
   - The scheduler inspects candidate tasks in `self.queue`.
   - Slack query: The scheduler calls `task.remaining_slack(current_time)`.
   - Delay tolerance query: The scheduler inspects `task.delay_tolerance`.
   - If scheduled: `task` is removed from `self.queue`, `task.scheduled_time = current_time` is set.
   - If deferred: `task.deferral_count += 1` is incremented; `task` remains in `self.queue`.
3. **Dispatch to Simulation Engine**:
   - `schedule_queue` yields placement pairs `(task, node)`.
   - The simulation engine executes `cluster.allocate(task, node)`. (Note: this automatically populates `task.assigned_node_id = node.id` and updates node CPU/memory allocations).
   - `task.status` transitions to `TaskStatus.RUNNING` and `task.start_time = current_time`.
4. **Completion (`on_task_completion`)**:
   - The simulation engine calls `cluster.release(task, node)`.
   - `task.completion_time = current_time`.
   - `task.status = TaskStatus.COMPLETED` if `completion_time <= deadline` else `TaskStatus.SLA_VIOLATED`.
   - `scheduler.on_task_completion(task, current_time)` is invoked to notify the scheduler that resources have been freed, allowing an immediate dispatch evaluation.

### 2.2 Intra-Tick Virtual Capacity Tracking in `schedule_queue`
When multiple tasks are waiting in `self.queue` at the same simulation tick $t$:
- If Task A is placed on Node 1, Node 1's allocatable capacity for subsequent Task B in that *same tick* must reflect Task A's footprint.
- **Deduction on Allocation Side-Effects**:
  - Calling `node.allocate(task)` directly inside `schedule_queue` mutates the physical `node.active_tasks` before the simulation engine process actually starts the task. If done tentatively, it requires rollback (`node.release(task)`).
  - A cleaner, invariant-preserving design for `schedule_queue`: maintain an ephemeral intra-tick reservation dictionary:
    ```python
    virtual_cpu_used: dict[str, float] = defaultdict(float)
    virtual_mem_used: dict[str, float] = defaultdict(float)
    ```
    Where candidate feasibility is:
    ```python
    (node.cpu_allocated + virtual_cpu_used[node.id] + task.cpu_request) <= (node.cpu_capacity + 1e-6)
    (node.memory_allocated + virtual_mem_used[node.id] + task.memory_request) <= (node.memory_capacity + 1e-6)
    ```
  - When Task A is matched to Node 1, `virtual_cpu_used[node.id] += task.cpu_request` and `virtual_mem_used[node.id] += task.memory_request`.
  - This avoids polluting `node.active_tasks` with un-started tasks and eliminates fragile allocate/release rollbacks.

### 2.3 CarbonTrace Interface for Schedulers
1. **Current Intensity**:
   `current_ci = self.carbon_trace.get_intensity(current_time)` provides the instantaneous grid signal.
2. **Forecast Lookahead for Deferral Feasibility**:
   - To defer a delay-tolerant task when `current_ci > threshold`, the scheduler must verify that deferring actually has an expected benefit:
     - Available deferral horizon: $H = \text{task.remaining\_slack}(current\_time)$.
     - Query: `forecast = self.carbon_trace.get_forecast(current_time, horizon_seconds=H)`.
     - Feasibility condition: Check if there exists any future interval $(t_k, \text{ci}_k)$ where $t_k > current\_time$, $t_k \le current\_time + H$, and $\text{ci}_k < current\_ci$.
     - If yes: Deferral is justified; defer task.
     - If no: The current carbon intensity is already the minimum achievable before the task's deadline; deferral would only risk SLA penalties without carbon benefits. Therefore, schedule immediately if capacity allows!
3. **Adaptive Wakeup Calculation (`get_next_wakeup_time`)**:
   - FCFS requires no time-based wakeups (`return None`).
   - ThresholdScheduler must wake up at the minimum of:
     a) Next carbon intensity transition: `self.carbon_trace.get_next_change_time(current_time)`.
     b) Earliest urgency threshold for any deferred task in `self.queue`:
        $$t_{\text{urgent}} = current\_time + (\text{task.remaining\_slack}(current\_time) - \text{safety\_margin})$$

### 2.4 Data Structure for Scheduling Decision Records
To strictly meet `ORIGINAL_REQUEST.md` (line 274: *"Must log: current CI, threshold, selected execution time, deferral duration, deadline, decision reason"*), the `SchedulingDecisionRecord` dataclass should be:

```python
@dataclass
class SchedulingDecisionRecord:
    timestamp: float                    # Simulation time when decision occurred
    task_id: str                        # Target task identifier
    action: str                         # "SCHEDULE", "DEFER", "FORCE_RUN_DEADLINE", "WAIT_RESOURCES"
    assigned_node_id: str | None        # Node assigned if scheduled, else None
    current_ci: float                   # Grid CI at decision time (gCO2e/kWh)
    threshold: float | None             # Scheduler threshold (None for FCFS)
    execution_time: float | None        # Selected start time (current_time if scheduled)
    deferral_duration: float            # Total time delayed so far (current_time - task.arrival_time)
    deadline: float                     # Absolute SLA deadline of the task
    remaining_slack: float              # Remaining slack buffer at decision time
    reason: str                         # Descriptive justification string
```

### 2.5 Side-Effect Boundaries
- **Permitted Side Effects in Scheduler**:
  - `task.status = TaskStatus.QUEUED` upon arrival.
  - `task.deferral_count += 1` upon deferral.
  - `task.scheduled_time = current_time` upon placement decision.
  - Removal of placed tasks from `self.queue`.
  - Appending to `self.decision_log`.
- **Strictly Prohibited Side Effects in Scheduler**:
  - NO physical mutation of `node.active_tasks` or `cluster.nodes` inside `schedule_queue` (leave physical allocation to the simulation engine or dispatch loop).
  - NO mutation of immutable workload specs (`arrival_time`, `duration`, `cpu_request`, `memory_request`, `deadline`, `delay_tolerance`, `priority`, `region_constraints`).
  - NO calculation of power draw, energy consumed, or emissions (strictly policy-independent in Layer 2/Layer 4).
  - NO manipulation of simulation clocks or SimPy environment timers.

---

## 3. Caveats

1. **Intra-Tick vs Continuous SimPy Execution**:
   In discrete-event simulation, tasks arriving at the exact same floating-point timestamp are processed sequentially. Deterministic tie-breaking (`(priority DESC, arrival_time ASC, id ASC)`) is essential to ensure bit-for-bit reproducibility across runs.
2. **Preemption Not Supported in M1**:
   Per `AGENTS.md` §15, jobs are non-preemptible. Once allocated, a task cannot be evicted or suspended until completion.
3. **Epsilon Tolerances**:
   Floating-point arithmetic in `remaining_slack` ($D - (t + L)$) and `can_accommodate` uses `1e-6` to prevent false rejections due to IEEE 754 precision limits.
4. **Safety Margin Parameter**:
   The `safety_margin_seconds` in `ThresholdScheduler` defaults to 0.0 or a small configurable window (e.g. 300.0s). When `remaining_slack <= safety_margin_seconds`, FORCE_RUN triggers.

---

## 4. Conclusion

1. The existing domain models (`Task`, `Node`, `Cluster`, `CarbonTrace`) and energy models (`power_model.py`, `carbon_calc.py`) provide **all necessary primitives** for Milestone 1C Schedulers without requiring any modifications.
2. `BaseScheduler`, `FCFSScheduler`, and `ThresholdScheduler` have clearly defined, non-overlapping responsibilities:
   - `BaseScheduler`: Abstract interface, queue storage, binding to `Cluster` and `CarbonTrace`, decision logging.
   - `FCFSScheduler`: Arrival-order greedy allocation, carbon-agnostic, zero wakeups (`get_next_wakeup_time() -> None`).
   - `ThresholdScheduler`: Urgency-aware ordering, deferral under high CI with forecast validation, FORCE_RUN override on near-deadline slack, adaptive wakeups based on `carbon_trace.get_next_change_time()` and task deadline horizons.
3. A standardized `SchedulingDecisionRecord` satisfies all 6 mandatory logging fields from `ORIGINAL_REQUEST.md`.
4. Using an ephemeral intra-tick reservation map (`virtual_cpu_used`, `virtual_mem_used`) guarantees clean multi-task packing within a single simulation tick without fragile allocate/release rollbacks.

---

## 5. Verification Method

To independently verify the facts and findings of this report:
1. Run existing test suites:
   ```powershell
   uv run pytest tests/unit/test_models.py tests/unit/test_energy.py -v
   ```
   (Confirms all 65 unit tests for models and energy models pass cleanly).
2. Verify code quality and typing:
   ```powershell
   uv run ruff check src/carbon_aware_scheduling/models src/carbon_aware_scheduling/energy
   ```
3. Inspect lines in the referenced files:
   - `src/carbon_aware_scheduling/models/task.py`: lines 33-40 (mutable state), lines 83-88 (`remaining_slack`).
   - `src/carbon_aware_scheduling/models/node.py`: lines 86-127 (`can_accommodate`, `allocate`, `release`).
   - `src/carbon_aware_scheduling/models/cluster.py`: lines 76-113 (`get_candidate_nodes`, `allocate`, `release`).
   - `src/carbon_aware_scheduling/models/carbon_trace.py`: lines 51-114 (`get_intensity`, `get_forecast`, `get_next_change_time`).
