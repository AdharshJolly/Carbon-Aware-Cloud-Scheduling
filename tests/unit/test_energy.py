"""Unit tests for energy and carbon models: power curves, interval energy, emissions, and savings."""

import pytest

from carbon_aware_scheduling.energy import (
    JOULES_PER_KWH,
    SECONDS_PER_HOUR,
    calculate_carbon_savings,
    calculate_cluster_power,
    calculate_cumulative_emissions,
    calculate_interval_emissions,
    calculate_interval_energy,
    calculate_interval_energy_joules,
    calculate_node_power,
    calculate_task_power,
    joules_to_kwh,
    kwh_to_joules,
)
from carbon_aware_scheduling.models import Cluster, Node, Task


@pytest.fixture
def sample_node() -> Node:
    """Create a calibrated test node with 16 vCPU, 64 GB RAM, 100W idle, 250W max."""
    return Node(
        id="node-test-1",
        cpu_capacity=16.0,
        memory_capacity=64.0,
        p_idle=100.0,
        p_max=250.0,
        region="GB",
    )


@pytest.fixture
def sample_cluster(sample_node: Node) -> Cluster:
    """Create a test cluster with 3 heterogeneous nodes."""
    node2 = Node(
        id="node-test-2",
        cpu_capacity=8.0,
        memory_capacity=32.0,
        p_idle=80.0,
        p_max=200.0,
        region="GB",
    )
    node3 = Node(
        id="node-test-3",
        cpu_capacity=32.0,
        memory_capacity=128.0,
        p_idle=150.0,
        p_max=400.0,
        region="GB",
    )
    return Cluster(nodes=[sample_node, node2, node3])


@pytest.mark.unit
class TestPowerModel:
    """Mathematical verification of power curves and task dynamic power attribution."""

    @pytest.mark.parametrize(
        ("cpu_alloc", "expected_power"),
        [
            (0.0, 100.0),  # 0% load -> P_idle
            (4.0, 137.5),  # 25% load -> 100 + 150 * 0.25 = 137.5
            (8.0, 175.0),  # 50% load -> 100 + 150 * 0.50 = 175.0
            (12.0, 212.5),  # 75% load -> 100 + 150 * 0.75 = 212.5
            (16.0, 250.0),  # 100% load -> P_max
        ],
    )
    def test_node_power_linear_curve(
        self, sample_node: Node, cpu_alloc: float, expected_power: float
    ):
        """Verify linear power curve across 0%, 25%, 50%, 75%, and 100% load steps."""
        sample_node.cpu_allocated = cpu_alloc
        assert pytest.approx(calculate_node_power(sample_node, model="linear")) == expected_power
        # Default parameter must be linear
        assert pytest.approx(calculate_node_power(sample_node)) == expected_power

    @pytest.mark.parametrize(
        ("cpu_alloc", "expected_power"),
        [
            (0.0, 100.0),  # 0% load -> 100 + 150 * 0.0^2 = 100.0
            (8.0, 137.5),  # 50% load -> 100 + 150 * 0.5^2 = 100 + 37.5 = 137.5
            (16.0, 250.0),  # 100% load -> 100 + 150 * 1.0^2 = 250.0
        ],
    )
    def test_node_power_polynomial_curve(
        self, sample_node: Node, cpu_alloc: float, expected_power: float
    ):
        """Verify polynomial (quadratic) power curve scaling."""
        sample_node.cpu_allocated = cpu_alloc
        assert (
            pytest.approx(calculate_node_power(sample_node, model="polynomial")) == expected_power
        )

    def test_node_power_unsupported_model_rejection(self, sample_node: Node):
        """Verify passing an unsupported power curve model name raises ValueError."""
        with pytest.raises(ValueError, match="Unsupported power model"):
            calculate_node_power(sample_node, model="exponential")

    def test_cluster_power_aggregation(self, sample_cluster: Cluster):
        """Verify cluster power sums across all member nodes under different allocations."""
        node1 = sample_cluster.get_node("node-test-1")
        node2 = sample_cluster.get_node("node-test-2")
        node3 = sample_cluster.get_node("node-test-3")
        assert node1 is not None and node2 is not None and node3 is not None

        # node1: 50% load -> 100 + 150 * 0.5 = 175W
        node1.cpu_allocated = 8.0
        # node2: 0% load -> 80W
        node2.cpu_allocated = 0.0
        # node3: 100% load -> 400W
        node3.cpu_allocated = 32.0

        expected_total = 175.0 + 80.0 + 400.0  # 655W
        assert pytest.approx(calculate_cluster_power(sample_cluster)) == expected_total

    def test_cluster_power_empty_cluster(self):
        """Verify empty cluster with zero nodes returns 0.0W."""
        empty_cluster = Cluster()
        assert calculate_cluster_power(empty_cluster) == 0.0

    def test_task_dynamic_attributable_power(self, sample_node: Node):
        """Verify task dynamic attributable power excludes idle baseline and proportions delta_p."""
        # Node capacity: 16 cores, P_idle: 100W, P_max: 250W -> delta_p = 150W
        # Task requesting 4 cores (25% share of dynamic capacity)
        task_small = Task(
            id="t-small",
            arrival_time=0.0,
            duration=100.0,
            cpu_request=4.0,
            memory_request=8.0,
            deadline=200.0,
        )
        # Expected dynamic power = (4 / 16) * 150 = 37.5 W
        assert pytest.approx(calculate_task_power(task_small, sample_node)) == 37.5

        # Task requesting 8 cores (50% share) -> 75.0 W
        task_medium = Task(
            id="t-med",
            arrival_time=0.0,
            duration=100.0,
            cpu_request=8.0,
            memory_request=16.0,
            deadline=200.0,
        )
        assert pytest.approx(calculate_task_power(task_medium, sample_node)) == 75.0

        # Task requesting all 16 cores (100% share) -> 150.0 W (equals delta_p)
        task_full = Task(
            id="t-full",
            arrival_time=0.0,
            duration=100.0,
            cpu_request=16.0,
            memory_request=32.0,
            deadline=200.0,
        )
        assert pytest.approx(calculate_task_power(task_full, sample_node)) == 150.0

    def test_task_power_validation_rejections(self, sample_node: Node):
        """Verify validation rules on invalid task power inputs."""
        invalid_node = Node(
            "node-zero", cpu_capacity=1.0, memory_capacity=1.0, p_idle=10.0, p_max=20.0
        )
        invalid_node.cpu_capacity = 0.0  # Force zero capacity for test

        task = Task(
            "t-valid",
            arrival_time=0.0,
            duration=10.0,
            cpu_request=1.0,
            memory_request=1.0,
            deadline=20.0,
        )
        with pytest.raises(ValueError, match="node.cpu_capacity must be strictly positive"):
            calculate_task_power(task, invalid_node)

        # Force negative cpu_request
        task.cpu_request = -2.0
        with pytest.raises(ValueError, match="task.cpu_request cannot be negative"):
            calculate_task_power(task, sample_node)


