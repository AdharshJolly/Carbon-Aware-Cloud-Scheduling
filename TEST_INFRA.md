# TEST_INFRA.md — End-to-End Test Infrastructure & 4-Tier Framework Specification

> **Project**: Carbon-Aware Cloud Resource Scheduling Platform  
> **Workspace Root**: `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling`  
> **Authoritative Specifications**: `ORIGINAL_REQUEST.md`, `PROJECT.md`, `AGENTS.md`, `spec_report.md`  
> **Document Version**: 1.0.0 (Phase 0 / Milestone 1 Bootstrap)  
> **Target Test Suite**: `tests/e2e/`  

---

## 1. Executive Summary & Test Infrastructure Mission

The **Carbon-Aware Cloud Resource Scheduling Platform** is a research-grade simulation framework designed to evaluate the trade-offs between datacenter carbon footprint reduction, SLA violation rates, job completion delay, and operational compute/energy costs.

The mission of the End-to-End (E2E) test infrastructure is to provide a **reproducible, requirement-driven, opaque-box testing framework** that validates complete simulation workflows from external interfaces (CLI, YAML configurations, workload traces, carbon signals) through to generated outputs (`metrics.csv`, `job_results.csv`, `scheduler_log.csv`, `carbon_timeseries.csv`, and visualization plots).

The test framework enforces a strict **4-Tier Testing Methodology**:
1. **Tier 1: Feature Coverage** ($\ge 5$ discrete tests per feature across all 9 core functional modules).
2. **Tier 2: Boundary & Corner Cases** ($\ge 5$ discrete tests per boundary category covering extreme resource, temporal, and mathematical limits).
3. **Tier 3: Cross-Feature Combinations** (Pairwise and orthogonal parameter coverage across policies, workload flexibilities, cluster scales, and forecast modes).
4. **Tier 4: Real-World Application Scenarios** ($\ge 5$ application-level workloads modeling realistic enterprise cloud environments).

---

## 2. Test Philosophy & Engineering Principles

### 2.1 Opaque-Box & Requirement-Driven Verification
- **Opaque-Box Invariance**: Tests exercise entry points (CLI invocations, configuration files, workload inputs, and evaluation artifacts). Tests do not couple to private implementation functions or internal class names that are subject to refactoring.
- **Requirement-Driven Expected Outputs**: Expected outputs are never reverse-engineered from existing code. Every expected value is derived from authoritative specifications in `Carbon_Aware_Scheduling.docx` (SSOT), `ORIGINAL_REQUEST.md`, and physical/mathematical equations (SPECpower benchmarks, grid carbon accounting).
- **Public Entry Points**:
  - Console CLI script: `carbon-sim --config <path>`
  - Module CLI runner: `python -m carbon_aware_scheduling.cli --config <path>`
  - Public Orchestration API: `run_simulation(config_path_or_dict)`
  - Standard Result Artifacts: CSV files and headless plot images in `results/<run_id>/`.

### 2.2 Progressive Testability & Milestone Gates
In accordance with multi-agent coordination rules, tests must support progressive validation across milestones:
- **Milestone 0 (Current)**: Environment, CLI entry point skeleton, and configuration loading tests execute and pass immediately.
- **Milestones 1A–1E**: Tests for domain models, energy integrators, schedulers, discrete-event simulation, and visualization suites are scaffolded with explicit assertions and pytest skip markers (`@pytest.mark.skip(reason="Pending M1...: ...")`).
- **Milestone 1F**: Full unskipping and continuous regression testing of the completed vertical slice.

### 2.3 Mathematical & Physical Oracles
All numerical calculations are verified against closed-form mathematical oracles:
1. **Linear Power Draw Curve**:
   $$P(u) = P_{\text{idle}} + (P_{\text{max}} - P_{\text{idle}}) \times u \quad (\text{Watts})$$
   *Oracle*: For $P_{\text{idle}} = 100\,\text{W}$, $P_{\text{max}} = 250\,\text{W}$, at $u = 0.5$, power must equal exactly $175.0\,\text{W}$.
2. **Interval Energy Consumption**:
   $$E = \frac{P(u) \times \Delta t}{3{,}600{,}000} \quad (\text{kWh})$$
   *Oracle*: A server drawing $250\,\text{W}$ for $3{,}600\,\text{s}$ consumes exactly $0.25\,\text{kWh}$.
