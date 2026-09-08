"""Server power curves and interval electrical energy calculations."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from carbon_aware_scheduling.models.cluster import Cluster
    from carbon_aware_scheduling.models.node import Node
    from carbon_aware_scheduling.models.task import Task

JOULES_PER_KWH: float = 3_600_000.0
SECONDS_PER_HOUR: float = 3_600.0


def calculate_node_power(node: "Node", model: str = "linear") -> float:
    """Calculate instantaneous electrical power draw of a compute node in Watts.

    Supported power models:
    - "linear": P(u) = P_idle + (P_max - P_idle) * u_cpu
    - "polynomial": P(u) = P_idle + (P_max - P_idle) * (u_cpu ** 2)

    Args:
        node: Node instance containing capacity, allocation state, and power ratings.
        model: Power curve formula ("linear" or "polynomial"). Defaults to "linear".

    Returns:
        Instantaneous power draw in Watts (float >= 0.0).

    Raises:
        ValueError: If model is not supported.
    """
    u_cpu = node.cpu_utilization
    p_idle = float(node.p_idle)
    p_max = float(node.p_max)
    delta_p = p_max - p_idle

    if model == "linear":
        return float(p_idle + delta_p * u_cpu)
    elif model == "polynomial":
        return float(p_idle + delta_p * (u_cpu**2))
    else:
        raise ValueError(
            f"Unsupported power model '{model}'. Supported models: 'linear', 'polynomial'."
        )


def calculate_cluster_power(cluster: "Cluster", model: str = "linear") -> float:
    """Calculate aggregate instantaneous electrical power draw across all cluster nodes in Watts.

    Args:
        cluster: Cluster instance containing managed nodes.
        model: Power curve model ("linear" or "polynomial") passed to calculate_node_power.

    Returns:
        Total cluster power draw in Watts (float >= 0.0). Returns 0.0 if cluster has no nodes.
    """
    if len(cluster.nodes) == 0:
        return 0.0
    return float(sum(calculate_node_power(node, model=model) for node in cluster.nodes.values()))


def calculate_task_power(task: "Task", node: "Node") -> float:
    """Calculate dynamic incremental power draw attributable to a specific task on a node.

    Formulation:
        P_dynamic(task) = (task.cpu_request / node.cpu_capacity) * (node.p_max - node.p_idle)

    Args:
        task: Task requesting CPU resources.
        node: Host node where task is allocated or considered.

    Returns:
        Dynamic attributable power in Watts (float >= 0.0).

    Raises:
        ValueError: If node.cpu_capacity is not strictly positive (> 0) or task.cpu_request < 0.
    """
    if node.cpu_capacity <= 0.0:
        raise ValueError(
            f"node.cpu_capacity must be strictly positive (> 0), got {node.cpu_capacity}"
        )
    if task.cpu_request < 0.0:
        raise ValueError(f"task.cpu_request cannot be negative (< 0), got {task.cpu_request}")

    ratio = task.cpu_request / node.cpu_capacity
    delta_p = node.p_max - node.p_idle
    return float(ratio * delta_p)


def calculate_interval_energy(power_watts: float, duration_seconds: float) -> float:
    """Calculate electrical energy consumed over a discrete time interval in kilowatt-hours (kWh).

    Formulation:
        E (kWh) = (power_watts * duration_seconds) / 3,600,000.0

    Args:
        power_watts: Average or instantaneous power draw over the interval in Watts.
        duration_seconds: Duration of the interval in seconds.

    Returns:
        Energy in kWh (float >= 0.0).

    Raises:
        ValueError: If power_watts or duration_seconds is negative.
    """
    power_watts = float(power_watts)
    duration_seconds = float(duration_seconds)
    if power_watts < 0.0:
        raise ValueError(f"power_watts must be non-negative (>= 0), got {power_watts}")
    if duration_seconds < 0.0:
        raise ValueError(f"duration_seconds must be non-negative (>= 0), got {duration_seconds}")

    return float((power_watts * duration_seconds) / JOULES_PER_KWH)


def calculate_interval_energy_joules(power_watts: float, duration_seconds: float) -> float:
    """Calculate electrical energy consumed over a discrete time interval in Joules (Watt-seconds).

    Formulation:
        E (Joules) = power_watts * duration_seconds

    Args:
        power_watts: Average or instantaneous power draw over the interval in Watts.
        duration_seconds: Duration of the interval in seconds.

    Returns:
        Energy in Joules (float >= 0.0).

    Raises:
        ValueError: If power_watts or duration_seconds is negative.
    """
    power_watts = float(power_watts)
    duration_seconds = float(duration_seconds)
    if power_watts < 0.0:
        raise ValueError(f"power_watts must be non-negative (>= 0), got {power_watts}")
    if duration_seconds < 0.0:
        raise ValueError(f"duration_seconds must be non-negative (>= 0), got {duration_seconds}")

    return float(power_watts * duration_seconds)


def joules_to_kwh(joules: float) -> float:
    """Convert energy from Joules to kilowatt-hours (kWh).

    Args:
        joules: Energy in Joules.

    Returns:
        Energy in kWh.

    Raises:
        ValueError: If joules is negative.
    """
    joules = float(joules)
    if joules < 0.0:
        raise ValueError(f"joules must be non-negative (>= 0), got {joules}")
    return float(joules / JOULES_PER_KWH)


def kwh_to_joules(kwh: float) -> float:
    """Convert energy from kilowatt-hours (kWh) to Joules.

    Args:
        kwh: Energy in kWh.

    Returns:
        Energy in Joules.

    Raises:
        ValueError: If kwh is negative.
    """
    kwh = float(kwh)
    if kwh < 0.0:
        raise ValueError(f"kwh must be non-negative (>= 0), got {kwh}")
    return float(kwh * JOULES_PER_KWH)