@pytest.mark.unit
class TestIntervalEnergy:
    """Verification of interval energy integration, dimensional units, and conversions."""

    def test_energy_kwh_calculation(self):
        """Verify Watt-seconds to kWh conversion: E (kWh) = (Watts * seconds) / 3,600,000."""
        # 1000 Watts for 3600 seconds (1 hour) = 1.0 kWh
        assert pytest.approx(calculate_interval_energy(1000.0, 3600.0)) == 1.0

        # 250 Watts for 1800 seconds (0.5 hour) = 0.125 kWh
        assert pytest.approx(calculate_interval_energy(250.0, 1800.0)) == 0.125

        # 0 Watts for 3600 seconds = 0.0 kWh
        assert calculate_interval_energy(0.0, 3600.0) == 0.0

        # 500 Watts for 0 seconds = 0.0 kWh
        assert calculate_interval_energy(500.0, 0.0) == 0.0

    def test_energy_joules_calculation(self):
        """Verify Joules calculation: E (Joules) = Watts * seconds."""
        # 1000 Watts for 3600 seconds = 3,600,000 Joules
        assert pytest.approx(calculate_interval_energy_joules(1000.0, 3600.0)) == 3_600_000.0

        # 250 Watts for 60 seconds = 15,000 Joules
        assert pytest.approx(calculate_interval_energy_joules(250.0, 60.0)) == 15_000.0

    def test_dimensional_correctness_and_conversions(self):
        """Verify bidirectional unit conversions and dimensional consistency."""
        assert JOULES_PER_KWH == 3_600_000.0
        assert SECONDS_PER_HOUR == 3_600.0

        # 3.6 MJ == 1.0 kWh
        assert pytest.approx(joules_to_kwh(3_600_000.0)) == 1.0
        assert pytest.approx(kwh_to_joules(1.0)) == 3_600_000.0

        # Round-trip fidelity
        energy_kwh = 4.75
        assert pytest.approx(joules_to_kwh(kwh_to_joules(energy_kwh))) == energy_kwh

        energy_joules = 18_000_000.0
        assert pytest.approx(kwh_to_joules(joules_to_kwh(energy_joules))) == energy_joules

    def test_interval_energy_validation_rejections(self):
        """Verify negative power or duration raises ValueError."""
        with pytest.raises(ValueError, match="power_watts must be non-negative"):
            calculate_interval_energy(-10.0, 100.0)

        with pytest.raises(ValueError, match="duration_seconds must be non-negative"):
            calculate_interval_energy(100.0, -5.0)

        with pytest.raises(ValueError, match="power_watts must be non-negative"):
            calculate_interval_energy_joules(-10.0, 100.0)

        with pytest.raises(ValueError, match="duration_seconds must be non-negative"):
            calculate_interval_energy_joules(100.0, -5.0)

        with pytest.raises(ValueError, match="joules must be non-negative"):
            joules_to_kwh(-100.0)

        with pytest.raises(ValueError, match="kwh must be non-negative"):
            kwh_to_joules(-1.0)


