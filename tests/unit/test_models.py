"""Unit tests for core domain models: Task, Node, Cluster, and CarbonTrace."""

import pytest

from carbon_aware_scheduling.models import (
    CarbonTrace,
    Cluster,
    Node,
    Task,
    TaskStatus,
)


@pytest.mark.unit
class TestTaskModel:
    """Test suite covering Task creation, validation, lifecycle, and slack/SLA calculations."""

    def test_valid_task_creation(self):
        """Verify standard task instantiation with default and explicit parameters."""
        task = Task(
            id="task-001",
            arrival_time=100.0,
            duration=600.0,
            cpu_request=2.0,
            memory_request=4.0,
            deadline=1000.0,
            delay_tolerance=True,
            priority=5,
            region_constraints=["GB"],
        )
        assert task.id == "task-001"
        assert task.arrival_time == 100.0
        assert task.duration == 600.0
        assert task.cpu_request == 2.0
        assert task.memory_request == 4.0
        assert task.deadline == 1000.0
        assert task.delay_tolerance is True
        assert task.priority == 5
        assert task.region_constraints == ["GB"]
        assert task.status == TaskStatus.SUBMITTED
        assert task.scheduled_time is None
        assert task.start_time is None
        assert task.completion_time is None
        assert task.assigned_node_id is None
        assert task.deferral_count == 0
        assert task.energy_consumed_kwh == 0.0
        assert task.carbon_emissions_gco2 == 0.0

    def test_task_slack_calculations(self):
        """Verify initial_slack and remaining_slack calculation under varying simulation times."""
        # Arrival at t=100, duration=300, deadline=600 -> initial slack is 600 - (100 + 300) = 200
        task = Task(
            id="task-slack",
            arrival_time=100.0,
            duration=300.0,
            cpu_request=1.0,
            memory_request=2.0,
            deadline=600.0,
        )
        assert task.initial_slack == 200.0

        # At arrival time (t=100), remaining slack equals initial slack
        assert task.remaining_slack(100.0) == 200.0

        # At t=200, remaining slack decreases to 100
        assert task.remaining_slack(200.0) == 100.0

        # At t=300, remaining slack is 0 (must run immediately to meet deadline 600)
        assert task.remaining_slack(300.0) == 0.0

        # At t=350, remaining slack is negative (-50), indicating SLA breach risk
        assert task.remaining_slack(350.0) == -50.0

    def test_task_wait_time(self):
        """Verify queue waiting time calculation before and after execution start."""
        task = Task(
            id="task-wait",
            arrival_time=50.0,
            duration=100.0,
            cpu_request=1.0,
            memory_request=1.0,
            deadline=200.0,
        )
        # Not yet started
        assert task.wait_time is None

        # Started at t=75.0 -> wait time is 25.0
        task.start_time = 75.0
        assert task.wait_time == 25.0

        # Started immediately at arrival t=50.0 -> wait time is 0.0
        task.start_time = 50.0
        assert task.wait_time == 0.0

    def test_task_sla_breach_detection(self):
        """Verify is_sla_breached property across completion times and status flags."""
        task = Task(
            id="task-sla",
            arrival_time=0.0,
            duration=100.0,
            cpu_request=1.0,
            memory_request=1.0,
            deadline=200.0,
        )
        # In progress or submitted -> not breached
        assert task.is_sla_breached is False

        # Completed within deadline (t=180 <= 200) -> not breached
        task.completion_time = 180.0
        task.status = TaskStatus.COMPLETED
        assert task.is_sla_breached is False

        # Completed exactly at deadline (t=200 <= 200) -> not breached
        task.completion_time = 200.0
        assert task.is_sla_breached is False

        # Completed past deadline (t=205 > 200) -> breached
        task.completion_time = 205.0
        assert task.is_sla_breached is True

        # Explicitly flagged SLA_VIOLATED even without completion time
        task_dropped = Task(
            id="task-dropped",
            arrival_time=0.0,
            duration=100.0,
            cpu_request=1.0,
            memory_request=1.0,
            deadline=200.0,
            status=TaskStatus.SLA_VIOLATED,
        )
        assert task_dropped.is_sla_breached is True

    @pytest.mark.parametrize(
        ("kwargs", "expected_err_pattern"),
        [
            (
                {
                    "id": "",
                    "arrival_time": 0.0,
                    "duration": 10.0,
                    "cpu_request": 1.0,
                    "memory_request": 1.0,
                    "deadline": 20.0,
                },
                "id must be a non-empty string",
            ),
            (
                {
                    "id": "t1",
                    "arrival_time": -1.0,
                    "duration": 10.0,
                    "cpu_request": 1.0,
                    "memory_request": 1.0,
                    "deadline": 20.0,
                },
                "arrival_time must be non-negative",
            ),
            (
                {
                    "id": "t2",
                    "arrival_time": 0.0,
                    "duration": 0.0,
                    "cpu_request": 1.0,
                    "memory_request": 1.0,
                    "deadline": 20.0,
                },
                "duration must be strictly positive",
            ),
            (
                {
                    "id": "t3",
                    "arrival_time": 0.0,
                    "duration": -5.0,
                    "cpu_request": 1.0,
                    "memory_request": 1.0,
                    "deadline": 20.0,
                },
                "duration must be strictly positive",
            ),
            (
                {
                    "id": "t4",
                    "arrival_time": 0.0,
                    "duration": 10.0,
                    "cpu_request": 0.0,
                    "memory_request": 1.0,
                    "deadline": 20.0,
                },
                "cpu_request must be strictly positive",
            ),
            (
                {
                    "id": "t5",
                    "arrival_time": 0.0,
                    "duration": 10.0,
                    "cpu_request": 1.0,
                    "memory_request": 0.0,
                    "deadline": 20.0,
                },
                "memory_request must be strictly positive",
            ),
            (
                {
                    "id": "t6",
                    "arrival_time": 10.0,
                    "duration": 20.0,
                    "cpu_request": 1.0,
                    "memory_request": 1.0,
                    "deadline": 25.0,
                },
                "deadline .* must be >= arrival_time",
            ),
        ],
    )
    def test_task_validation_rejections(self, kwargs, expected_err_pattern):
        """Verify that invalid task input configurations raise descriptive ValueError."""
        with pytest.raises(ValueError, match=expected_err_pattern):
            Task(**kwargs)


