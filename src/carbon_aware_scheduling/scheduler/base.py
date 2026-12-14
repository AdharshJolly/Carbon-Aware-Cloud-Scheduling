"""Policy-independent abstract base scheduler and scheduling decision data models."""

from abc import ABC, abstractmethod
from collections.abc import Callable
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Optional

if TYPE_CHECKING:
    from carbon_aware_scheduling.models.carbon_trace import CarbonTrace
    from carbon_aware_scheduling.models.cluster import Cluster
    from carbon_aware_scheduling.models.node import Node
    from carbon_aware_scheduling.models.task import Task


class DecisionType(StrEnum):
    """Categorical classification of scheduling actions taken."""

    DISPATCH = "DISPATCH"
    SCHEDULE = "SCHEDULE"
    DEFER = "DEFER"
    WAIT_CAPACITY = "WAIT_CAPACITY"
    WAIT_RESOURCES = "WAIT_RESOURCES"
    FORCE_RUN = "FORCE_RUN"

    def __str__(self) -> str:
        return self.value


class SchedulingDecision:
    """Structured audit log entry capturing justification and metrics of a scheduling decision."""

    def __init__(
        self,
        task_id: str,
        timestamp: float,
        action: DecisionType | str,
        node_id: str | None = None,
        current_ci: float = 0.0,
        threshold_ci: float | None = None,
        deadline: float = 0.0,
        remaining_slack: float = 0.0,
        selected_execution_time: float | None = None,
        deferral_duration: float = 0.0,
        reason: str = "",
        *,
        assigned_node_id: str | None = None,
        threshold: float | None = None,
    ) -> None:
        self.task_id: str = str(task_id)
        self.timestamp: float = float(timestamp)

        if isinstance(action, str) and not isinstance(action, DecisionType):
            try:
                self.action: DecisionType | str = DecisionType(action)
            except ValueError:
                self.action = action
        else:
            self.action = action

        self.node_id: str | None = assigned_node_id if assigned_node_id is not None else node_id
        self.current_ci: float = float(current_ci)
        self.threshold_ci: float | None = threshold if threshold is not None else threshold_ci
        self.deadline: float = float(deadline)
        self.remaining_slack: float = float(remaining_slack)
        self.selected_execution_time: float | None = (
            float(selected_execution_time) if selected_execution_time is not None else None
        )
        self.deferral_duration: float = float(deferral_duration)
        self.reason: str = str(reason)

    @property
    def assigned_node_id(self) -> str | None:
        """Compatibility alias for node_id."""
        return self.node_id

    @property
    def threshold(self) -> float | None:
        """Compatibility alias for threshold_ci."""
        return self.threshold_ci

    def to_dict(self) -> dict[str, Any]:
        """Convert decision record to a flat dictionary for CSV logging and metric evaluation."""
        action_val = self.action.value if hasattr(self.action, "value") else str(self.action)
        return {
            "task_id": self.task_id,
            "timestamp": self.timestamp,
            "action": action_val,
            "node_id": self.node_id,
            "assigned_node_id": self.node_id,
            "current_ci": self.current_ci,
            "threshold_ci": self.threshold_ci,
            "threshold": self.threshold_ci,
            "deadline": self.deadline,
            "remaining_slack": self.remaining_slack,
            "selected_execution_time": self.selected_execution_time,
            "deferral_duration": self.deferral_duration,
            "reason": self.reason,
        }

    def __repr__(self) -> str:
        return (
            f"SchedulingDecision(task_id={self.task_id!r}, timestamp={self.timestamp:.1f}, "
            f"action={self.action!r}, node_id={self.node_id!r}, current_ci={self.current_ci:.1f}, "
            f"remaining_slack={self.remaining_slack:.1f})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SchedulingDecision):
            return False
        return (
            self.task_id == other.task_id
            and abs(self.timestamp - other.timestamp) < 1e-9
            and str(self.action) == str(other.action)
            and self.node_id == other.node_id
            and abs(self.current_ci - other.current_ci) < 1e-6
            and self.threshold_ci == other.threshold_ci
            and abs(self.deadline - other.deadline) < 1e-9
            and abs(self.remaining_slack - other.remaining_slack) < 1e-6
            and self.selected_execution_time == other.selected_execution_time
            and abs(self.deferral_duration - other.deferral_duration) < 1e-6
            and self.reason == other.reason
        )


# Compatibility aliases
SchedulingDecisionRecord = SchedulingDecision
DecisionRecord = SchedulingDecision


class BaseScheduler(ABC):
    """Abstract base class establishing the policy-independent scheduling interface."""

    def __init__(self, name: str = "base") -> None:
        self.name: str = name
        self.cluster: Cluster | None = None
        self.carbon_trace: CarbonTrace | None = None
        self.trigger_cb: Callable[[], None] | None = None
        self.queue: list[Task] = []
        self.decision_records: list[SchedulingDecision] = []
        # Per-region carbon traces (set by the engine for multi-region runs, else None).
        self.region_traces: dict[str, CarbonTrace] | None = None
        # Power-state info published by the engine (None / 0.0 when node sleep is disabled).
        # `asleep_nodes` is a live view of the engine's set of sleeping node ids.
        self.asleep_nodes: set[str] | None = None
        self.wake_seconds: float = 0.0

    @property
    def decision_log(self) -> list[SchedulingDecision]:
        """Reference to accumulated scheduling decision records."""
        return self.decision_records

    @property
    def trigger_dispatch_cb(self) -> Callable[[], None] | None:
        """Reference to simulation dispatch trigger callback."""
        return self.trigger_cb

    def bind(
        self,
        cluster: "Cluster",
        carbon_trace: "CarbonTrace",
        trigger_cb: Callable[[], None] | None = None,
    ) -> None:
        """Bind scheduler to cluster state, carbon intensity trace, and event callback."""
        self.cluster = cluster
        self.carbon_trace = carbon_trace
        self.trigger_cb = trigger_cb

    def on_task_arrival(self, task: "Task", current_time: float) -> None:
        """Lifecycle hook invoked when a new task arrives in the simulation."""
        from carbon_aware_scheduling.models.task import TaskStatus

        if task.status == TaskStatus.SUBMITTED:
            task.status = TaskStatus.QUEUED
        if task not in self.queue:
            self.queue.append(task)
        if self.trigger_cb is not None:
            self.trigger_cb()

    def on_task_completion(self, task: "Task", current_time: float) -> None:
        """Lifecycle hook invoked when a task finishes execution and releases resources."""
        if task in self.queue:
            self.queue.remove(task)
        if self.trigger_cb is not None:
            self.trigger_cb()

    def select_node(
        self,
        task: "Task",
        virtual_allocations: dict[str, tuple[float, float]] | None = None,
    ) -> Optional["Node"]:
        """Deterministic First-Fit node selector respecting region constraints and virtual reservations.

        Candidate nodes are sorted deterministically by node.id.

        Args:
            task: Task requiring node placement.
            virtual_allocations: Optional mapping of node_id -> (v_cpu, v_mem) reserved during
                current schedule_queue pass before physical allocation.

        Returns:
            First candidate Node capable of accommodating the task, or None if no node fits.
        """
        if self.cluster is None:
            return None

        candidates: list[Node] = []
        for node in self.cluster.nodes.values():
            if task.region_constraints and node.region not in task.region_constraints:
                continue

            v_cpu, v_mem = (0.0, 0.0)
            if virtual_allocations is not None:
                v_cpu, v_mem = virtual_allocations.get(node.id, (0.0, 0.0))

            eff_allocated_cpu = node.cpu_allocated + v_cpu
            eff_allocated_mem = node.memory_allocated + v_mem

            fits_cpu = (eff_allocated_cpu + task.cpu_request) <= (node.cpu_capacity + 1e-6)
            fits_mem = (eff_allocated_mem + task.memory_request) <= (node.memory_capacity + 1e-6)

            if fits_cpu and fits_mem:
                candidates.append(node)

        if not candidates:
            return None

        return self._choose_node(candidates)

    def _choose_node(self, candidates: list["Node"]) -> "Node":
        """Pick one of the feasible nodes. Default: first by node id (deterministic first-fit)."""
        return min(candidates, key=lambda n: n.id)

    def record_decision(self, decision: SchedulingDecision) -> None:
        """Append a decision record to the internal audit log."""
        self.decision_records.append(decision)

    def get_decision_records(self) -> list[SchedulingDecision]:
        """Retrieve full audit history of scheduling decisions."""
        return list(self.decision_records)

    def clear_decision_records(self) -> None:
        """Reset decision records audit log."""
        self.decision_records.clear()

    @abstractmethod
    def schedule_queue(self, current_time: float) -> list[tuple["Task", "Node"]]:
        """Evaluate pending queue at current_time and return list of (Task, Node) placements.

        Must follow non-destructive scheduling discipline: do not permanently alter physical
        node allocations on self.cluster. Simulator will commit allocations upon task launch.
        """
        pass

    @abstractmethod
    def get_next_wakeup_time(self, current_time: float) -> float | None:
        """Compute earliest future simulation timestamp when scheduler requires re-evaluation."""
        pass
