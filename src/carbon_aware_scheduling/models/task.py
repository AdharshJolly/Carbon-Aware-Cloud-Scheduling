"""Task domain model and status definitions for cloud workloads."""

from dataclasses import dataclass, field
from enum import StrEnum


class TaskStatus(StrEnum):
    """Lifecycle states of a cloud workload task."""

    SUBMITTED = "SUBMITTED"  # Created in workload, not yet arrived in simulation
    QUEUED = "QUEUED"  # Arrived in simulation, waiting in scheduler queue
    RUNNING = "RUNNING"  # Allocated to a node, actively executing
    COMPLETED = "COMPLETED"  # Finished execution within SLA deadline
    SLA_VIOLATED = "SLA_VIOLATED"  # Completed after deadline or dropped due to deadline breach


@dataclass
class Task:
    """Represents a cloud workload unit with resource demands, timing constraints, and runtime telemetry."""

    # Immutable Workload Input Specification
    id: str
    arrival_time: float  # Simulation time in seconds (>= 0.0)
    duration: float  # Required execution duration in seconds (> 0.0)
    cpu_request: float  # Required vCPU cores (> 0.0)
    memory_request: float  # Required RAM in GB (> 0.0)
    deadline: float  # Absolute simulation deadline in seconds (>= arrival_time + duration)
    delay_tolerance: bool = True  # True if deferrable batch job; False if urgent/interactive
    priority: int = 0  # Higher integer denotes higher scheduling priority
    region_constraints: list[str] = field(default_factory=lambda: ["GB"])

    # Mutable Runtime Simulation State
    status: TaskStatus = TaskStatus.SUBMITTED
    scheduled_time: float | None = None  # Timestamp when placement was decided
    start_time: float | None = None  # Timestamp when execution began on node
    completion_time: float | None = None  # Timestamp when execution finished
    assigned_node_id: str | None = None  # Identifier of executing node
    deferral_count: int = 0  # Number of times deferred by carbon-aware scheduler
    energy_consumed_kwh: float = 0.0  # Dynamic energy attributed to this task (kWh)
    carbon_emissions_gco2: float = 0.0  # Dynamic carbon emissions attributed (gCO2e)

    def __post_init__(self) -> None:
        """Validate input parameters and enforce physical/logical constraints."""
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError(f"Task id must be a non-empty string, got {self.id!r}")

        self.arrival_time = float(self.arrival_time)
        self.duration = float(self.duration)
        self.cpu_request = float(self.cpu_request)
        self.memory_request = float(self.memory_request)
        self.deadline = float(self.deadline)

        if self.arrival_time < 0.0:
            raise ValueError(
                f"Task {self.id}: arrival_time must be non-negative (>= 0), got {self.arrival_time}"
            )
        if self.duration <= 0.0:
            raise ValueError(
                f"Task {self.id}: duration must be strictly positive (> 0), got {self.duration}"
            )
        if self.cpu_request <= 0.0:
            raise ValueError(
                f"Task {self.id}: cpu_request must be strictly positive (> 0), got {self.cpu_request}"
            )
        if self.memory_request <= 0.0:
            raise ValueError(
                f"Task {self.id}: memory_request must be strictly positive (> 0), got {self.memory_request}"
            )

        # Allow 1e-9 numerical tolerance for floating-point additions
        min_feasible_deadline = self.arrival_time + self.duration
        if self.deadline < (min_feasible_deadline - 1e-9):
            raise ValueError(
                f"Task {self.id}: deadline ({self.deadline}) must be >= arrival_time ({self.arrival_time}) "
                f"+ duration ({self.duration}) = {min_feasible_deadline}"
            )

    @property
    def initial_slack(self) -> float:
        """Total allowable queuing delay buffer at task arrival time in seconds."""
        return max(0.0, self.deadline - (self.arrival_time + self.duration))

    def remaining_slack(self, current_time: float) -> float:
        """Remaining queuing delay buffer before immediate execution is required to meet deadline.

        Can be negative if current_time + duration exceeds deadline.
        """
        return self.deadline - (float(current_time) + self.duration)

    @property
    def wait_time(self) -> float | None:
        """Total queue waiting duration before execution commenced, or None if not yet started."""
        if self.start_time is not None:
            return max(0.0, self.start_time - self.arrival_time)
        return None

    @property
    def is_sla_breached(self) -> bool:
        """Check whether the task breached its SLA deadline."""
        if self.completion_time is not None:
            return self.completion_time > (self.deadline + 1e-9)
        return self.status == TaskStatus.SLA_VIOLATED
