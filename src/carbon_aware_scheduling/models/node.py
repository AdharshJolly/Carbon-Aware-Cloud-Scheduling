"""Compute node representation with multi-dimensional resource packing and power modeling."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from carbon_aware_scheduling.models.task import Task


@dataclass
class Node:
    """Represents a physical or virtual cloud server node with compute/memory capacity and linear power profile."""

    id: str
    cpu_capacity: float  # Total allocatable vCPU cores (e.g., 16.0)
    memory_capacity: float  # Total allocatable RAM in GB (e.g., 64.0)
    p_idle: float  # Static idle power consumption in Watts (e.g., 100.0)
    p_max: float  # Peak power consumption at 100% CPU in Watts (e.g., 250.0)
    region: str = "GB"  # Geographic datacenter region identifier

    # Runtime Allocation State
    cpu_allocated: float = 0.0
    memory_allocated: float = 0.0
    active_tasks: dict[str, "Task"] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Validate node physical characteristics and initial allocation invariant."""
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError(f"Node id must be a non-empty string, got {self.id!r}")

        self.cpu_capacity = float(self.cpu_capacity)
        self.memory_capacity = float(self.memory_capacity)
        self.p_idle = float(self.p_idle)
        self.p_max = float(self.p_max)
        self.cpu_allocated = float(self.cpu_allocated)
        self.memory_allocated = float(self.memory_allocated)

        if self.cpu_capacity <= 0.0:
            raise ValueError(
                f"Node {self.id}: cpu_capacity must be strictly positive (> 0), got {self.cpu_capacity}"
            )
        if self.memory_capacity <= 0.0:
            raise ValueError(
                f"Node {self.id}: memory_capacity must be strictly positive (> 0), got {self.memory_capacity}"
            )
        if self.p_idle < 0.0:
            raise ValueError(
                f"Node {self.id}: p_idle must be non-negative (>= 0), got {self.p_idle}"
            )
        if self.p_max < self.p_idle:
            raise ValueError(
                f"Node {self.id}: p_max ({self.p_max}) must be >= p_idle ({self.p_idle})"
            )
        if self.cpu_allocated < 0.0 or self.memory_allocated < 0.0:
            raise ValueError(f"Node {self.id}: allocated resources cannot be negative.")

    @property
    def cpu_utilization(self) -> float:
        """Current fractional CPU utilization in range [0.0, 1.0]."""
        if self.cpu_capacity <= 0.0:
            return 0.0
        return min(1.0, max(0.0, self.cpu_allocated / self.cpu_capacity))

    @property
    def memory_utilization(self) -> float:
        """Current fractional memory utilization in range [0.0, 1.0]."""
        if self.memory_capacity <= 0.0:
            return 0.0
        return min(1.0, max(0.0, self.memory_allocated / self.memory_capacity))

    @property
    def available_cpu(self) -> float:
        """Remaining unallocated vCPU cores."""
        return max(0.0, self.cpu_capacity - self.cpu_allocated)

    @property
    def available_memory(self) -> float:
        """Remaining unallocated RAM in GB."""
        return max(0.0, self.memory_capacity - self.memory_allocated)

    @property
    def current_power_watts(self) -> float:
        """Linear power curve model: P(u) = P_idle + (P_max - P_idle) * u_cpu."""
        return self.p_idle + (self.p_max - self.p_idle) * self.cpu_utilization

    def can_accommodate(self, task: "Task") -> bool:
        """Check whether the node has sufficient unallocated CPU and memory to host the task."""
        fits_cpu = (self.cpu_allocated + task.cpu_request) <= (self.cpu_capacity + 1e-6)
        fits_mem = (self.memory_allocated + task.memory_request) <= (self.memory_capacity + 1e-6)
        return fits_cpu and fits_mem

    def allocate(self, task: "Task") -> None:
        """Allocate resources for a task on this node.

        Raises:
            ValueError: If the task cannot fit or is already active on this node.
        """
        if task.id in self.active_tasks:
            raise ValueError(f"Task {task.id} is already allocated on node {self.id}")
        if not self.can_accommodate(task):
            raise ValueError(
                f"Cannot allocate task {task.id} on node {self.id}: insufficient capacity "
                f"(requires CPU: {task.cpu_request}, Mem: {task.memory_request}; "
                f"available CPU: {self.available_cpu:.2f}, Mem: {self.available_memory:.2f})"
            )

        self.cpu_allocated += task.cpu_request
        self.memory_allocated += task.memory_request
        self.active_tasks[task.id] = task
        task.assigned_node_id = self.id

    def release(self, task: "Task") -> None:
        """Release resources occupied by a finished or evicted task.

        Raises:
            KeyError: If the task is not currently active on this node.
        """
        if task.id not in self.active_tasks:
            raise KeyError(f"Task {task.id} is not active on node {self.id}")

        self.cpu_allocated = max(0.0, self.cpu_allocated - task.cpu_request)
        self.memory_allocated = max(0.0, self.memory_allocated - task.memory_request)
        del self.active_tasks[task.id]
        if len(self.active_tasks) == 0:
            self.cpu_allocated = 0.0
            self.memory_allocated = 0.0
