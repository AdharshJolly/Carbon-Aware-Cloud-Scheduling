## 2026-09-07T05:49:58Z

You are the Worker for Milestone 1A (Core Domain Models & Resource State).
Your Working Directory: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/worker_m1a

MANDATORY FIRST STEP:
Read D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/ORIGINAL_REQUEST.md in full before starting work.
Also read:
- D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/PROJECT.md
- D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/AGENTS.md
- D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/explorer_arch_p0/arch_report.md (Section 3.1)

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

SCOPE & EXCLUSIVE FILE OWNERSHIP:
You exclusively own and will create:
- src/carbon_aware_scheduling/models/task.py
- src/carbon_aware_scheduling/models/node.py
- src/carbon_aware_scheduling/models/cluster.py
- src/carbon_aware_scheduling/models/carbon_trace.py
- src/carbon_aware_scheduling/models/__init__.py
- tests/unit/test_models.py

SPECIFICATIONS TO IMPLEMENT:
1. `src/carbon_aware_scheduling/models/task.py`:
   - `TaskStatus` Enum: `SUBMITTED`, `QUEUED`, `RUNNING`, `COMPLETED`, `SLA_VIOLATED`
   - `Task` dataclass:
     - Inputs: `id: str`, `arrival_time: float`, `duration: float`, `cpu_request: float`, `memory_request: float`, `deadline: float`, `delay_tolerance: bool = True`, `priority: int = 0`, `region_constraints: list[str] = field(default_factory=lambda: ["GB"])`
     - Runtime state: `status: TaskStatus`, `scheduled_time: Optional[float]`, `start_time: Optional[float]`, `completion_time: Optional[float]`, `assigned_node_id: Optional[str]`, `deferral_count: int`, `energy_consumed_kwh: float`, `carbon_emissions_gco2: float`
     - Methods/Properties: `initial_slack`, `remaining_slack(current_time: float) -> float`, `wait_time`, `is_sla_breached`
     - Validation in `__post_init__`: duration > 0, cpu_request > 0, memory_request > 0, deadline >= arrival_time + duration.
2. `src/carbon_aware_scheduling/models/node.py`:
   - `Node` dataclass:
     - `id: str`, `cpu_capacity: float`, `memory_capacity: float`, `p_idle: float`, `p_max: float`, `region: str = "GB"`
     - Allocation state: `cpu_allocated: float = 0.0`, `memory_allocated: float = 0.0`, `active_tasks: dict[str, Task]`
     - Properties: `cpu_utilization`, `memory_utilization`, `current_power_watts` ($P_{idle} + (P_{max} - P_{idle}) \cdot u$)
     - Methods: `can_accommodate(task: Task) -> bool`, `allocate(task: Task) -> None`, `release(task: Task) -> None`
3. `src/carbon_aware_scheduling/models/cluster.py`:
   - `Cluster`:
     - `nodes: dict[str, Node]`
     - Properties: `total_cpu_capacity`, `total_cpu_allocated`, `cluster_cpu_utilization`, `current_total_power_watts`, `active_task_count`
     - Methods: `get_candidate_nodes(task: Task) -> list[Node]`, `allocate(task: Task, node: Node) -> None`, `release(task: Task, node: Node) -> None`
4. `src/carbon_aware_scheduling/models/carbon_trace.py`:
   - `CarbonTrace`:
     - `timestamps: np.ndarray`, `intensities: np.ndarray`
     - Methods:
       - `get_intensity(current_time: float) -> float`: Zero-order hold (step-function) lookup via `searchsorted`
       - `get_forecast(current_time: float, horizon_seconds: float) -> list[tuple[float, float]]`
       - `get_next_change_time(current_time: float) -> Optional[float]`
       - Summary statistics: `mean_intensity()`, `min_intensity()`, `max_intensity()`
5. `src/carbon_aware_scheduling/models/__init__.py`:
   - Export all domain classes cleanly.
6. `tests/unit/test_models.py`:
   - Comprehensive unit tests verifying:
     - Task creation, validation rejection of invalid parameters, slack calculation, SLA breach checks.
     - Node capacity checks, power curve math at 0%, 50%, 100% utilization, allocation/release lifecycle.
     - Cluster aggregate capacity, candidate node filtering, multi-node allocations.
     - CarbonTrace step lookup, boundary conditions, horizon forecasts, next change times.
7. Verification:
   Run:
   - `uv run ruff check .`
   - `uv run ruff format --check .`
   - `uv run pytest tests/unit/test_models.py`
   - `uv run pytest`

DELIVERABLE:
Write your handoff report to:
D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/worker_m1a/handoff.md
Update your progress in:
D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/worker_m1a/progress.md

When done, send a message to parent with your changes and test verification results.
