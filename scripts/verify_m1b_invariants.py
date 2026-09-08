"""Empirical verification harness for Milestone 1B numerical conservation invariants.

Verifies:
1. Invariant 1 (Power Conservation):
   node.p_idle + sum(calculate_task_power(t, node) for t in active_tasks) == calculate_node_power(node)
   across 1,000 random allocations and utilization levels to within 1e-9 tolerance.
2. Invariant 2 (Cluster Additivity):
   calculate_cluster_power(cluster) == sum(calculate_node_power(n) for n in cluster.nodes.values())
   across dynamic node additions, removals, and varying loads.
3. Invariant 3 (Energy Additivity & Linearity):
   sum(calculate_interval_energy(P_i, dt_i)) == calculate_interval_energy(weighted_avg_P, total_dt)
   where weighted_avg_P = sum(P_i * dt_i) / sum(dt_i).
4. Invariant 4 (Emissions Proportionality):
   Linearity, homogeneity, and additivity of emissions under constant CI.
"""

import random
import sys
from typing import Any

from carbon_aware_scheduling.energy.carbon_calc import (
    calculate_cumulative_emissions,
    calculate_interval_emissions,
)
from carbon_aware_scheduling.energy.power_model import (
    calculate_cluster_power,
    calculate_interval_energy,
    calculate_interval_energy_joules,
    calculate_node_power,
    calculate_task_power,
)
from carbon_aware_scheduling.models.cluster import Cluster
from carbon_aware_scheduling.models.node import Node
from carbon_aware_scheduling.models.task import Task


def run_invariant_1_power_conservation(n_trials: int = 1000, seed: int = 42) -> dict[str, Any]:
    """Verify Invariant 1: Power Conservation on compute node."""
    random.seed(seed)
    max_error = 0.0
    passed_count = 0
    tolerance = 1e-9
    trial_details = []

    for trial_idx in range(n_trials):
        # Vary node specs
        cpu_capacity = random.uniform(1.0, 128.0)
        mem_capacity = random.uniform(2.0, 512.0)
        p_idle = random.uniform(20.0, 300.0)
        p_max = p_idle + random.uniform(10.0, 1500.0)

        node = Node(
            id=f"node_{trial_idx}",
            cpu_capacity=cpu_capacity,
            memory_capacity=mem_capacity,
            p_idle=p_idle,
            p_max=p_max,
        )

        # Decide on number of tasks: 0, 1, or multiple (up to 50)
        if trial_idx == 0:
            k = 0  # 0 utilization edge case
        elif trial_idx == 1:
            k = 1  # 100% utilization edge case
        elif trial_idx % 10 == 0:
            k = 1
        else:
            k = random.randint(1, 30)

        # Generate task allocations
        if k == 0:
            # idle node
            pass
        elif trial_idx == 1:
            # 100% full allocation
            task = Task(
                id=f"t_{trial_idx}_0",
                arrival_time=0.0,
                duration=100.0,
                cpu_request=cpu_capacity,
                memory_request=mem_capacity * 0.5,
                deadline=200.0,
            )
            node.allocate(task)
        else:
            # Random partition of a random target utilization [0.01, 1.0]
            target_util = random.uniform(0.01, 1.0)
            target_cpu = cpu_capacity * target_util

            # Generate k random weights that sum to target_cpu
            weights = [random.random() for _ in range(k)]
            total_weight = sum(weights)
            cpu_allocs = [w / total_weight * target_cpu for w in weights]
            mem_allocs = [(w / total_weight) * (mem_capacity * 0.9) for w in weights]

            for i in range(k):
                task = Task(
                    id=f"t_{trial_idx}_{i}",
                    arrival_time=0.0,
                    duration=100.0,
                    cpu_request=cpu_allocs[i],
                    memory_request=mem_allocs[i],
                    deadline=200.0,
                )
                node.allocate(task)

        # Invariant: node.p_idle + sum(calculate_task_power(t, node) for t in active_tasks) == calculate_node_power(node)
        task_powers = [calculate_task_power(t, node) for t in node.active_tasks.values()]
        lhs = node.p_idle + sum(task_powers)
        rhs = calculate_node_power(node, model="linear")
        err = abs(lhs - rhs)

        if err > max_error:
            max_error = err

        if err <= tolerance:
            passed_count += 1
        else:
            trial_details.append(
                {
                    "trial": trial_idx,
                    "tasks": k,
                    "lhs": lhs,
                    "rhs": rhs,
                    "err": err,
                    "cpu_alloc": node.cpu_allocated,
                    "cpu_cap": node.cpu_capacity,
                }
            )

    return {
        "trials": n_trials,
        "passed": passed_count,
        "failed": n_trials - passed_count,
        "max_error": max_error,
        "tolerance": tolerance,
        "failures": trial_details[:5],
    }