3. **Step-wise Carbon Emissions**:
   $$\text{CO}_2\text{e} = E \times \text{CI}(t) \quad (\text{gCO}_2\text{e})$$
   *Oracle*: Consuming $0.25\,\text{kWh}$ at $\text{CI} = 200\,\text{gCO}_2\text{e/kWh}$ emits exactly $50.0\,\text{gCO}_2\text{e}$.
4. **Relative Carbon Savings (%)**:
   $$\text{Savings}(\%) = \frac{\text{Emissions}_{\text{FCFS}} - \text{Emissions}_{\pi}}{\text{Emissions}_{\text{FCFS}}} \times 100\%$$
   *Oracle*: Baseline emissions $100.0\,\text{g}$, policy emissions $80.0\,\text{g} \implies \text{Savings} = 20.0\%$.

### 2.4 Anti-Patterns Strictly Prohibited
1. **No Facade / Tautological Tests**: Tests that assert `True == True` or assert against hardcoded dummy return values without running real logic are strictly prohibited.
2. **No Data Fabrication**: Tests must never fabricate synthetic geographic zones or represent synthetic deadlines as observed production telemetry.
3. **No Flaky Timing Assertions**: Wall-clock sleeps (`time.sleep`) are forbidden in discrete-event simulation tests. All time progression is governed by the deterministic SimPy simulation clock.
4. **No Nondeterministic Seeds**: Stochastic inputs must be initialized with fixed random seeds (`seed=42`).

---

## 3. Feature Inventory & Requirement Traceability Matrix

The platform specification defines 27 total features across the 5 project phases. The vertical slice (Milestone 1) focuses on Features 1–19:

| Feature # | Feature Name | Description | SSOT / Spec Source | Mathematical Model / Contract | Test File Mapping | Target Milestone |
|:---|:---|:---|:---|:---|:---|:---|
| **F01** | CLI & Config Engine | YAML config validation, CLI flags, `--compare`, exit codes | `PROJECT.md` § Feature 18, `spec_report.md` §10.1 | Configuration Pydantic schema validation | `test_tier1_features.py::TestCliAndConfig` | M0 / M1E |
| **F02** | Workload Ingestion | Standardized Job/Task schema, synthetic generation, validation | `spec_report.md` §5.3, §6.1 | $t_{\text{deadline}} \ge t_{\text{arrival}} + t_{\text{duration}}$ | `test_tier1_features.py::TestWorkloadIngestion` | M1A / M1E |
| **F03** | Carbon Signal & Forecast | Half-hourly intensity lookup, step function, forecast horizons | `spec_report.md` §5.2, `PROJECT.md` §6 | $\text{CI}(t) \ge 0$, Zero-order hold lookup | `test_tier1_features.py::TestCarbonSignalEngine` | M1A |
| **F04** | Cluster Resource Model | Multi-dimensional packing (vCPU, Mem GB), allocation lifecycle | `spec_report.md` §3, §6.1 | Capacity checks: $\text{Res}_{\text{avail}} \ge \text{Res}_{\text{req}}$ | `test_tier1_features.py::TestClusterResourceModel` | M1A |
| **F05** | FCFS Baseline Scheduler | FIFO arrival order, carbon-agnostic greedy dispatch | `spec_report.md` §7.1, Table 62 | Work-conserving dispatch: $\min(t_{\text{arrival}})$ | `test_tier1_features.py::TestFCFSScheduler` | M1C |
| **F06** | Threshold Scheduler | Carbon intensity thresholding + force-run urgency override | `spec_report.md` §7.2, Table 62 | $t_{\text{force}} = t_{\text{deadline}} - t_{\text{duration}}$ | `test_tier1_features.py::TestThresholdScheduler` | M1C |
| **F07** | Server Power Model | Linear utilization-to-power curve, interval energy in kWh | `spec_report.md` §6.1, `PROJECT.md` §6 | $P(u) = P_{\text{idle}} + (P_{\text{max}} - P_{\text{idle}}) \cdot u$ | `test_tier1_features.py::TestEnergyModel` | M1B |
| **F08** | Carbon Emission Model | Step-wise carbon calculation, multi-objective metrics | `spec_report.md` §6.2, §9 | $\text{CO}_2\text{e} = E \times \text{CI}$, Savings %, SLA % | `test_tier1_features.py::TestCarbonEmissionModel` | M1B / M1E |
| **F09** | Artifacts & Visualizations | Export `metrics.csv`, `job_results.csv`, and Matplotlib plots | `spec_report.md` §10.2, `PROJECT.md` §36 | Headless export to `results/<run_id>/` | `test_tier1_features.py::TestArtifactsAndPlots` | M1E |
| **F10** | Zero-Slack Boundary | Threshold policy matches FCFS exactly when $\text{slack}=0$ | `spec_report.md` §15.1 | $t_{\text{force}} = t_{\text{arrival}} \implies \text{No deferral}$ | `test_tier2_boundaries.py::TestWorkloadBoundaries` | M1F |
| **F11** | Monotonic Carbon Rise | Immediate dispatch when future carbon strictly increases | `spec_report.md` §15.2 | $\forall \tau > t, \widehat{\text{CI}}(\tau) \ge \text{CI}(t) \implies \text{Dispatch}$ | `test_tier2_boundaries.py::TestCarbonBoundaries` | M1F |
| **F12** | Saturated Cluster SLA | Capacity exhaustion at $t_{\text{force}}$ triggers true SLA breach | `spec_report.md` §15.7 | $t_{\text{comp}} > t_{\text{deadline}} \implies \text{SLA breach}$ | `test_tier2_boundaries.py::TestSaturationBoundaries` | M1F |
| **F13** | Numerical Invariants | Energy $\ge 0$, Emissions $\ge 0$, Div-by-zero protection | `spec_report.md` §15.8, `AGENTS.md` §13 | $E \ge 0$, $\text{CO}_2\text{e} \ge 0$, $u \in [0, 1]$ | `test_tier2_boundaries.py::TestNumericalInvariants` | M1F |
| **F14** | Policy $\times$ Slack Grid | Cross-feature matrix: FCFS/Threshold $\times$ Slack levels | `spec_report.md` §8.2, `PROJECT.md` §24 | Sweeps: $[0, 2\text{h}, 24\text{h}]$ | `test_tier3_combinations.py::TestPolicySlackCombinations` | M1F |
| **F15** | Policy $\times$ Congestion | Evaluation under low load (20%) vs saturated load (100%) | `spec_report.md` §8.3 | Queuing delay vs deferral delay | `test_tier3_combinations.py::TestPolicyCongestionCombinations` | M1F |
| **F16** | Application Scenarios | Overnight ETL, Web Bursts, Multi-Tenant, Grid Anomaly, 72h | `spec_report.md` §10, `PROJECT.md` §3 | Realistic datacenter workload archetypes | `test_tier4_scenarios.py` | M1F |

---

## 4. 4-Tier Test Suite Architecture

```
tests/e2e/
├── __init__.py                     # Package declaration
├── test_tier1_features.py          # Tier 1: Feature Coverage (>=5 tests per feature, 45 total)
├── test_tier2_boundaries.py        # Tier 2: Boundary & Corner Cases (>=5 tests per category, 25 total)
├── test_tier3_combinations.py      # Tier 3: Cross-Feature Combinations (Pairwise matrix, 6 suites)
└── test_tier4_scenarios.py         # Tier 4: Real-World Scenarios (5 application workloads)
```

### 4.1 Tier 1: Feature Coverage (Detailed Test Plan)
Every core feature must have at least 5 isolated, descriptive tests verifying its primary behavioral specification:
- **Feature 1: CLI & Configuration**
  1. `test_cli_default_config_execution`: Executing CLI with `configs/default.yaml` succeeds with return code 0.
  2. `test_cli_help_flag_displays_usage`: Passing `--help` displays standard usage and available arguments.
  3. `test_cli_missing_config_file_error`: Passing a non-existent config file path fails gracefully with exit code 1.
  4. `test_cli_invalid_yaml_syntax_error`: Passing malformed YAML returns non-zero code with a parsing error.
  5. `test_cli_custom_output_directory_argument`: Specifying `--out-dir` correctly redirects output artifacts.