@pytest.mark.unit
class TestNodeModel:
    """Test suite covering Node capacity, allocation lifecycle, and linear power curve math."""

    def test_node_creation_and_defaults(self):
        """Verify node attributes and initial utilization values."""
        node = Node(
            id="node-01",
            cpu_capacity=16.0,
            memory_capacity=64.0,
            p_idle=100.0,
            p_max=250.0,
            region="GB",
        )
        assert node.id == "node-01"
        assert node.cpu_capacity == 16.0
        assert node.memory_capacity == 64.0
        assert node.p_idle == 100.0
        assert node.p_max == 250.0
        assert node.region == "GB"
        assert node.cpu_allocated == 0.0
        assert node.memory_allocated == 0.0
        assert node.available_cpu == 16.0
        assert node.available_memory == 64.0
        assert node.cpu_utilization == 0.0
        assert node.memory_utilization == 0.0
        assert node.active_tasks == {}

    def test_node_power_curve_math(self):
        """Verify exact linear power curve calculation at 0%, 50%, and 100% CPU utilization.

        Formula: P(u) = P_idle + (P_max - P_idle) * u_cpu
        Given: P_idle = 100.0 W, P_max = 250.0 W:
        - 0%   -> 100.0 W
        - 50%  -> 100.0 + 150.0 * 0.5 = 175.0 W
        - 100% -> 100.0 + 150.0 * 1.0 = 250.0 W
        """
        node = Node(
            id="power-node",
            cpu_capacity=8.0,
            memory_capacity=32.0,
            p_idle=100.0,
            p_max=250.0,
        )
        # 0% utilization
        assert pytest.approx(node.current_power_watts) == 100.0

        # 50% CPU allocation (4 out of 8 cores)
        task_half = Task(
            id="t-half",
            arrival_time=0.0,
            duration=100.0,
            cpu_request=4.0,
            memory_request=16.0,
            deadline=200.0,
        )
        node.allocate(task_half)
        assert pytest.approx(node.cpu_utilization) == 0.5
        assert pytest.approx(node.current_power_watts) == 175.0

        # 100% CPU allocation (remaining 4 cores)
        task_full = Task(
            id="t-full",
            arrival_time=0.0,
            duration=100.0,
            cpu_request=4.0,
            memory_request=16.0,
            deadline=200.0,
        )
        node.allocate(task_full)
        assert pytest.approx(node.cpu_utilization) == 1.0
        assert pytest.approx(node.current_power_watts) == 250.0

    def test_node_can_accommodate(self):
        """Verify boundary accommodation checks for CPU, memory, and combinations."""
        node = Node(
            id="node-test",
            cpu_capacity=4.0,
            memory_capacity=16.0,
            p_idle=80.0,
            p_max=200.0,
        )
        fits_task = Task("fit", 0.0, 10.0, 4.0, 16.0, 20.0)
        cpu_overflow = Task("cpu-over", 0.0, 10.0, 4.1, 8.0, 20.0)
        mem_overflow = Task("mem-over", 0.0, 10.0, 2.0, 16.1, 20.0)

        assert node.can_accommodate(fits_task) is True
        assert node.can_accommodate(cpu_overflow) is False
        assert node.can_accommodate(mem_overflow) is False

    def test_node_allocation_and_release_lifecycle(self):
        """Verify allocation tracking, duplicate rejection, and proper release cleanup."""
        node = Node(
            id="node-lifecycle",
            cpu_capacity=8.0,
            memory_capacity=16.0,
            p_idle=100.0,
            p_max=200.0,
        )
        task1 = Task("t1", 0.0, 50.0, 2.0, 4.0, 100.0)
        task2 = Task("t2", 0.0, 50.0, 4.0, 8.0, 100.0)

        node.allocate(task1)
        assert node.cpu_allocated == 2.0
        assert node.memory_allocated == 4.0
        assert "t1" in node.active_tasks
        assert task1.assigned_node_id == "node-lifecycle"

        node.allocate(task2)
        assert node.cpu_allocated == 6.0
        assert node.memory_allocated == 12.0
        assert len(node.active_tasks) == 2

        # Duplicate allocation rejection
        with pytest.raises(ValueError, match="already allocated"):
            node.allocate(task1)

        # Release task1
        node.release(task1)
        assert node.cpu_allocated == 4.0
        assert node.memory_allocated == 8.0
        assert "t1" not in node.active_tasks
        assert len(node.active_tasks) == 1

        # Releasing an unallocated task raises KeyError
        with pytest.raises(KeyError, match="not active"):
            node.release(task1)

        # Release task2 -> back to 0
        node.release(task2)
        assert node.cpu_allocated == 0.0
        assert node.memory_allocated == 0.0
        assert len(node.active_tasks) == 0

    def test_node_insufficient_capacity_rejection(self):
        """Verify that allocate raises ValueError when capacity is exceeded."""
        node = Node(
            id="node-small", cpu_capacity=2.0, memory_capacity=4.0, p_idle=50.0, p_max=100.0
        )
        oversized = Task("too-big", 0.0, 10.0, 4.0, 8.0, 20.0)
        with pytest.raises(ValueError, match="insufficient capacity"):
            node.allocate(oversized)

    @pytest.mark.parametrize(
        ("kwargs", "expected_err"),
        [
            (
                {
                    "id": "",
                    "cpu_capacity": 4.0,
                    "memory_capacity": 8.0,
                    "p_idle": 50.0,
                    "p_max": 100.0,
                },
                "non-empty string",
            ),
            (
                {
                    "id": "n1",
                    "cpu_capacity": 0.0,
                    "memory_capacity": 8.0,
                    "p_idle": 50.0,
                    "p_max": 100.0,
                },
                "cpu_capacity must be strictly positive",
            ),
            (
                {
                    "id": "n2",
                    "cpu_capacity": 4.0,
                    "memory_capacity": 0.0,
                    "p_idle": 50.0,
                    "p_max": 100.0,
                },
                "memory_capacity must be strictly positive",
            ),
            (
                {
                    "id": "n3",
                    "cpu_capacity": 4.0,
                    "memory_capacity": 8.0,
                    "p_idle": -1.0,
                    "p_max": 100.0,
                },
                "p_idle must be non-negative",
            ),
            (
                {
                    "id": "n4",
                    "cpu_capacity": 4.0,
                    "memory_capacity": 8.0,
                    "p_idle": 150.0,
                    "p_max": 100.0,
                },
                "p_max .* must be >= p_idle",
            ),
        ],
    )
    def test_node_validation_rejections(self, kwargs, expected_err):
        """Verify validation errors upon invalid physical node specifications."""
        with pytest.raises(ValueError, match=expected_err):
            Node(**kwargs)


