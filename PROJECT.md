# Project: Carbon-Aware Cloud Resource Scheduling Platform

## Architecture
The platform implements a four-layer, policy-independent architecture for discrete-event simulation of cloud resource scheduling under time-varying grid carbon intensity:

$$\text{Workload} \longrightarrow \text{Scheduler} \longrightarrow \text{SimPy Simulator} \longrightarrow \text{Energy Model} \longrightarrow \text{Carbon Model} \longrightarrow \text{Evaluation Engine} \longrightarrow \text{Results \& Visualizations}$$

### Core Design Rules
1. **Policy-Independent Core**: Schedulers (FCFS and Threshold) plug into identical cluster state, simulation event loops, power curves, carbon integrators, and evaluation engines.
2. **Deterministic Execution**: All simulations run with explicit random seeds and zero unseeded nondeterminism.
3. **Multi-Objective Trade-Offs**: Evaluation jointly measures Carbon ($\text{gCO}_2\text{e}$, % savings), Performance (SLA violations, completion delay, makespan), and Cost (compute-node-hours, energy cost).
4. **No Data Fabrication**: Anonymized Azure regions, synthetic deadlines, and estimated power models are explicitly declared and tagged as assumptions.
5. **Configuration-Driven**: All runs are driven by YAML configs preserving input metadata and random seeds.

---

## Feature Inventory
| # | Feature | Description | Milestone | Source |
|---|---------|-------------|-----------|--------|
| 1 | Repository & Tooling Skeleton | Hatchling build backend, pyproject.toml, uv package manager, ruff, pytest | Milestone 0 | env_report |
| 2 | AGENTS.md Rulebook | 17-section persistent project rulebook with exact CLI commands and coding standards | Milestone 0 | env_report, SSOT §13 |
| 3 | Project Status Tracking | docs/PROJECT_STATUS.md maintaining live phase, blockers, next steps | Milestone 0 | ORIGINAL_REQUEST §14 |
| 4 | Task & Workload Domain Model | Task dataclass (immutable inputs + mutable state, slack & deadline calculations) | Milestone 1A | spec_report §6.1, arch_report §3.1 |
| 5 | Node & Cluster Resource Model | Multi-dimensional resource packing (vCPU, Memory GB), candidate selection, power specs | Milestone 1A | spec_report §6.1, arch_report §3.1 |
| 6 | Carbon Trace & Forecast Model | Zero-order hold lookup, horizon forecasts, next-change event timestamps | Milestone 1A | spec_report §5.2, arch_report §3.1 |
| 7 | Server Power Model | Utilization-to-power curve: $P(u) = P_{idle} + (P_{max} - P_{idle}) \cdot u$ | Milestone 1B | spec_report §6.1, arch_report §3.4 |
| 8 | Energy Integrator | Interval energy calculation (kWh) and task-level dynamic energy attribution | Milestone 1B | spec_report §6.1, arch_report §3.4 |
| 9 | Carbon Emission Model | Step-wise carbon calculation $\text{CO}_2\text{e} = E \times \text{CI}(t)$, total emissions, savings % | Milestone 1B | spec_report §6.2, arch_report §3.5 |
| 10 | BaseScheduler Interface | Abstract contract, event hooks, placement generation, decision records | Milestone 1C | spec_report §7, arch_report §3.3 |
| 11 | FCFS Baseline Scheduler | Carbon-agnostic First-Come, First-Served greedy placement | Milestone 1C | spec_report §7.1, arch_report §3.3 |
| 12 | Threshold Carbon-Aware Scheduler | Carbon intensity thresholding with deadline urgency override (FORCE_RUN) | Milestone 1C | spec_report §7.2, arch_report §3.3 |
| 13 | SimPy Discrete-Event Core | SimPy environment, workload release, event-driven dispatch loop, process management | Milestone 1D | spec_report §3, arch_report §3.2 |
| 14 | Telemetry & Power Monitor | Periodic cluster utilization, power, and emissions time-series recording | Milestone 1D | spec_report §3, arch_report §3.2 |
| 15 | Multi-Objective Evaluator | SimulationMetrics computation (Carbon, SLA violation %, makespan, wait times, costs) | Milestone 1E | spec_report §9, arch_report §3.6 |
| 16 | Synthetic Demo Dataset Generator | Deterministic (seed 42) 4-node cluster, 30 mixed tasks, 24h diurnal carbon curve | Milestone 1E | spec_report §1.2, arch_report §3.7 |
| 17 | Programmatic Visualizations | Headless Matplotlib generation of Gantt-carbon timeline, decision scatter, comparison bars | Milestone 1E | spec_report §10, arch_report §3.8 |
| 18 | CLI Demo & Configuration Engine | `carbon-sim` / `python -m carbon_aware_scheduling.cli` with `--compare` support | Milestone 1E | spec_report §10, env_report §5 |
| 19 | Comprehensive Test Suite | Unit, integration, regression, and edge case test suites (Tiers 1-4) | Milestone 1F | ORIGINAL_REQUEST §7, §15 |
| 20 | Azure VM Trace Parser | Ingestion and normalization of Azure Public Dataset VM Traces v2 (Parquet) | Milestone 2 | spec_report §5.1 |
| 21 | NESO Carbon API Client | Live & cached client for Great Britain half-hourly carbon intensity & 96h forecasts | Milestone 2 | spec_report §5.2 |
| 22 | Data Alignment Pipeline | Timestamp alignment of Azure VM traces with NESO carbon intervals | Milestone 2 | spec_report §5.3 |
| 23 | Forecast Uncertainty Engine | 3-mode evaluation (Mode A Perfect, Mode B Real NESO, Mode C Injected Error) | Milestone 3 | spec_report §8.1 |
| 24 | Workload Flexibility Sweeper | 8-level slack sweep (0 to 24h) evaluating diminishing returns | Milestone 3 | spec_report §8.2 |
| 25 | Automated Experiment Matrix Runner | Batch runner executing 144 configurations deterministically | Milestone 3 | spec_report §8.3 |
| 26 | Adaptive (FTL) Scheduler | Online switching multi-heuristic meta-policy | Milestone 3 | spec_report §7.3 |
| 27 | Capstone Stretch Goal | Selected prototype (Kubernetes kind plugin or Streamlit HITL dashboard) | Milestone 4 | spec_report §4, §11 |