- **Feature 2: Workload Ingestion & Schema Alignment**
  1. `test_workload_synthetic_schema_validation`: Synthetic workload conforms to canonical schema (`id`, `arrival_time`, `duration`, `cpu_request`, `memory_request`, `deadline`).
  2. `test_workload_task_duration_strictly_positive`: Tasks with duration $\le 0$ are rejected by schema validation.
  3. `test_workload_deadline_slack_consistency`: Deadline satisfies $t_{\text{deadline}} \ge t_{\text{arrival}} + t_{\text{duration}}$ for all generated tasks.
  4. `test_workload_delay_tolerance_flag_assignment`: `delay_tolerance` boolean accurately identifies deferrable vs interactive tasks.
  5. `test_workload_resource_demands_within_bounds`: CPU and memory requests are strictly positive and within valid ranges.
- **Feature 3: Carbon Signal & Forecast Provider**
  1. `test_carbon_signal_zero_order_hold_lookup`: Carbon intensity maintains step-wise constant value within half-hourly settlement intervals.
  2. `test_carbon_signal_diurnal_variation_bounds`: Carbon intensity fluctuates within configured diurnal bounds ($\text{min} = 120\,\text{gCO}_2\text{e/kWh}$, $\text{max} = 320\,\text{gCO}_2\text{e/kWh}$).
  3. `test_carbon_forecast_horizon_query`: Forecast query returns timestamp-intensity tuples up to requested horizon $H$.
  4. `test_carbon_signal_next_change_time`: Step transition timestamps correspond to exact half-hourly boundaries ($1800\,\text{s}$ multiples).
  5. `test_carbon_signal_non_negative_invariant`: Grid carbon intensity is strictly non-negative at all query timestamps.
- **Feature 4: Cluster Resource Modeling & Allocation**
  1. `test_cluster_node_capacity_allocation`: Node successfully allocates CPU cores and Memory GB upon task dispatch.
  2. `test_cluster_multi_dimensional_packing`: Node rejects tasks exceeding remaining memory even if CPU is available.
  3. `test_cluster_resource_release_on_completion`: Node restores full available capacity upon task completion.
  4. `test_cluster_total_capacity_aggregation`: Cluster correctly sums total and available capacity across all member nodes.
  5. `test_cluster_node_power_specs_preservation`: Node maintains calibrated power parameters ($P_{\text{idle}}$, $P_{\text{max}}$, region).
- **Feature 5: FCFS Baseline Scheduler**
  1. `test_fcfs_fifo_arrival_ordering`: Tasks are considered for dispatch strictly in order of arrival time ($t_{\text{arrival}}$).
  2. `test_fcfs_work_conserving_dispatch`: Arriving task is immediately dispatched if any cluster node can accommodate it.
  3. `test_fcfs_queueing_under_saturation`: Arriving tasks queue when cluster capacity is exhausted and dispatch once resources release.
  4. `test_fcfs_carbon_agnostic_behavior`: FCFS dispatches tasks during peak carbon intensity without deferral.
  5. `test_fcfs_deterministic_lifecycle_tracking`: Every completed task records valid $t_{\text{arrival}} \le t_{\text{start}} \le t_{\text{completion}}$.
- **Feature 6: Threshold Carbon-Aware Scheduler**
  1. `test_threshold_scheduler_dispatches_when_ci_below_threshold`: Tasks dispatch immediately when current CI $\le \theta$.
  2. `test_threshold_scheduler_defers_during_high_carbon`: Tasks defer when current CI $> \theta$ and lower CI exists in forecast window.
  3. `test_threshold_scheduler_force_runs_at_slack_deadline`: Task immediately force-runs when simulation clock reaches $t_{\text{force}} = t_{\text{deadline}} - t_{\text{duration}}$.
  4. `test_threshold_scheduler_bypasses_deferral_for_delay_intolerant_tasks`: Tasks with `delay_tolerance=False` dispatch immediately regardless of high CI.
  5. `test_threshold_scheduler_logs_decision_records`: All deferral and force-run decisions are logged with timestamp and reason.