@pytest.mark.unit
class TestClusterModel:
    """Test suite covering Cluster aggregation, multi-node candidate filtering, and routing."""

    @pytest.fixture
    def sample_nodes(self):
        """Create a diverse 3-node cluster for testing."""
        return [
            Node(
                "node-gb-1",
                cpu_capacity=8.0,
                memory_capacity=32.0,
                p_idle=100.0,
                p_max=200.0,
                region="GB",
            ),
            Node(
                "node-gb-2",
                cpu_capacity=16.0,
                memory_capacity=64.0,
                p_idle=150.0,
                p_max=300.0,
                region="GB",
            ),
            Node(
                "node-de-1",
                cpu_capacity=8.0,
                memory_capacity=32.0,
                p_idle=100.0,
                p_max=200.0,
                region="DE",
            ),
        ]

    def test_cluster_aggregation_properties(self, sample_nodes):
        """Verify cluster aggregate capacity, utilization, and power calculations."""
        cluster = Cluster(sample_nodes)
        assert len(cluster) == 3
        assert cluster.total_cpu_capacity == 32.0  # 8 + 16 + 8
        assert cluster.total_memory_capacity == 128.0  # 32 + 64 + 32
        assert cluster.total_cpu_allocated == 0.0
        assert cluster.total_memory_allocated == 0.0
        assert cluster.cluster_cpu_utilization == 0.0
        assert cluster.cluster_memory_utilization == 0.0
        assert cluster.current_total_power_watts == 350.0  # 100 + 150 + 100
        assert cluster.active_task_count == 0

    def test_candidate_filtering_and_region_constraints(self, sample_nodes):
        """Verify get_candidate_nodes respects region constraints and capacity."""
        cluster = Cluster(sample_nodes)

        # Task requiring region GB and 12 CPU -> only node-gb-2 can accommodate
        task_large_gb = Task("t-gb-large", 0.0, 100.0, 12.0, 16.0, 200.0, region_constraints=["GB"])
        candidates = cluster.get_candidate_nodes(task_large_gb)
        assert len(candidates) == 1
        assert candidates[0].id == "node-gb-2"

        # Task requiring region DE -> only node-de-1
        task_de = Task("t-de", 0.0, 100.0, 4.0, 8.0, 200.0, region_constraints=["DE"])
        candidates_de = cluster.get_candidate_nodes(task_de)
        assert len(candidates_de) == 1
        assert candidates_de[0].id == "node-de-1"

        # Task with no region constraint (empty list) -> any node that fits
        task_any = Task("t-any", 0.0, 100.0, 4.0, 8.0, 200.0, region_constraints=[])
        candidates_any = cluster.get_candidate_nodes(task_any)
        assert len(candidates_any) == 3

    def test_cluster_allocation_and_release(self, sample_nodes):
        """Verify cluster-level allocate and release dispatching."""
        cluster = Cluster(sample_nodes)
        target_node = cluster["node-gb-1"]
        task = Task("t-clust", 0.0, 50.0, 4.0, 16.0, 100.0)

        cluster.allocate(task, target_node)
        assert cluster.total_cpu_allocated == 4.0
        assert cluster.total_memory_allocated == 16.0
        assert cluster.active_task_count == 1
        assert pytest.approx(cluster.cluster_cpu_utilization) == 4.0 / 32.0

        # Power on node-gb-1: 100 + 100 * (4/8) = 150W
        # Total cluster power: 150 + 150 + 100 = 400W
        assert pytest.approx(cluster.current_total_power_watts) == 400.0

        cluster.release(task, target_node)
        assert cluster.total_cpu_allocated == 0.0
        assert cluster.active_task_count == 0
        assert pytest.approx(cluster.current_total_power_watts) == 350.0

    def test_cluster_duplicate_node_rejection(self, sample_nodes):
        """Verify adding duplicate node raises ValueError."""
        cluster = Cluster(sample_nodes)
        dup_node = Node("node-gb-1", 4.0, 8.0, 50.0, 100.0)
        with pytest.raises(ValueError, match="already exists"):
            cluster.add_node(dup_node)

    def test_cluster_unknown_node_operations(self, sample_nodes):
        """Verify allocate/release on unmanaged node raises KeyError."""
        cluster = Cluster(sample_nodes)
        alien_node = Node("alien-node", 4.0, 8.0, 50.0, 100.0)
        task = Task("t-alien", 0.0, 10.0, 1.0, 1.0, 20.0)

        with pytest.raises(KeyError, match="does not belong to cluster"):
            cluster.allocate(task, alien_node)

        with pytest.raises(KeyError, match="does not belong to cluster"):
            cluster.release(task, alien_node)

    def test_cluster_dict_initialization_and_helpers(self, sample_nodes):
        """Verify cluster initialization with dictionary and mapping helper methods."""
        node_map = {n.id: n for n in sample_nodes}
        cluster = Cluster(nodes=node_map)
        assert len(cluster) == 3
        assert cluster.get_node("node-gb-1") is not None
        assert cluster.get_node("non-existent") is None
        assert "node-gb-1" in cluster
        assert "non-existent" not in cluster
        assert len(list(cluster)) == 3

    def test_empty_cluster_defaults(self):
        """Verify behavior of an empty cluster with zero nodes."""
        empty_cluster = Cluster()
        assert len(empty_cluster) == 0
        assert empty_cluster.total_cpu_capacity == 0.0
        assert empty_cluster.total_memory_capacity == 0.0
        assert empty_cluster.cluster_cpu_utilization == 0.0
        assert empty_cluster.cluster_memory_utilization == 0.0
        assert empty_cluster.current_total_power_watts == 0.0
        assert empty_cluster.active_task_count == 0