@pytest.mark.unit
class TestCarbonCalculation:
    """Verification of step emissions, cumulative sum, and carbon savings percentage."""

    def test_interval_emissions_step_math(self):
        """Verify interval emissions: gCO2e = kWh * (gCO2e / kWh)."""
        # 2.0 kWh consumed during an interval with 200.0 gCO2e/kWh -> 400.0 gCO2e
        assert pytest.approx(calculate_interval_emissions(2.0, 200.0)) == 400.0

        # 0.5 kWh consumed at 150.0 gCO2e/kWh -> 75.0 gCO2e
        assert pytest.approx(calculate_interval_emissions(0.5, 150.0)) == 75.0

    def test_zero_carbon_grid(self):
        """Verify 100% renewable / zero carbon grid produces exactly 0.0 gCO2e."""
        assert calculate_interval_emissions(100.0, 0.0) == 0.0
        assert calculate_interval_emissions(0.0, 250.0) == 0.0

    def test_negative_intensity_and_energy_rejection(self):
        """Verify negative carbon intensity or negative energy raises ValueError."""
        with pytest.raises(ValueError, match="carbon_intensity_gco2_kwh must be non-negative"):
            calculate_interval_emissions(1.0, -50.0)

        with pytest.raises(ValueError, match="energy_kwh must be non-negative"):
            calculate_interval_emissions(-1.0, 200.0)

    def test_cumulative_emissions_from_records(self):
        """Verify sum of interval emissions across diverse telemetry record formats."""
        # Record format with precomputed interval_carbon_gco2
        records_precomputed = [
            {"timestamp": 60.0, "interval_carbon_gco2": 50.0},
            {"timestamp": 120.0, "interval_carbon_gco2": 150.0},
            {"timestamp": 180.0, "interval_carbon_gco2": 75.0},
        ]
        assert pytest.approx(calculate_cumulative_emissions(records_precomputed)) == 275.0

        # Record format with interval_energy_kwh and carbon_intensity_gco2_kwh
        records_raw = [
            {
                "timestamp": 60.0,
                "interval_energy_kwh": 0.5,
                "carbon_intensity_gco2_kwh": 200.0,
            },  # 100 g
            {
                "timestamp": 120.0,
                "interval_energy_kwh": 1.0,
                "carbon_intensity_gco2_kwh": 150.0,
            },  # 150 g
        ]
        assert pytest.approx(calculate_cumulative_emissions(records_raw)) == 250.0

        # Record format with alternate alias "carbon_emissions_gco2"
        records_alias = [
            {"timestamp": 60.0, "carbon_emissions_gco2": 80.0},
            {"timestamp": 120.0, "carbon_emissions_gco2": 120.0},
        ]
        assert pytest.approx(calculate_cumulative_emissions(records_alias)) == 200.0

        # Empty records returns 0.0
        assert calculate_cumulative_emissions([]) == 0.0

    def test_cumulative_emissions_validation(self):
        """Verify malformed telemetry records raise KeyError or ValueError."""
        # Missing required keys
        with pytest.raises(KeyError, match="does not contain emission fields"):
            calculate_cumulative_emissions([{"timestamp": 60.0, "power_watts": 100.0}])

        # Negative emissions in record
        with pytest.raises(ValueError, match="negative emissions"):
            calculate_cumulative_emissions([{"timestamp": 60.0, "interval_carbon_gco2": -10.0}])

    @pytest.mark.parametrize(
        ("baseline", "policy", "expected_savings"),
        [
            (1000.0, 800.0, 20.0),  # 20% reduction
            (500.0, 250.0, 50.0),  # 50% reduction
            (1000.0, 1000.0, 0.0),  # Equal -> 0% savings
            (1000.0, 0.0, 100.0),  # Policy achieved zero emissions -> 100% savings
            (1000.0, 1200.0, -20.0),  # Policy worse than baseline -> -20% savings
            (0.0, 0.0, 0.0),  # Both zero -> 0% savings (no division by zero)
            (0.0, 100.0, 0.0),  # Zero baseline -> 0% savings (no division by zero)
        ],
    )
    def test_carbon_savings_calculation(
        self, baseline: float, policy: float, expected_savings: float
    ):
        """Verify carbon savings % across standard reductions and boundary edge cases."""
        assert pytest.approx(calculate_carbon_savings(baseline, policy)) == expected_savings

    def test_carbon_savings_validation(self):
        """Verify negative baseline or policy emissions raises ValueError."""
        with pytest.raises(ValueError, match="baseline_emissions must be non-negative"):
            calculate_carbon_savings(-100.0, 50.0)

        with pytest.raises(ValueError, match="policy_emissions must be non-negative"):
            calculate_carbon_savings(100.0, -50.0)
