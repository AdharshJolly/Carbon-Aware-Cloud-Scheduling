"""Carbon-aware threshold scheduler with lookahead forecast evaluation and deadline protection."""

from typing import TYPE_CHECKING

from carbon_aware_scheduling.scheduler.base import (
    BaseScheduler,
    DecisionType,
    SchedulingDecision,
)

if TYPE_CHECKING:
    from carbon_aware_scheduling.models.node import Node
    from carbon_aware_scheduling.models.task import Task


class ThresholdScheduler(BaseScheduler):
    """Carbon-aware scheduler with forecast-guided deferral and deadline-urgency override (FORCE_RUN)."""

    def __init__(
        self,
        carbon_intensity_limit: float = 200.0,
        urgency_slack_threshold_seconds: float = 0.0,
        max_deferral_seconds: float | None = None,
        *,
        name: str = "threshold",
        carbon_threshold: float | None = None,
        safety_margin_seconds: float | None = None,
        forecast_horizon_seconds: float | None = None,
        wake_aware: bool = False,
    ) -> None:
        super().__init__(name=name)

        if carbon_threshold is not None:
            carbon_intensity_limit = carbon_threshold
        if safety_margin_seconds is not None:
            urgency_slack_threshold_seconds = safety_margin_seconds
        if forecast_horizon_seconds is not None and max_deferral_seconds is None:
            max_deferral_seconds = forecast_horizon_seconds

        self.carbon_intensity_limit: float = float(carbon_intensity_limit)
        self.urgency_slack_threshold_seconds: float = float(urgency_slack_threshold_seconds)
        self.max_deferral_seconds: float | None = (
            float(max_deferral_seconds) if max_deferral_seconds is not None else None
        )
        self._target_wakeups: dict[str, float] = {}
        # Wake-aware: prefer awake nodes and reserve the wake delay inside the urgency margin.
        self.wake_aware: bool = bool(wake_aware)

    @property
    def urgency_margin_seconds(self) -> float:
        """Slack at/below which a task is force-run (urgency threshold plus wake delay).

        When ``wake_aware`` is set, a task that might land on a sleeping node needs an extra
        ``wake_seconds`` of slack, otherwise the wake delay alone can cause an SLA violation.
        """
        margin = self.urgency_slack_threshold_seconds
        if self.wake_aware:
            margin += self.wake_seconds
        return margin

    def _choose_node(self, candidates: list["Node"]) -> "Node":
        """First-fit by id; when wake-aware, prefer nodes that are already awake."""
        if self.wake_aware and self.asleep_nodes:
            awake = [n for n in candidates if n.id not in self.asleep_nodes]
            if awake:
                candidates = awake
        return super()._choose_node(candidates)

    @property
    def carbon_threshold(self) -> float:
        """Compatibility alias for carbon_intensity_limit."""
        return self.carbon_intensity_limit

    @property
    def safety_margin_seconds(self) -> float:
        """Compatibility alias for urgency_slack_threshold_seconds."""
        return self.urgency_slack_threshold_seconds

    def _find_lower_ci_slot(
        self, task: "Task", current_time: float, current_ci: float
    ) -> tuple[bool, float, float]:
        """Search carbon forecast within task slack for a strictly lower-CI execution window.

        Args:
            task: Task under evaluation.
            current_time: Current simulation timestamp.
            current_ci: Current carbon intensity at current_time.

        Returns:
            Tuple of (has_lower_slot, target_time, target_ci).
        """
        if self.carbon_trace is None:
            return False, current_time, current_ci

        rem_slack = task.remaining_slack(current_time)
        horizon = rem_slack - (self.wake_seconds if self.wake_aware else 0.0)
        if self.max_deferral_seconds is not None:
            horizon = min(horizon, self.max_deferral_seconds)

        if horizon <= 1e-6:
            return False, current_time, current_ci

        forecast = self.carbon_trace.get_forecast(current_time, horizon_seconds=horizon)

        # Filter for future candidate slots strictly cleaner than current_ci within feasible window
        lower_slots = [
            (t, ci)
            for (t, ci) in forecast
            if t > (current_time + 1e-6)
            and t <= (current_time + horizon + 1e-6)
            and ci < (current_ci - 1e-6)
        ]

        if not lower_slots:
            return False, current_time, current_ci

        # Pick slot with lowest carbon intensity; break ties by earliest start time
        best_slot = min(lower_slots, key=lambda x: (x[1], x[0]))
        target_time = max(current_time, float(best_slot[0]))
        target_ci = float(best_slot[1])
        return True, target_time, target_ci

    def schedule_queue(self, current_time: float) -> list[tuple["Task", "Node"]]:
        """Evaluate pending tasks and generate immediate placements or deferrals.

        Pipeline per task:
        1. Urgency Override (FORCE_RUN): remaining_slack <= urgency_slack_threshold_seconds.
        2. Delay-Intolerant bypass: not task.delay_tolerance -> immediate dispatch attempt.
        3. Clean Grid: current_ci <= carbon_intensity_limit -> immediate dispatch attempt.
        4. Dirty Grid: current_ci > carbon_intensity_limit:
           - If strictly lower CI slot exists in forecast before slack deadline -> DEFER.
           - If forecast is monotonically rising or flat -> DISPATCH immediately (avoid futile delay).
        5. Capacity exhaustion: if runnable but no candidate node fits -> WAIT_CAPACITY.
        """
        current_time = float(current_time)
        if self.cluster is None:
            return []

        # Sort queue deterministically
        def _sort_key(t: "Task") -> tuple[int, int, float, float, str]:
            is_urgent = t.remaining_slack(current_time) <= (self.urgency_margin_seconds + 1e-6)
            tier = 0 if is_urgent else (1 if not t.delay_tolerance else 2)
            return (
                tier,
                -t.priority,
                t.remaining_slack(current_time),
                t.arrival_time,
                t.id,
            )

        self.queue.sort(key=_sort_key)

        placements: list[tuple[Task, Node]] = []
        remaining_queue: list[Task] = []
        virtual_allocations: dict[str, tuple[float, float]] = {}

        current_ci = self.carbon_trace.get_intensity(current_time) if self.carbon_trace else 0.0

        for task in self.queue:
            rem_slack = task.remaining_slack(current_time)
            is_urgent = rem_slack <= (self.urgency_margin_seconds + 1e-6)

            # Pathway 1: Urgency Override (FORCE_RUN)
            if is_urgent:
                node = self.select_node(task, virtual_allocations=virtual_allocations)
                if node is not None:
                    v_cpu, v_mem = virtual_allocations.get(node.id, (0.0, 0.0))
                    virtual_allocations[node.id] = (
                        v_cpu + task.cpu_request,
                        v_mem + task.memory_request,
                    )

                    task.scheduled_time = current_time
                    task.assigned_node_id = node.id
                    placements.append((task, node))
                    self._target_wakeups.pop(task.id, None)

                    self.record_decision(
                        SchedulingDecision(
                            task_id=task.id,
                            timestamp=current_time,
                            action=DecisionType.FORCE_RUN,
                            node_id=node.id,
                            current_ci=current_ci,
                            threshold_ci=self.carbon_intensity_limit,
                            deadline=task.deadline,
                            remaining_slack=rem_slack,
                            selected_execution_time=current_time,
                            deferral_duration=0.0,
                            reason=(
                                f"FORCE_RUN: remaining slack {rem_slack:.1f}s <= urgency threshold "
                                f"{self.urgency_slack_threshold_seconds:.1f}s; deadline protection override"
                            ),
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
                            threshold_ci=self.carbon_intensity_limit,
                            deadline=task.deadline,
                            remaining_slack=rem_slack,
                            selected_execution_time=None,
                            deferral_duration=0.0,
                            reason="FORCE_RUN pending: insufficient cluster capacity",
                        )
                    )
                continue

            # Pathway 2: Non-Delay-Tolerant Interactive Tasks
            if not task.delay_tolerance:
                node = self.select_node(task, virtual_allocations=virtual_allocations)
                if node is not None:
                    v_cpu, v_mem = virtual_allocations.get(node.id, (0.0, 0.0))
                    virtual_allocations[node.id] = (
                        v_cpu + task.cpu_request,
                        v_mem + task.memory_request,
                    )

                    task.scheduled_time = current_time
                    task.assigned_node_id = node.id
                    placements.append((task, node))
                    self._target_wakeups.pop(task.id, None)

                    self.record_decision(
                        SchedulingDecision(
                            task_id=task.id,
                            timestamp=current_time,
                            action=DecisionType.DISPATCH,
                            node_id=node.id,
                            current_ci=current_ci,
                            threshold_ci=self.carbon_intensity_limit,
                            deadline=task.deadline,
                            remaining_slack=rem_slack,
                            selected_execution_time=current_time,
                            deferral_duration=0.0,
                            reason="Immediate dispatch: delay-intolerant task (delay_tolerance=False)",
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
                            threshold_ci=self.carbon_intensity_limit,
                            deadline=task.deadline,
                            remaining_slack=rem_slack,
                            selected_execution_time=None,
                            deferral_duration=0.0,
                            reason="Delay-intolerant task waiting for capacity",
                        )
                    )
                continue

            # Pathway 3: Clean Grid Interval
            if current_ci <= self.carbon_intensity_limit + 1e-6:
                node = self.select_node(task, virtual_allocations=virtual_allocations)
                if node is not None:
                    v_cpu, v_mem = virtual_allocations.get(node.id, (0.0, 0.0))
                    virtual_allocations[node.id] = (
                        v_cpu + task.cpu_request,
                        v_mem + task.memory_request,
                    )

                    task.scheduled_time = current_time
                    task.assigned_node_id = node.id
                    placements.append((task, node))
                    self._target_wakeups.pop(task.id, None)

                    self.record_decision(
                        SchedulingDecision(
                            task_id=task.id,
                            timestamp=current_time,
                            action=DecisionType.DISPATCH,
                            node_id=node.id,
                            current_ci=current_ci,
                            threshold_ci=self.carbon_intensity_limit,
                            deadline=task.deadline,
                            remaining_slack=rem_slack,
                            selected_execution_time=current_time,
                            deferral_duration=0.0,
                            reason=(
                                f"Clean grid: current CI {current_ci:.1f} <= threshold "
                                f"{self.carbon_intensity_limit:.1f}; dispatched"
                            ),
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
                            threshold_ci=self.carbon_intensity_limit,
                            deadline=task.deadline,
                            remaining_slack=rem_slack,
                            selected_execution_time=None,
                            deferral_duration=0.0,
                            reason="Clean grid, but insufficient cluster capacity",
                        )
                    )
            else:
                # Pathway 4: High Carbon -> Lookahead Forecast Search
                has_lower, target_time, target_ci = self._find_lower_ci_slot(
                    task, current_time, current_ci
                )

                if has_lower and target_time > (current_time + 1e-6):
                    # Lower-CI window exists -> DEFER
                    defer_duration = target_time - current_time
                    # Count a task once per deferral episode, not on every re-evaluation
                    # while it is already waiting for its target slot.
                    if task.id not in self._target_wakeups:
                        task.deferral_count += 1
                    remaining_queue.append(task)
                    self._target_wakeups[task.id] = target_time

                    self.record_decision(
                        SchedulingDecision(
                            task_id=task.id,
                            timestamp=current_time,
                            action=DecisionType.DEFER,
                            node_id=None,
                            current_ci=current_ci,
                            threshold_ci=self.carbon_intensity_limit,
                            deadline=task.deadline,
                            remaining_slack=rem_slack,
                            selected_execution_time=target_time,
                            deferral_duration=defer_duration,
                            reason=(
                                f"Carbon deferral: CI {current_ci:.1f} > threshold "
                                f"{self.carbon_intensity_limit:.1f}, lower CI slot {target_ci:.1f} "
                                f"at t={target_time:.1f}"
                            ),
                        )
                    )
                else:
                    # No cleaner slot exists (forecast is flat or rising) -> Dispatch immediately
                    node = self.select_node(task, virtual_allocations=virtual_allocations)
                    if node is not None:
                        v_cpu, v_mem = virtual_allocations.get(node.id, (0.0, 0.0))
                        virtual_allocations[node.id] = (
                            v_cpu + task.cpu_request,
                            v_mem + task.memory_request,
                        )

                        task.scheduled_time = current_time
                        task.assigned_node_id = node.id
                        placements.append((task, node))
                        self._target_wakeups.pop(task.id, None)

                        self.record_decision(
                            SchedulingDecision(
                                task_id=task.id,
                                timestamp=current_time,
                                action=DecisionType.DISPATCH,
                                node_id=node.id,
                                current_ci=current_ci,
                                threshold_ci=self.carbon_intensity_limit,
                                deadline=task.deadline,
                                remaining_slack=rem_slack,
                                selected_execution_time=current_time,
                                deferral_duration=0.0,
                                reason="CI > threshold but no cleaner window found in forecast; dispatched",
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
                                threshold_ci=self.carbon_intensity_limit,
                                deadline=task.deadline,
                                remaining_slack=rem_slack,
                                selected_execution_time=None,
                                deferral_duration=0.0,
                                reason="Dirty grid without lower forecast slots; waiting for capacity",
                            )
                        )

        self.queue = remaining_queue
        return placements

    def get_next_wakeup_time(self, current_time: float) -> float | None:
        """Compute earliest simulation timestamp when queue must be re-evaluated.

        Calculates minimum of:
        1. Next carbon intensity transition from carbon_trace.get_next_change_time.
        2. Earliest urgency deadline (t_force = deadline - duration - urgency_slack_threshold)
           among delay-tolerant tasks in queue.
        3. Scheduled low-carbon target execution times for deferred tasks.
        """
        if not self.queue:
            return None

        current_time = float(current_time)
        wakeups: list[float] = []

        # 1. Next discrete carbon intensity signal update
        if self.carbon_trace is not None:
            next_ci_change = self.carbon_trace.get_next_change_time(current_time)
            if (
                next_ci_change is not None
                and next_ci_change > (current_time + 1e-6)
                and any(t.delay_tolerance for t in self.queue)
            ):
                wakeups.append(next_ci_change)

        # 2. Urgency deadlines for all queued delay-tolerant tasks
        for task in self.queue:
            if task.delay_tolerance:
                t_force = task.deadline - task.duration - self.urgency_margin_seconds
                if t_force > (current_time + 1e-6):
                    wakeups.append(t_force)

        # 3. Scheduled low-carbon target execution times
        for task in self.queue:
            target_time = self._target_wakeups.get(task.id)
            if target_time is not None and target_time > (current_time + 1e-6):
                wakeups.append(target_time)

        if not wakeups:
            return None

        return min(wakeups)