def run_invariant_2_cluster_additivity(n_steps: int = 1000, seed: int = 42) -> dict[str, Any]:
    """Verify Invariant 2: Cluster Additivity under dynamic topology and load changes."""
    random.seed(seed)
    cluster = Cluster()
    max_error_linear = 0.0
    max_error_poly = 0.0
    tolerance = 1e-9
    passed_count = 0
    node_counter = 0
    task_counter = 0

    # Start with empty cluster check
    cluster_p0 = calculate_cluster_power(cluster)
    if cluster_p0 != 0.0:
        return {
            "trials": n_steps,
            "passed": 0,
            "failed": 1,
            "reason": "Empty cluster non-zero power",
        }

    for step in range(n_steps):
        # Action choices: 0: Add node, 1: Remove node, 2: Allocate task, 3: Release task
        action = random.choices([0, 1, 2, 3], weights=[0.25, 0.15, 0.40, 0.20])[0]

        if action == 0 or len(cluster.nodes) == 0:
            # Add node
            node_counter += 1
            node = Node(
                id=f"node_{node_counter}",
                cpu_capacity=random.choice([8.0, 16.0, 32.0, 64.0]),
                memory_capacity=random.choice([32.0, 64.0, 128.0, 256.0]),
                p_idle=random.uniform(50.0, 150.0),
                p_max=random.uniform(200.0, 600.0),
                region="GB",
            )
            cluster.add_node(node)

        elif action == 1 and len(cluster.nodes) > 1:
            # Remove a node (select one and pop from cluster.nodes)
            node_id = random.choice(list(cluster.nodes.keys()))
            del cluster.nodes[node_id]

        elif action == 2:
            # Allocate a task to a random capable node
            task_counter += 1
            cand_node_id = random.choice(list(cluster.nodes.keys()))
            cand_node = cluster.nodes[cand_node_id]
            avail_cpu = cand_node.available_cpu
            avail_mem = cand_node.available_memory
            if avail_cpu > 0.1 and avail_mem > 0.1:
                req_cpu = random.uniform(0.05, min(avail_cpu, 8.0))
                req_mem = random.uniform(0.05, min(avail_mem, 16.0))
                task = Task(
                    id=f"task_{task_counter}",
                    arrival_time=float(step),
                    duration=100.0,
                    cpu_request=req_cpu,
                    memory_request=req_mem,
                    deadline=float(step + 200),
                )
                if cand_node.can_accommodate(task):
                    cand_node.allocate(task)

        elif action == 3:
            # Release a task from a node having active tasks
            busy_nodes = [n for n in cluster.nodes.values() if len(n.active_tasks) > 0]
            if busy_nodes:
                target_node = random.choice(busy_nodes)
                target_task = random.choice(list(target_node.active_tasks.values()))
                target_node.release(target_task)

        # Check invariant for both linear and polynomial models
        # Linear:
        cluster_power_lin = calculate_cluster_power(cluster, model="linear")
        sum_node_power_lin = sum(
            calculate_node_power(n, model="linear") for n in cluster.nodes.values()
        )
        err_lin = abs(cluster_power_lin - sum_node_power_lin)
        if err_lin > max_error_linear:
            max_error_linear = err_lin

        # Polynomial:
        cluster_power_poly = calculate_cluster_power(cluster, model="polynomial")
        sum_node_power_poly = sum(
            calculate_node_power(n, model="polynomial") for n in cluster.nodes.values()
        )
        err_poly = abs(cluster_power_poly - sum_node_power_poly)
        if err_poly > max_error_poly:
            max_error_poly = err_poly

        if err_lin <= tolerance and err_poly <= tolerance:
            passed_count += 1

    return {
        "trials": n_steps,
        "passed": passed_count,
        "failed": n_steps - passed_count,
        "max_error_linear": max_error_linear,
        "max_error_poly": max_error_poly,
        "tolerance": tolerance,
        "final_node_count": len(cluster.nodes),
        "final_active_tasks": cluster.active_task_count,
    }


