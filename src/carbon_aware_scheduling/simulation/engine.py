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


@dataclass(frozen=True)
class PowerManagement:
    """Optional node sleep policy (policy-independent; applies to every scheduler).

    A node with no running tasks for ``idle_timeout_seconds`` goes to sleep and draws
    ``p_sleep_watts``. Placing a task on a sleeping node wakes it: the node draws idle power
    and the task starts ``wake_seconds`` later. All three values are modelling assumptions.
    """

    idle_timeout_seconds: float = 600.0
    wake_seconds: float = 120.0
    p_sleep_watts: float = 10.0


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
    wake_count: int = 0
    # Accounting breakdown: total = idle + dynamic (cluster-wide, whole sim window).
    idle_energy_kwh: float = 0.0
    dynamic_energy_kwh: float = 0.0
    idle_carbon_gco2: float = 0.0
    dynamic_carbon_gco2: float = 0.0
    # Per-region totals (idle + dynamic); single-region runs have one entry.
    carbon_by_region: dict = field(default_factory=dict)
    energy_by_region: dict = field(default_factory=dict)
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
        forecaster=None,
        power_management: PowerManagement | None = None,
        region_traces: dict | None = None,
    ) -> None:
        self.cluster = cluster
        self.carbon_trace = carbon_trace
        self.scheduler = scheduler
        self.tasks = list(tasks)
        self.sim_duration_seconds = float(sim_duration_seconds)
        self.power_model = power_model
        self.monitor_interval_seconds = float(monitor_interval_seconds)
        self.random_seed = random_seed
        self.forecaster = forecaster
        self.power_management = power_management
        # Optional per-region carbon traces keyed by Node.region. Nodes in a region without an
        # entry fall back to ``carbon_trace``.
        self.region_traces = dict(region_traces) if region_traces else {}
        self._telemetry: list[TelemetryRecord] = []
        self._dispatch_event = None
        self._env = None
        self._reset_accounting()

    def _reset_accounting(self) -> None:
        self._last_t = 0.0
        self._idle_kwh = 0.0
        self._dyn_kwh = 0.0
        self._idle_g = 0.0
        self._dyn_g = 0.0
        self._asleep: set[str] = set()
        self._idle_epoch: dict[str, int] = {}
        self._wake_count = 0
        self._region_g: dict[str, float] = {}
        self._region_kwh: dict[str, float] = {}

    def _trace_for(self, node):
        return self.region_traces.get(node.region, self.carbon_trace)

    def _all_traces(self) -> list:
        return [self.carbon_trace, *self.region_traces.values()]

    def _next_change(self, t: float) -> float | None:
        changes = [c for tr in self._all_traces() if (c := tr.get_next_change_time(t)) is not None]
        return min(changes) if changes else None

    def _mean_ci(self, t: float) -> float:
        traces = list(self.region_traces.values()) or [self.carbon_trace]
        return sum(tr.get_intensity(t) for tr in traces) / len(traces)

    def _node_floor_watts(self, node) -> float:
        """Power a node draws with no load: idle when awake, sleep power when asleep."""
        if node.id in self._asleep and self.power_management is not None:
            return self.power_management.p_sleep_watts
        return node.p_idle

    def _node_power(self, node) -> float:
        if node.id in self._asleep:
            return self._node_floor_watts(node)
        return calculate_node_power(node, model=self.power_model)

    def _sleep_watcher(self, env, node):
        """Put ``node`` to sleep after the idle timeout unless it was used meanwhile."""
        epoch = self._idle_epoch.get(node.id, 0)
        yield env.timeout(self.power_management.idle_timeout_seconds)
        if self._idle_epoch.get(node.id, 0) == epoch and not node.active_tasks:
            self._accrue(env.now)
            self._asleep.add(node.id)

    def _accrue(self, now: float) -> None:
        """Integrate energy and carbon from the last accounting time up to ``now``.

        Cluster state is constant between events, so power is constant within each
        segment; segments are additionally split at every carbon-intensity change so
        emissions use the intensity actually in force. Idle power is charged to the
        cluster; dynamic power is attributed to running tasks by vCPU share of their node.
        """
        t = self._last_t
        while t < now - 1e-12:
            nxt = self._next_change(t)
            seg_end = now if nxt is None else min(now, nxt)
            dt = seg_end - t
            for node in self.cluster.nodes.values():
                ci = self._trace_for(node).get_intensity(t)
                floor = self._node_floor_watts(node)
                e_idle = calculate_interval_energy(floor, dt)
                e_dyn = calculate_interval_energy(max(0.0, self._node_power(node) - floor), dt)
                self._idle_kwh += e_idle
                self._dyn_kwh += e_dyn
                g_idle = calculate_interval_emissions(e_idle, ci)
                g_dyn = calculate_interval_emissions(e_dyn, ci)
                self._idle_g += g_idle
                self._dyn_g += g_dyn
                reg = node.region
                self._region_g[reg] = self._region_g.get(reg, 0.0) + g_idle + g_dyn
                self._region_kwh[reg] = self._region_kwh.get(reg, 0.0) + e_idle + e_dyn
                if e_dyn > 0.0 and node.cpu_allocated > 0.0:
                    for task in node.active_tasks.values():
                        share = e_dyn * task.cpu_request / node.cpu_allocated
                        task.energy_consumed_kwh += share
                        task.carbon_emissions_gco2 += calculate_interval_emissions(share, ci)
            t = seg_end
        self._last_t = max(self._last_t, now)

    def _trigger_dispatch(self) -> None:
        if self._dispatch_event is not None and not self._dispatch_event.triggered:
            self._dispatch_event.succeed()

    def _task_arrival_process(self, env, task):
        yield env.timeout(max(0.0, task.arrival_time))
        task.status = TaskStatus.SUBMITTED
        self.scheduler.on_task_arrival(task, env.now)

    def _task_execution_process(self, env, task, node):
        self._accrue(env.now)
        wake_delay = 0.0
        if node.id in self._asleep:
            self._asleep.discard(node.id)
            self._wake_count += 1
            wake_delay = self.power_management.wake_seconds
        self._idle_epoch[node.id] = self._idle_epoch.get(node.id, 0) + 1
        self.cluster.allocate(task, node)
        if wake_delay > 0.0:
            yield env.timeout(wake_delay)
            self._accrue(env.now)
        task.status = TaskStatus.RUNNING
        task.start_time = env.now
        yield env.timeout(task.duration)
        self._accrue(env.now)
        task.completion_time = env.now

        if task.completion_time > (task.deadline + 1e-9):
            task.status = TaskStatus.SLA_VIOLATED
        else:
            task.status = TaskStatus.COMPLETED

        self.cluster.release(task, node)
        if self.power_management is not None and not node.active_tasks:
            env.process(self._sleep_watcher(env, node))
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

    def _record_telemetry(self, now: float, prev_kwh: float, prev_g: float) -> None:
        total_kwh = self._idle_kwh + self._dyn_kwh
        total_g = self._idle_g + self._dyn_g
        self._telemetry.append(
            TelemetryRecord(
                sim_time=now,
                cluster_power_watts=sum(self._node_power(n) for n in self.cluster.nodes.values()),
                interval_energy_kwh=total_kwh - prev_kwh,
                carbon_intensity_gco2_kwh=self._mean_ci(now),
                interval_carbon_gco2=total_g - prev_g,
                active_task_count=self.cluster.active_task_count,
                cpu_utilization=self.cluster.cluster_cpu_utilization,
                memory_utilization=self.cluster.cluster_memory_utilization,
            )
        )

    def _monitor_process(self, env):
        while True:
            prev_kwh = self._idle_kwh + self._dyn_kwh
            prev_g = self._idle_g + self._dyn_g
            yield env.timeout(self.monitor_interval_seconds)
            self._accrue(env.now)
            self._record_telemetry(env.now, prev_kwh, prev_g)

    def run(self) -> SimulationResult:
        """Execute the full simulation and return a SimulationResult."""
        import copy

        tasks = copy.deepcopy(self.tasks)
        env = simpy.Environment()
        self._env = env
        self._telemetry = []
        self._reset_accounting()

        view = self.carbon_trace
        if self.forecaster is not None:
            from carbon_aware_scheduling.models.forecast import ForecastView

            view = ForecastView(self.carbon_trace, self.forecaster)
        self.scheduler.bind(self.cluster, view, self._trigger_dispatch)
        self.scheduler.region_traces = self.region_traces or None
        pm = self.power_management
        self.scheduler.asleep_nodes = self._asleep if pm is not None else None
        self.scheduler.wake_seconds = pm.wake_seconds if pm is not None else 0.0
        self.scheduler.clear_decision_records()
        self.scheduler.queue = []

        # Reset cluster state
        for node in self.cluster.nodes.values():
            node.cpu_allocated = 0.0
            node.memory_allocated = 0.0
            node.active_tasks.clear()

        for task in tasks:
            env.process(self._task_arrival_process(env, task))

        if self.power_management is not None:
            for node in self.cluster.nodes.values():
                env.process(self._sleep_watcher(env, node))
        env.process(self._dispatch_loop(env))
        env.process(self._monitor_process(env))
        env.run(until=self.sim_duration_seconds)

        # Close the accounting window at the end of the simulation horizon.
        prev_kwh = sum(r.interval_energy_kwh for r in self._telemetry)
        prev_g = sum(r.interval_carbon_gco2 for r in self._telemetry)
        self._accrue(self.sim_duration_seconds)
        if self._last_t - (self._telemetry[-1].sim_time if self._telemetry else 0.0) > 1e-9:
            self._record_telemetry(self.sim_duration_seconds, prev_kwh, prev_g)

        # Mark tasks still in queue at sim end as SLA violated
        for task in tasks:
            if task.status in (TaskStatus.SUBMITTED, TaskStatus.QUEUED):
                task.status = TaskStatus.SLA_VIOLATED
                task.completion_time = self.sim_duration_seconds

        total_energy = self._idle_kwh + self._dyn_kwh
        total_carbon = self._idle_g + self._dyn_g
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
            wake_count=self._wake_count,
            idle_energy_kwh=self._idle_kwh,
            dynamic_energy_kwh=self._dyn_kwh,
            idle_carbon_gco2=self._idle_g,
            dynamic_carbon_gco2=self._dyn_g,
            carbon_by_region=dict(self._region_g),
            energy_by_region=dict(self._region_kwh),
            metadata={
                "random_seed": self.random_seed,
                "sim_duration_seconds": self.sim_duration_seconds,
                "power_model": self.power_model,
                "num_tasks": len(tasks),
                "num_nodes": len(self.cluster.nodes),
            },
        )
