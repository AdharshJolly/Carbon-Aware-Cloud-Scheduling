"""SimPy discrete-event simulation engine for carbon-aware cloud scheduling."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import simpy

from carbon_aware_scheduling.energy.carbon_calc import calculate_interval_emissions
from carbon_aware_scheduling.energy.power_model import (
    calculate_interval_energy,
    calculate_node_power,
)
from carbon_aware_scheduling.models.task import TaskStatus

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


@dataclass
class TelemetryRecord:
    """Single periodic telemetry snapshot for the simulation monitor."""

    sim_time: float
    cluster_power_watts: float
    interval_energy_kwh: float
    carbon_intensity_gco2_kwh: float
    interval_carbon_gco2: float
    active_task_count: int
    cpu_utilization: float
    memory_utilization: float

    def to_dict(self) -> dict:
        return {
            "sim_time": self.sim_time,
            "cluster_power_watts": self.cluster_power_watts,
            "interval_energy_kwh": self.interval_energy_kwh,
            "carbon_intensity_gco2_kwh": self.carbon_intensity_gco2_kwh,
            "interval_carbon_gco2": self.interval_carbon_gco2,
            "active_task_count": self.active_task_count,
            "cpu_utilization": self.cpu_utilization,
            "memory_utilization": self.memory_utilization,
        }


@dataclass
class SimulationResult:
    """Complete results from a single simulation run."""

    policy_name: str
    tasks: list
    telemetry: list
    total_energy_kwh: float = 0.0
    total_carbon_gco2: float = 0.0
    makespan_seconds: float = 0.0
    completed_tasks: int = 0
    sla_violated_tasks: int = 0
    deferred_tasks: int = 0
    metadata: dict = field(default_factory=dict)

    @property
    def sla_violation_rate(self) -> float:
        total = len(self.tasks)
        if total == 0:
            return 0.0
        return self.sla_violated_tasks / total

    @property
    def average_wait_time(self) -> float:
        started = [t for t in self.tasks if t.start_time is not None]
        if not started:
            return 0.0
        return sum(t.wait_time or 0.0 for t in started) / len(started)

    @property
    def average_deferral_count(self) -> float:
        if not self.tasks:
            return 0.0
        return sum(t.deferral_count for t in self.tasks) / len(self.tasks)


class SimulationEngine:
    """Discrete-event SimPy simulation engine for carbon-aware cloud scheduling.

    Policy-independent: the scheduler is injected at construction time.
    All energy and carbon accounting is performed by the engine.
    Simulation time unit: seconds.
    """

    def __init__(
        self,
        cluster,
        carbon_trace,
        scheduler,
        tasks: list,
        sim_duration_seconds: float,
        power_model: str = "linear",
        monitor_interval_seconds: float = 300.0,
        random_seed: int = 42,
    ) -> None:
        self.cluster = cluster
        self.carbon_trace = carbon_trace
        self.scheduler = scheduler
        self.tasks = list(tasks)
        self.sim_duration_seconds = float(sim_duration_seconds)
        self.power_model = power_model
        self.monitor_interval_seconds = float(monitor_interval_seconds)
        self.random_seed = random_seed
        self._telemetry: list[TelemetryRecord] = []
        self._dispatch_event = None
        self._env = None

    def _trigger_dispatch(self) -> None:
        if self._dispatch_event is not None and not self._dispatch_event.triggered:
            self._dispatch_event.succeed()

    def _task_arrival_process(self, env, task):
        yield env.timeout(max(0.0, task.arrival_time))
        task.status = TaskStatus.SUBMITTED
        self.scheduler.on_task_arrival(task, env.now)

    def _task_execution_process(self, env, task, node):
        task.status = TaskStatus.RUNNING
        task.start_time = env.now
        self.cluster.allocate(task, node)
        t_start = env.now
        yield env.timeout(task.duration)
        t_end = env.now

        task_power_w = calculate_node_power(node, model=self.power_model)
        task_energy_kwh = calculate_interval_energy(task_power_w, t_end - t_start)
        ci = self.carbon_trace.get_intensity(t_start)
        task_carbon = calculate_interval_emissions(task_energy_kwh, ci)

        task.energy_consumed_kwh = task_energy_kwh
        task.carbon_emissions_gco2 = task_carbon
        task.completion_time = env.now

        if task.completion_time > (task.deadline + 1e-9):
            task.status = TaskStatus.SLA_VIOLATED
        else:
            task.status = TaskStatus.COMPLETED

        self.cluster.release(task, node)
        self.scheduler.on_task_completion(task, env.now)

    def _dispatch_loop(self, env):
        while True:
            self._dispatch_event = env.event()
            placements = self.scheduler.schedule_queue(env.now)
            for task, node in placements:
                if task.status == TaskStatus.QUEUED:
                    task.scheduled_time = env.now
                    env.process(self._task_execution_process(env, task, node))

            next_wakeup = self.scheduler.get_next_wakeup_time(env.now)
            if next_wakeup is not None and next_wakeup > env.now:
                timeout_event = env.timeout(next_wakeup - env.now)
                yield self._dispatch_event | timeout_event
            else:
                yield self._dispatch_event | env.timeout(60.0)

    def _monitor_process(self, env):
        prev_time = env.now
        while True:
            yield env.timeout(self.monitor_interval_seconds)
            now = env.now
            interval_seconds = now - prev_time
            cluster_power_w = sum(
                calculate_node_power(n, model=self.power_model) for n in self.cluster.nodes.values()
            )
            interval_energy_kwh = calculate_interval_energy(cluster_power_w, interval_seconds)
            ci = self.carbon_trace.get_intensity(now)
            interval_carbon = calculate_interval_emissions(interval_energy_kwh, ci)
            record = TelemetryRecord(
                sim_time=now,
                cluster_power_watts=cluster_power_w,
                interval_energy_kwh=interval_energy_kwh,
                carbon_intensity_gco2_kwh=ci,
                interval_carbon_gco2=interval_carbon,
                active_task_count=self.cluster.active_task_count,
                cpu_utilization=self.cluster.cluster_cpu_utilization,
                memory_utilization=self.cluster.cluster_memory_utilization,
            )
            self._telemetry.append(record)
            prev_time = now

    def run(self) -> SimulationResult:
        """Execute the full simulation and return a SimulationResult."""
        import copy

        tasks = copy.deepcopy(self.tasks)
        env = simpy.Environment()
        self._env = env
        self._telemetry = []

        self.scheduler.bind(self.cluster, self.carbon_trace, self._trigger_dispatch)
        self.scheduler.clear_decision_records()
        self.scheduler.queue = []

        # Reset cluster state
        for node in self.cluster.nodes.values():
            node.cpu_allocated = 0.0
            node.memory_allocated = 0.0
            node.active_tasks.clear()

        for task in tasks:
            env.process(self._task_arrival_process(env, task))

        env.process(self._dispatch_loop(env))
        env.process(self._monitor_process(env))
        env.run(until=self.sim_duration_seconds)

        # Mark tasks still in queue at sim end as SLA violated
        for task in tasks:
            if task.status in (TaskStatus.SUBMITTED, TaskStatus.QUEUED):
                task.status = TaskStatus.SLA_VIOLATED
                task.completion_time = self.sim_duration_seconds

        total_energy = sum(t.energy_consumed_kwh for t in tasks)
        total_carbon = sum(t.carbon_emissions_gco2 for t in tasks)
        completed_times = [t.completion_time for t in tasks if t.completion_time is not None]
        makespan = max(completed_times) if completed_times else 0.0
        completed = sum(1 for t in tasks if t.status == TaskStatus.COMPLETED)
        violated = sum(1 for t in tasks if t.status == TaskStatus.SLA_VIOLATED)
        deferred = sum(t.deferral_count for t in tasks)

        return SimulationResult(
            policy_name=self.scheduler.name,
            tasks=tasks,
            telemetry=self._telemetry,
            total_energy_kwh=total_energy,
            total_carbon_gco2=total_carbon,
            makespan_seconds=makespan,
            completed_tasks=completed,
            sla_violated_tasks=violated,
            deferred_tasks=deferred,
            metadata={
                "random_seed": self.random_seed,
                "sim_duration_seconds": self.sim_duration_seconds,
                "power_model": self.power_model,
                "num_tasks": len(tasks),
                "num_nodes": len(self.cluster.nodes),
            },
        )