def run_invariant_3_energy_additivity_linearity(
    n_trials: int = 1000, seed: int = 42
) -> dict[str, Any]:
    """Verify Invariant 3: Energy Additivity & Linearity across piecewise constant intervals."""
    random.seed(seed)
    max_kwh_error = 0.0
    max_joules_error = 0.0
    tolerance = 1e-9
    passed_count = 0

    for trial_idx in range(n_trials):
        if trial_idx == 0:
            n_intervals = 1  # single interval
        elif trial_idx == 1:
            n_intervals = 2  # 2 intervals
        elif trial_idx == 2:
            n_intervals = 500  # large sequence
        else:
            n_intervals = random.randint(2, 50)

        intervals = []
        for _ in range(n_intervals):
            # Power in Watts [0, 50000], dt in seconds [0.1, 86400]
            p = random.uniform(0.0, 50000.0)
            dt = random.uniform(0.1, 3600.0)
            intervals.append((p, dt))

        total_dt = sum(dt for _, dt in intervals)
        sum_p_dt = sum(p * dt for p, dt in intervals)
        weighted_avg_p = sum_p_dt / total_dt

        # Sum of interval energies in kWh
        sum_kwh = sum(calculate_interval_energy(p, dt) for p, dt in intervals)
        # Energy from weighted average power and total duration
        integrated_kwh = calculate_interval_energy(weighted_avg_p, total_dt)

        err_kwh = abs(sum_kwh - integrated_kwh)
        if err_kwh > max_kwh_error:
            max_kwh_error = err_kwh

        # Also verify in Joules
        sum_joules = sum(calculate_interval_energy_joules(p, dt) for p, dt in intervals)
        integrated_joules = calculate_interval_energy_joules(weighted_avg_p, total_dt)
        err_joules = abs(sum_joules - integrated_joules)
        if err_joules > max_joules_error:
            max_joules_error = err_joules

        if err_kwh <= tolerance:
            passed_count += 1

    return {
        "trials": n_trials,
        "passed": passed_count,
        "failed": n_trials - passed_count,
        "max_kwh_error": max_kwh_error,
        "max_joules_error": max_joules_error,
        "tolerance": tolerance,
    }


def run_invariant_4_emissions_proportionality(
    n_trials: int = 1000, seed: int = 42
) -> dict[str, Any]:
    """Verify Invariant 4: Emissions Proportionality under constant CI."""
    random.seed(seed)
    tolerance = 1e-9
    passed_count = 0
    max_scaling_error = 0.0
    max_additivity_error = 0.0
    max_cumulative_error = 0.0
    max_rel_scaling = 0.0
    max_rel_add = 0.0
    max_rel_cum = 0.0

    for _trial_idx in range(n_trials):
        # Constant CI in [0, 1000] gCO2e/kWh
        ci = random.uniform(0.0, 1000.0)
        e1 = random.uniform(0.0, 10000.0)
        e2 = random.uniform(0.0, 10000.0)
        alpha = random.uniform(0.0, 100.0)

        # 1. Homogeneity: E(alpha * E, CI) == alpha * E(E, CI)
        base_emissions = calculate_interval_emissions(e1, ci)
        scaled_emissions = calculate_interval_emissions(alpha * e1, ci)
        expected_scaled = alpha * base_emissions
        err_scaling = abs(scaled_emissions - expected_scaled)
        if err_scaling > max_scaling_error:
            max_scaling_error = err_scaling

        # 2. Additivity: E(e1 + e2, CI) == E(e1, CI) + E(e2, CI)
        emissions_sum = calculate_interval_emissions(e1 + e2, ci)
        sum_of_emissions = base_emissions + calculate_interval_emissions(e2, ci)
        err_add = abs(emissions_sum - sum_of_emissions)
        if err_add > max_additivity_error:
            max_additivity_error = err_add

        # 3. Cumulative equivalence across records with constant CI
        n_records = random.randint(1, 30)
        energies = [random.uniform(0.1, 50.0) for _ in range(n_records)]
        records = [
            {"timestamp": float(i * 60), "interval_energy_kwh": e, "carbon_intensity_gco2_kwh": ci}
            for i, e in enumerate(energies)
        ]
        cum_emissions = calculate_cumulative_emissions(records)
        expected_cum = sum(energies) * ci
        err_cum = abs(cum_emissions - expected_cum)
        if err_cum > max_cumulative_error:
            max_cumulative_error = err_cum

        rel_scaling = abs(scaled_emissions - expected_scaled) / max(abs(scaled_emissions), 1.0)
        rel_add = abs(emissions_sum - sum_of_emissions) / max(abs(emissions_sum), 1.0)
        rel_cum = abs(cum_emissions - expected_cum) / max(abs(cum_emissions), 1.0)

        max_rel_scaling = max(max_rel_scaling, rel_scaling)
        max_rel_add = max(max_rel_add, rel_add)
        max_rel_cum = max(max_rel_cum, rel_cum)

        if (
            (err_scaling <= tolerance or rel_scaling <= tolerance)
            and (err_add <= tolerance or rel_add <= tolerance)
            and (err_cum <= tolerance or rel_cum <= tolerance)
        ):
            passed_count += 1

    return {
        "trials": n_trials,
        "passed": passed_count,
        "failed": n_trials - passed_count,
        "max_scaling_error": max_scaling_error,
        "max_additivity_error": max_additivity_error,
        "max_cumulative_error": max_cumulative_error,
        "max_rel_scaling": max_rel_scaling,
        "max_rel_add": max_rel_add,
        "max_rel_cum": max_rel_cum,
        "tolerance": tolerance,
    }