@pytest.mark.unit
class TestCarbonTraceModel:
    """Test suite covering CarbonTrace step-lookup, forecast horizons, and next change detection."""

    @pytest.fixture
    def sample_trace(self):
        """Create a 4-step carbon trace with 1800s (30m) intervals."""
        timestamps = [0.0, 1800.0, 3600.0, 5400.0]
        intensities = [220.0, 180.0, 140.0, 260.0]
        return CarbonTrace(timestamps=timestamps, intensities=intensities)

    def test_zero_order_hold_step_lookup(self, sample_trace):
        """Verify zero-order hold right-continuous intensity lookup across intervals and boundaries."""
        # Exact timestamp matches
        assert sample_trace.get_intensity(0.0) == 220.0
        assert sample_trace.get_intensity(1800.0) == 180.0
        assert sample_trace.get_intensity(3600.0) == 140.0
        assert sample_trace.get_intensity(5400.0) == 260.0

        # Intermediate time within first interval [0, 1800)
        assert sample_trace.get_intensity(500.0) == 220.0
        assert sample_trace.get_intensity(1799.9) == 220.0

        # Intermediate time within second interval [1800, 3600)
        assert sample_trace.get_intensity(1800.1) == 180.0
        assert sample_trace.get_intensity(2700.0) == 180.0

        # Time before start clamps to first intensity
        assert sample_trace.get_intensity(-100.0) == 220.0

        # Time beyond last timestamp holds final intensity
        assert sample_trace.get_intensity(7200.0) == 260.0

    def test_forecast_horizon_queries(self, sample_trace):
        """Verify lookahead forecast sequence generation."""
        # At t=500 with horizon 2000s -> covers interval 0 (t=0) and interval 1 (t=1800)
        fc = sample_trace.get_forecast(current_time=500.0, horizon_seconds=2000.0)
        assert len(fc) >= 2
        assert fc[0] == (0.0, 220.0)
        assert fc[1] == (1800.0, 180.0)

        # Full horizon covering all timestamps
        full_fc = sample_trace.get_forecast(current_time=0.0, horizon_seconds=6000.0)
        assert len(full_fc) == 4
        assert [pt[0] for pt in full_fc] == [0.0, 1800.0, 3600.0, 5400.0]

        # Negative horizon rejection
        with pytest.raises(ValueError, match="horizon_seconds must be non-negative"):
            sample_trace.get_forecast(0.0, -10.0)

    def test_get_next_change_time(self, sample_trace):
        """Verify next event timestamp detection for discrete-event scheduler wakeups."""
        # At t=0, next change is 1800.0
        assert sample_trace.get_next_change_time(0.0) == 1800.0

        # At t=900, next change is 1800.0
        assert sample_trace.get_next_change_time(900.0) == 1800.0

        # At t=1800, next change is 3600.0
        assert sample_trace.get_next_change_time(1800.0) == 3600.0

        # At or past the final timestamp (5400), next change is None
        assert sample_trace.get_next_change_time(5400.0) is None
        assert sample_trace.get_next_change_time(6000.0) is None

        # Before initial timestamp (-10), next change is the initial timestamp (0.0)
        assert sample_trace.get_next_change_time(-10.0) == 0.0

    def test_summary_statistics(self, sample_trace):
        """Verify trace summary metrics: min, max, mean, and length."""
        assert len(sample_trace) == 4
        assert sample_trace.min_intensity() == 140.0
        assert sample_trace.max_intensity() == 260.0
        assert pytest.approx(sample_trace.mean_intensity()) == (220.0 + 180.0 + 140.0 + 260.0) / 4.0

    @pytest.mark.parametrize(
        ("ts", "ci", "err_pattern"),
        [
            ([], [], "must not be empty"),
            ([0.0, 100.0], [200.0], "does not match"),
            ([100.0, 50.0], [200.0, 200.0], "strictly monotonically increasing"),
            ([0.0, 0.0], [200.0, 200.0], "strictly monotonically increasing"),
            ([0.0, 100.0], [200.0, -10.0], "negative values"),
        ],
    )
    def test_carbon_trace_validation(self, ts, ci, err_pattern):
        """Verify validation rules on invalid carbon trace arrays."""
        with pytest.raises(ValueError, match=err_pattern):
            CarbonTrace(timestamps=ts, intensities=ci)