---

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| M0 | Project Skeleton & Rulebook | Git init, pyproject.toml, uv venv, AGENTS.md, docs/PROJECT_STATUS.md, directory tree | None | DONE |
| M1A | Core Domain Models | Task/TaskStatus, Node/Cluster multi-resource packing, CarbonTrace models | M0 | DONE |
| M1B | Energy & Carbon Engines | Power curves ($P(u)$), interval energy (kWh), carbon emissions, relative savings | M1A | DONE |
| M1C | Schedulers (FCFS & Threshold) | BaseScheduler, FCFSScheduler, ThresholdScheduler with FORCE_RUN | M1A, M1B | IN_PROGRESS |
| M1D | SimPy Simulation Engine | Event-driven simulation core, adaptive dispatch loop, telemetry monitor | M1A, M1B, M1C | PLANNED |
| M1E | Evaluation, Synthetic Data, Viz & CLI | Metrics calculator, deterministic synthetic dataset, Matplotlib plots, YAML CLI demo | M1D | PLANNED |
| M1F | Vertical Slice E2E Verification | End-to-end integration, passing 100% of unit/integration/regression tests, running demo | M1E | PLANNED |
| M2 | Real Data Pipeline | Azure VM trace parser, NESO API client, data alignment pipeline | M1F | FUTURE |
| M3 | Research Experiments Matrix | 144-run matrix (Forecast Modes A/B/C, Slack sweep, Adaptive scheduler) | M2 | FUTURE |
| M4 | Capstone Evaluation & Stretch Goal | Final report, trade-off analysis, single selected stretch goal | M3 | FUTURE |

---

## Interface Contracts

### Domain Models ↔ Schedulers
```python
class Task:
    id: str
    arrival_time: float
    duration: float
    cpu_request: float
    memory_request: float
    deadline: float
    delay_tolerance: bool
    priority: int
    region_constraints: List[str]
    status: TaskStatus
    scheduled_time: Optional[float]
    start_time: Optional[float]
    completion_time: Optional[float]
    assigned_node_id: Optional[str]
    deferral_count: int
    def remaining_slack(self, current_time: float) -> float: ...

class Node:
    id: str
    cpu_capacity: float
    memory_capacity: float
    p_idle: float
    p_max: float
    region: str
    cpu_allocated: float
    memory_allocated: float
    def can_accommodate(self, task: Task) -> bool: ...
    def allocate(self, task: Task) -> None: ...
    def release(self, task: Task) -> None: ...

class CarbonTrace:
    def get_intensity(self, current_time: float) -> float: ...
    def get_forecast(self, current_time: float, horizon_seconds: float) -> List[tuple[float, float]]: ...
    def get_next_change_time(self, current_time: float) -> Optional[float]: ...
```

### Schedulers ↔ Simulation Engine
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

### Simulation Engine ↔ Energy & Carbon Models
```python
def calculate_node_power(node: Node) -> float:
    # Watts = P_idle + (P_max - P_idle) * (cpu_allocated / cpu_capacity)

def calculate_interval_energy(power_watts: float, duration_seconds: float) -> float:
    # kWh = (Watts * seconds) / 3,600,000

def calculate_interval_emissions(energy_kwh: float, carbon_intensity: float) -> float:
    # gCO2e = kWh * (gCO2e / kWh)
```

### Simulation Engine ↔ Evaluation Engine
```python
@dataclass
class SimulationResult:
    config: dict
    scheduler_name: str
    completed_tasks: List[Task]
    time_series_records: List[dict]
    decision_records: List[SchedulingDecisionRecord]
    makespan: float

class EvaluationEngine:
    def evaluate(self, result: SimulationResult, baseline_result: Optional[SimulationResult] = None) -> SimulationMetrics: ...
```

---

## Code Layout
```
src/carbon_aware_scheduling/
├── __init__.py
├── cli.py
├── data/
│   ├── __init__.py
│   ├── schema.py
│   └── synthetic.py
├── models/
│   ├── __init__.py
│   ├── task.py
│   ├── node.py
│   ├── cluster.py
│   └── carbon_trace.py
├── energy/
│   ├── __init__.py
│   ├── power_model.py
│   └── carbon_model.py
├── scheduler/
│   ├── __init__.py
│   ├── base.py
│   ├── fcfs.py
│   └── threshold.py
├── simulation/
│   ├── __init__.py
│   ├── simulator.py
│   └── monitor.py
├── evaluation/
│   ├── __init__.py
│   ├── metrics.py
│   └── visualization.py
└── utils/
    ├── __init__.py
    └── config.py
tests/
├── conftest.py
├── unit/
├── integration/
└── regression/
```