- **Feature 7: Energy Model & Power Curves**
  1. `test_energy_model_linear_power_curve_calculation`: Power draw follows $P(u) = P_{\text{idle}} + (P_{\text{max}} - P_{\text{idle}}) \cdot u$.
  2. `test_energy_model_zero_utilization_idle_power`: Server at $u = 0.0$ draws exactly $P_{\text{idle}}$ ($100\,\text{W}$).
  3. `test_energy_model_full_utilization_peak_power`: Server at $u = 1.0$ draws exactly $P_{\text{max}}$ ($250\,\text{W}$).
  4. `test_energy_model_interval_energy_kwh`: Energy calculation computes $E = (P \times \Delta t) / 3{,}600{,}000\,\text{kWh}$.
  5. `test_energy_model_non_negative_energy_invariant`: Calculated energy is strictly non-negative under all valid utilization values.
- **Feature 8: Carbon Emission & Evaluation Engine**
  1. `test_carbon_emission_calculation_per_interval`: Emissions equal $E \times \text{CI}$ in grams $\text{CO}_2\text{e}$.
  2. `test_carbon_total_emissions_summation`: Total cluster emissions equal the sum of emissions across all active intervals.
  3. `test_evaluation_relative_carbon_savings_percentage`: Relative savings formula computes $(\text{Emissions}_{\text{FCFS}} - \text{Emissions}_{\pi}) / \text{Emissions}_{\text{FCFS}} \times 100\%$.
  4. `test_evaluation_sla_violation_rate_calculation`: SLA violation rate equals fraction of tasks completing after $t_{\text{deadline}}$.
  5. `test_evaluation_compute_cost_accounting`: Core-hours and financial dollar cost are computed according to cloud pricing proxies.
- **Feature 9: Artifact Export & Visualizations**
  1. `test_artifact_metrics_csv_generation`: `metrics.csv` is produced with all required summary columns.
  2. `test_artifact_job_results_csv_generation`: `job_results.csv` contains granular per-task start, end, energy, and emissions records.
  3. `test_artifact_scheduler_log_csv_generation`: `scheduler_log.csv` records all scheduling decisions and deferrals.
  4. `test_artifact_carbon_timeseries_csv_generation`: `carbon_timeseries.csv` records time-series telemetry of CI and power.
  5. `test_artifact_plots_directory_generation`: Automated headless plot generation produces PNG visualization figures.

### 4.2 Tier 2: Boundary & Corner Cases (Detailed Test Plan)
Boundary tests exercise extreme values and catastrophic edge conditions:
- **Category 1: Workload & Task Boundaries**
  1. `test_boundary_zero_slack_equals_fcfs`: With $\text{slack}=0$, $t_{\text{force}} = t_{\text{arrival}}$; Threshold behaves identically to FCFS.
  2. `test_boundary_task_exact_node_capacity_fit`: Task requesting 100% of node CPU and Memory allocates and executes smoothly.
  3. `test_boundary_oversized_task_rejection`: Task requesting more CPU/memory than any node in the cluster is flagged as unschedulable.
  4. `test_boundary_micro_duration_task`: 1-second task runs, updates power/energy, and completes without numerical precision errors.
  5. `test_boundary_empty_workload_graceful_handling`: Zero tasks run cleanly, producing zero emissions and empty result sets without crash.
- **Category 2: Carbon Signal Extremes**
  1. `test_boundary_zero_carbon_intensity`: In a 100% renewable grid ($\text{CI} = 0$), emissions are exactly $0.0\,\text{gCO}_2\text{e}$.
  2. `test_boundary_extreme_carbon_spike`: Extreme grid carbon ($1000\,\text{gCO}_2\text{e/kWh}$) computes without integer/float overflow.
  3. `test_boundary_monotonically_increasing_carbon`: If carbon strictly increases in the future, deferral is useless; task dispatches immediately.
  4. `test_boundary_flat_carbon_intensity_no_variation`: With constant CI, Threshold achieves $0\%$ carbon reduction vs FCFS.
  5. `test_boundary_carbon_permanently_above_threshold`: Carbon permanently $> \theta$ forces all tasks to defer until $t_{\text{force}}$ and force-run.
