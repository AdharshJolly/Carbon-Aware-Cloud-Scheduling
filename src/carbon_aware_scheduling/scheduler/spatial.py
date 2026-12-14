"""Spatial (multi-region) carbon-aware placement."""

from typing import TYPE_CHECKING

from carbon_aware_scheduling.scheduler.fcfs import FCFSScheduler

if TYPE_CHECKING:
    from carbon_aware_scheduling.models.node import Node
    from carbon_aware_scheduling.models.task import Task


class LowestCarbonRegionScheduler(FCFSScheduler):
    """FCFS ordering, but each task goes to the feasible region with the lowest current CI.

    Never delays a task: it only chooses *where*, subject to ``Task.region_constraints`` and
    capacity. Ties (and nodes within one region) are broken by node id. Without per-region
    traces it behaves exactly like FCFS.
    """

    def __init__(self, name: str = "lowest_carbon_region") -> None:
        super().__init__(name=name)
        self._now: float = 0.0

    def schedule_queue(self, current_time: float) -> list[tuple["Task", "Node"]]:
        self._now = float(current_time)
        return super().schedule_queue(current_time)

    def _choose_node(self, candidates: list["Node"]) -> "Node":
        traces = self.region_traces
        if not traces:
            return super()._choose_node(candidates)

        def key(node: "Node") -> tuple[float, str]:
            trace = traces.get(node.region, self.carbon_trace)
            ci = trace.get_intensity(self._now) if trace is not None else 0.0
            return (ci, node.id)

        return min(candidates, key=key)
