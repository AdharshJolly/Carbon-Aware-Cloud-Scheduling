"""Cluster state model aggregating compute nodes and managing cluster-wide allocations."""

from collections.abc import Iterator
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from carbon_aware_scheduling.models.node import Node
    from carbon_aware_scheduling.models.task import Task


class Cluster:
    """Aggregates multiple compute nodes, tracking cluster-level capacity, utilization, and power draw."""

    def __init__(self, nodes: list["Node"] | dict[str, "Node"] | None = None) -> None:
        """Initialize cluster with a collection or mapping of compute nodes."""
        self.nodes: dict[str, Node] = {}
        if nodes is not None:
            if isinstance(nodes, dict):
                self.nodes = dict(nodes)
            else:
                for node in nodes:
                    self.add_node(node)

    def add_node(self, node: "Node") -> None:
        """Add a compute node to the cluster."""
        if node.id in self.nodes:
            raise ValueError(f"Node with id {node.id!r} already exists in cluster.")
        self.nodes[node.id] = node

    def get_node(self, node_id: str) -> Optional["Node"]:
        """Retrieve a node by its identifier, or None if not present."""
        return self.nodes.get(node_id)

    @property
    def total_cpu_capacity(self) -> float:
        """Sum of all constituent node vCPU capacities."""
        return sum(n.cpu_capacity for n in self.nodes.values())

    @property
    def total_memory_capacity(self) -> float:
        """Sum of all constituent node memory capacities in GB."""
        return sum(n.memory_capacity for n in self.nodes.values())

    @property
    def total_cpu_allocated(self) -> float:
        """Total vCPU cores currently allocated to active tasks across all nodes."""
        return sum(n.cpu_allocated for n in self.nodes.values())

    @property
    def total_memory_allocated(self) -> float:
        """Total memory in GB currently allocated to active tasks across all nodes."""
        return sum(n.memory_allocated for n in self.nodes.values())

    @property
    def cluster_cpu_utilization(self) -> float:
        """Cluster-wide CPU utilization fraction in range [0.0, 1.0]."""
        cap = self.total_cpu_capacity
        return min(1.0, max(0.0, self.total_cpu_allocated / cap)) if cap > 0.0 else 0.0

    @property
    def cluster_memory_utilization(self) -> float:
        """Cluster-wide memory utilization fraction in range [0.0, 1.0]."""
        cap = self.total_memory_capacity
        return min(1.0, max(0.0, self.total_memory_allocated / cap)) if cap > 0.0 else 0.0

    @property
    def current_total_power_watts(self) -> float:
        """Instantaneous aggregate power consumption in Watts across all nodes in the cluster."""
        return sum(n.current_power_watts for n in self.nodes.values())

    @property
    def active_task_count(self) -> int:
        """Total number of tasks actively executing across all cluster nodes."""
        return sum(len(n.active_tasks) for n in self.nodes.values())

    def get_candidate_nodes(self, task: "Task") -> list["Node"]:
        """Find all nodes that can accommodate the task, respecting region constraints.

        Args:
            task: Task needing allocation.

        Returns:
            List of candidate nodes with sufficient unallocated CPU/memory in an allowed region.
        """
        candidates: list[Node] = []
        for node in self.nodes.values():
            if task.region_constraints and node.region not in task.region_constraints:
                continue
            if node.can_accommodate(task):
                candidates.append(node)
        return candidates

    def allocate(self, task: "Task", node: "Node") -> None:
        """Allocate a task onto a target node belonging to this cluster.

        Raises:
            KeyError: If the target node is not registered in this cluster.
            ValueError: If the node lacks capacity or task is already active.
        """
        if node.id not in self.nodes:
            raise KeyError(f"Node {node.id} does not belong to cluster.")
        self.nodes[node.id].allocate(task)

    def release(self, task: "Task", node: "Node") -> None:
        """Release an active task from a node in this cluster.

        Raises:
            KeyError: If node is not in cluster or task is not active on node.
        """
        if node.id not in self.nodes:
            raise KeyError(f"Node {node.id} does not belong to cluster.")
        self.nodes[node.id].release(task)

    def __getitem__(self, node_id: str) -> "Node":
        return self.nodes[node_id]

    def __contains__(self, node_id: str) -> bool:
        return node_id in self.nodes

    def __len__(self) -> int:
        return len(self.nodes)

    def __iter__(self) -> Iterator["Node"]:
        return iter(self.nodes.values())