- **Category 3: Resource & Capacity Saturation Boundaries**
  1. `test_boundary_cluster_saturation_at_force_run_causes_sla_violation`: When cluster is 100% full at $t_{\text{force}}$, task is blocked, causing SLA violation.
  2. `test_boundary_memory_starvation_with_idle_cpu`: Tasks requesting high memory queue properly even when CPU cores are idle.
  3. `test_boundary_cpu_starvation_with_idle_memory`: Tasks requesting high CPU queue properly even when Memory GB is idle.
  4. `test_boundary_massive_simultaneous_arrival_burst`: Burst of $N=100$ simultaneous task arrivals at $t=0$ queues deterministically.
  5. `test_boundary_rapid_task_churn_allocation_release`: Rapid sequence of short tasks repeatedly allocating/releasing resources without leak.
- **Category 4: Numerical & Mathematical Invariant Boundaries**
  1. `test_boundary_numerical_energy_non_negative_under_all_utilizations`: Energy is non-negative for all $u \in [0.0, 1.0]$.
  2. `test_boundary_numerical_utilization_clamped_at_unity`: Host utilization cannot exceed $1.0$, preventing power $> P_{\text{max}}$.
  3. `test_boundary_division_by_zero_protection_in_savings_calculation`: Zero baseline emissions returns $0.0\%$ savings without `ZeroDivisionError`.
  4. `test_boundary_time_lifecycle_ordering_invariant`: Every task satisfies $t_{\text{arrival}} \le t_{\text{start}} \le t_{\text{completion}}$.
  5. `test_boundary_sub_second_interval_energy_integration`: Small $\Delta t = 0.001\,\text{s}$ integrates accurately without floating-point underflow.
- **Category 5: Scheduler Urgency & Edge Conditions**
  1. `test_boundary_arrival_exactly_at_force_run_deadline`: Task arriving with $t_{\text{arrival}} = t_{\text{deadline}} - t_{\text{duration}}$ immediately force-runs.
  2. `test_boundary_task_arrival_past_deadline`: Task with invalid $t_{\text{arrival}} > t_{\text{deadline}}$ raises validation error.
  3. `test_boundary_multiple_tasks_reaching_force_run_simultaneously`: Multiple simultaneous force-run tasks are prioritized by FIFO order.
  4. `test_boundary_delay_intolerant_task_arrives_during_carbon_peak`: Interactive task during peak carbon is never deferred.
  5. `test_boundary_priority_ordering_under_resource_contention`: Critical priority task dispatches before batch task under congestion.

### 4.3 Tier 3: Cross-Feature Combinations (Detailed Test Plan)
Combinatorial tests ensure orthogonal configuration dimensions do not trigger deadlocks or behavioral anomalies:
1. **Combination 1: Policy $\times$ Workload Slack**
   - Matrix: $\{\text{FCFS}, \text{Threshold}\} \times \{\text{Slack}=0\,\text{h}, \text{Slack}=2\,\text{h}, \text{Slack}=24\,\text{h}\}$.
   - Expected Invariant: At Slack=0, FCFS and Threshold produce identical completion times. At Slack=24h, Threshold produces maximum carbon savings.
2. **Combination 2: Policy $\times$ Cluster Congestion**
   - Matrix: $\{\text{FCFS}, \text{Threshold}\} \times \{\text{Light Load (20\%)}, \text{Heavy Load (100\%)}\}$.
   - Expected Invariant: Under light load, Threshold achieves high savings with 0% SLA violations. Under heavy load, deferrals increase queuing contention at low-carbon windows.
3. **Combination 3: Delay-Tolerance Mix $\times$ Carbon Diurnal Profile**
   - Matrix: $\{100\%\,\text{Batch}, 50/50\,\text{Mixed}, 100\%\,\text{Interactive}\} \times \{\text{Flat Carbon}, \text{Diurnal Swing}\}$.
   - Expected Invariant: Interactive workload shows 0% deferral delay across both carbon profiles. Batch workload under diurnal swing achieves maximum savings.
4. **Combination 4: Threshold Cutoff $\theta$ $\times$ Cluster Scale**
   - Matrix: $\{\theta=120\,\text{g}, \theta=200\,\text{g}, \theta=300\,\text{g}\} \times \{\text{Small (2 nodes)}, \text{Large (16 nodes)}\}$.
   - Expected Invariant: Aggressive threshold ($\theta=120$) causes more force-runs on small clusters due to limited capacity during low-carbon windows.