def main() -> None:
    print("=" * 70)
    print("EMPIRICAL VERIFICATION OF NUMERICAL CONSERVATION INVARIANTS (M1B)")
    print("=" * 70)

    print("\n[1/4] Testing Invariant 1: Power Conservation...")
    res1 = run_invariant_1_power_conservation(n_trials=1000, seed=42)
    print(f"  Trials: {res1['trials']}")
    print(f"  Passed (error <= {res1['tolerance']}): {res1['passed']}")
    print(f"  Failed: {res1['failed']}")
    print(f"  Max Absolute Error: {res1['max_error']:.2e} W")
    if res1["failed"] > 0:
        print(f"  First failures: {res1['failures']}")

    print("\n[2/4] Testing Invariant 2: Cluster Additivity...")
    res2 = run_invariant_2_cluster_additivity(n_steps=1000, seed=42)
    print(f"  Steps: {res2['trials']}")
    print(f"  Passed: {res2['passed']}")
    print(f"  Failed: {res2['failed']}")
    print(f"  Max Absolute Error (Linear): {res2['max_error_linear']:.2e} W")
    print(f"  Max Absolute Error (Polynomial): {res2['max_error_poly']:.2e} W")
    print(
        f"  Final Node Count: {res2['final_node_count']}, Final Active Tasks: {res2['final_active_tasks']}"
    )

    print("\n[3/4] Testing Invariant 3: Energy Additivity & Linearity...")
    res3 = run_invariant_3_energy_additivity_linearity(n_trials=1000, seed=42)
    print(f"  Trials: {res3['trials']}")
    print(f"  Passed: {res3['passed']}")
    print(f"  Failed: {res3['failed']}")
    print(f"  Max Absolute Error (kWh): {res3['max_kwh_error']:.2e} kWh")
    print(f"  Max Absolute Error (Joules): {res3['max_joules_error']:.2e} J")

    print("\n[4/4] Testing Invariant 4: Emissions Proportionality...")
    res4 = run_invariant_4_emissions_proportionality(n_trials=1000, seed=42)
    print(f"  Trials: {res4['trials']}")
    print(f"  Passed: {res4['passed']}")
    print(f"  Failed: {res4['failed']}")
    print(
        f"  Max Scaling Error: {res4['max_scaling_error']:.2e} gCO2e (Rel: {res4['max_rel_scaling']:.2e})"
    )
    print(
        f"  Max Additivity Error: {res4['max_additivity_error']:.2e} gCO2e (Rel: {res4['max_rel_add']:.2e})"
    )
    print(
        f"  Max Cumulative Record Error: {res4['max_cumulative_error']:.2e} gCO2e (Rel: {res4['max_rel_cum']:.2e})"
    )

    print("\n" + "=" * 70)
    all_passed = (
        res1["failed"] == 0 and res2["failed"] == 0 and res3["failed"] == 0 and res4["failed"] == 0
    )
    if all_passed:
        print("ALL 4 NUMERICAL CONSERVATION INVARIANTS EMPIRICALLY CONFIRMED (100% PASS RATE)")
        sys.exit(0)
    else:
        print("FAILED ONE OR MORE INVARIANTS")
        sys.exit(1)


if __name__ == "__main__":
    main()
