"""Carbon-agnostic First-Come, First-Served (FCFS) baseline scheduler."""

from typing import TYPE_CHECKING

from carbon_aware_scheduling.scheduler.base import (
    BaseScheduler,
    DecisionType,
    SchedulingDecision,
)

if TYPE_CHECKING:
    from carbon_aware_scheduling.models.node import Node
    from carbon_aware_scheduling.models.task import Task


class FCFSScheduler(BaseScheduler):
    """Carbon-agnostic baseline scheduler dispatching tasks in priority and arrival order."""

    def __init__(self, name: str = "fcfs") -> None:
        super().__init__(name=name)

    def schedule_queue(self, current_time: float) -> list[tuple["Task", "Node"]]:
        """Evaluate pending tasks in deterministic FIFO order and return node placements.

        Sorting discipline:
        - Priority descending (-task.priority): higher priority executes first.
        - Arrival time ascending (task.arrival_time): strict FIFO among equal priority.
        - Task ID ascending (task.id): deterministic tie-breaker.

        Resource discipline:
        - Non-destructive queue scheduling via virtual reservations.
        - Work-conserving greedy placement on candidate nodes.
        """
        current_time = float(current_time)
        if self.cluster is None:
            return []

        # Deterministic sorting
        self.queue.sort(key=lambda t: (-t.priority, t.arrival_time, t.id))

        placements: list[tuple[Task, Node]] = []
        remaining_queue: list[Task] = []
        virtual_allocations: dict[str, tuple[float, float]] = {}

        current_ci = self.carbon_trace.get_intensity(current_time) if self.carbon_trace else 0.0

        for task in self.queue:
            rem_slack = task.remaining_slack(current_time)
            node = self.select_node(task, virtual_allocations=virtual_allocations)

            if node is not None:
                # Update virtual reservations
                v_cpu, v_mem = virtual_allocations.get(node.id, (0.0, 0.0))
                virtual_allocations[node.id] = (
                    v_cpu + task.cpu_request,
                    v_mem + task.memory_request,
                )

                task.scheduled_time = current_time
                task.assigned_node_id = node.id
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
                        remaining_slack=rem_slack,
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
                        remaining_slack=rem_slack,
                        selected_execution_time=None,
                        deferral_duration=0.0,
                        reason="Insufficient cluster capacity",
                    )
                )

        self.queue = remaining_queue
        return placements

    def get_next_wakeup_time(self, current_time: float) -> float | None:
        """FCFS is purely reactive to arrival and completion events. Returns None."""
        return None