5. **Combination 5: Forecast Mode $\times$ Workload Slack**
   - Matrix: $\{\text{Mode A (Perfect)}, \text{Mode B (Real)}, \text{Mode C (Noisy 20\%)}\} \times \{2\,\text{h Slack}, 8\,\text{h Slack}\}$.
   - Expected Invariant: Mode A achieves highest carbon savings; Mode C exhibits savings degradation and deferral regret.
6. **Combination 6: Power Curve Model $\times$ Task CPU Utilization**
   - Matrix: $\{\text{Linear}, \text{Polynomial}\} \times \{\text{Low Util (20\%)}, \text{High Util (90\%)}\}$.
   - Expected Invariant: Total energy and emissions calculations scale monotonically with utilization across both power models.

### 4.4 Tier 4: Real-World Application Scenarios (Detailed Descriptions)
Tier 4 tests model authentic datacenter application scenarios:
1. **Scenario 1: Overnight Batch Analytics ETL (`test_scenario_overnight_batch_analytics_etl`)**
   - *Profile*: 50 heavy data pipeline ETL and machine learning training jobs submitted between 18:00 and 22:00.
   - *Parameters*: Duration 1–3 hours, CPU 4–8 cores, Slack 8–12 hours, `delay_tolerance=True`.
   - *Grid Condition*: High evening fossil fuel peak (18:00–21:00, $\text{CI} \approx 300\,\text{gCO}_2\text{e/kWh}$) transitioning to midnight offshore wind surplus (01:00–05:00, $\text{CI} \approx 130\,\text{gCO}_2\text{e/kWh}$).
   - *Expected Outcome*: Threshold scheduler defers non-urgent ETL runs into the midnight wind window, achieving $> 15\%$ carbon reduction with $0\%$ SLA violations.
2. **Scenario 2: Daytime Interactive Web & Microservice Burst (`test_scenario_daytime_interactive_web_burst_peak`)**
   - *Profile*: 40 high-priority user-facing web services and API requests submitted during peak business hours (12:00–18:00).
   - *Parameters*: Duration 5–30 minutes, CPU 1–4 cores, Slack 0, `delay_tolerance=False`, `priority=2`.
   - *Grid Condition*: High grid carbon intensity with solar ramp-down.
   - *Expected Outcome*: Scheduler bypasses all deferral logic, dispatching interactive workloads immediately. SLA violation rate is $0\%$, and wait time is minimized.
3. **Scenario 3: Mixed Multi-Tenant Cloud Datacenter (`test_scenario_mixed_multitenant_cloud_datacenter`)**
   - *Profile*: Heterogeneous mix: 40% interactive web services, 40% deferrable ML training (6h slack), 20% background backups (12h slack).
   - *Parameters*: 100 total jobs running on an 8-node cluster over 24 simulation hours.
   - *Grid Condition*: Standard 24-hour diurnal sinusoidal carbon intensity curve.
   - *Expected Outcome*: Evaluator produces multi-objective Pareto trade-off curve demonstrating significant carbon reduction for batch tenants without impacting interactive tenant SLAs.
4. **Scenario 4: Grid Renewable Lull / Carbon Spike Crisis (`test_scenario_grid_carbon_anomaly_spike_crisis`)**
   - *Profile*: Unplanned grid anomaly where offshore wind drops abruptly, causing carbon intensity to surge from $120$ to $420\,\text{gCO}_2\text{e/kWh}$ within 30 minutes.
   - *Parameters*: 30 queued deferrable jobs awaiting low-carbon slots.
   - *Expected Outcome*: Threshold scheduler detects lack of favorable future slots, avoids indefinite stalls, gracefully triggers force-run logic as deadlines approach, and logs force-run events without deadlock.
5. **Scenario 5: 72-Hour Continuous Enterprise Simulation (`test_scenario_72hour_continuous_enterprise_simulation`)**
   - *Profile*: Multi-day continuous datacenter operation across 72 simulation hours (3 complete diurnal cycles) with 150 tasks.
   - *Parameters*: 4-node cluster, continuous Poisson arrival rate ($\lambda = 2.0\,\text{tasks/hr}$).
   - *Expected Outcome*: Simulation executes to completion with monotonic clock progression, zero memory leaks, and cumulative accounting of compute core-hours, financial energy cost in USD, and kilograms of $\text{CO}_2\text{e}$ saved.

---

## 5. Test Directory Layout & Runner Specification

### 5.1 Pytest Execution Commands

```powershell
# Run entire E2E test suite
uv run pytest tests/e2e -v

# Run only Tier 1 Feature Coverage tests
uv run pytest tests/e2e/test_tier1_features.py -v

# Run only Tier 2 Boundary & Corner Case tests
uv run pytest tests/e2e/test_tier2_boundaries.py -v

# Run only Tier 3 Cross-Feature Combination tests
uv run pytest tests/e2e/test_tier3_combinations.py -v

# Run only Tier 4 Real-World Application Scenario tests
uv run pytest tests/e2e/test_tier4_scenarios.py -v

# Run all tests with marker selection
uv run pytest -m tier1
uv run pytest -m tier2
uv run pytest -m tier3
uv run pytest -m tier4

# Run with test coverage report
uv run pytest --cov=carbon_aware_scheduling --cov-report=term-missing
```

### 5.2 Test Execution Budgets
- **Fast Unit Tests (`tests/unit`)**: Sub-second execution ($< 2.0\,\text{s}$ total).
- **E2E Feature & Boundary Tests (`test_tier1`, `test_tier2`)**: $< 5.0\,\text{s}$ per module.
- **E2E Complex Scenarios (`test_tier3`, `test_tier4`)**: $< 15.0\,\text{s}$ total for multi-day discrete-event traces.

---

## 6. Quality Gates & Invariant Requirements

### 6.1 Numerical & Physical Invariant Gates
Every test run must satisfy four foundational physical invariants:
1. **Non-Negative Energy**:
   $$\forall m \in \text{Nodes}, \forall t, \quad E_m(t) \ge 0$$
2. **Non-Negative Emissions**:
   $$\forall j \in \text{Tasks}, \quad \text{CO}_2\text{e}_j \ge 0$$
3. **Monotonic Task Lifecycle**:
   $$\forall j \in \text{CompletedTasks}, \quad t_{\text{arrival}} \le t_{\text{scheduled}} \le t_{\text{start}} \le t_{\text{completion}}$$
4. **Carbon Reduction Invariant Under Favorable Diurnal Variation**:
   $$\text{Emissions}_{\text{Threshold}} \le \text{Emissions}_{\text{FCFS}} \quad \text{when } \text{Slack} > 0 \text{ and } \Delta\text{CI} > 0$$

### 6.2 Code Coverage Thresholds
- **Core Simulation, Scheduling & Energy Modules**: Minimum **85%** statement coverage.
- **CLI Options & Configuration Parsers**: Minimum **100%** branch coverage.
- **Zero Lint Violations**: All test files must pass `uv run ruff check .` and `uv run ruff format --check .` with zero errors or warnings.

---

## 7. Progressive Milestone Implementation Roadmap

| Milestone | Target Scope | Active E2E Tests | Skipped Tests | Gate Criteria |
|---|---|---|---|---|
| **M0** | Tooling, Config, CLI Skeleton | CLI basic invocation, config validation, env tests | M1A–M1E domain & scheduler tests | Exit code 0, clean discovery |
| **M1A** | Domain Models (`Task`, `Node`, `Cluster`, `CarbonTrace`) | Task validation, Node packing, Carbon step lookup | Schedulers, Simulator, Evaluation | Unskip Model & Trace tests |
| **M1B** | Energy & Carbon Engines | Power curves, kWh integration, emissions math | Schedulers, SimPy, Visualizations | Unskip Energy & Carbon tests |
| **M1C** | Schedulers (FCFS & Threshold) | Dispatch logic, deferral rules, force-run override | SimPy event loop, Visualizations | Unskip Scheduler logic tests |
| **M1D** | SimPy Discrete-Event Simulation Core | Clock advancement, event queues, telemetry monitor | Full CLI and visual plot export | Unskip Simulation engine tests |
| **M1E** | Evaluation Engine, Generator, CLI & Plots | Full pipeline execution, plot export, CLI `--compare` | None | All Tier 1–4 tests unskipped |
| **M1F** | Vertical Slice Verification Complete | 100% of Unit, Integration, Regression, and E2E tests | None | Quality Gate 1 Approved |

---

*Authored by E2E Test Architect & Writer. Approved for Carbon-Aware Cloud Resource Scheduling Platform.*
