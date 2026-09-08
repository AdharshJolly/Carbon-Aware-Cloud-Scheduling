# Adversarial Challenge Report — Milestone 1C (Schedulers)

**Agent**: `challenger_m1c_2`  
**Roles**: Critic, Specialist  
**Target Milestone**: Milestone 1C (Schedulers: BaseScheduler, FCFSScheduler, ThresholdScheduler)  
**Date**: 2026-09-08  
**Working Directory**: `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/challenger_m1c_2`  

---

## Challenge Summary

**Overall risk assessment**: **LOW**

The scheduler subsystem implemented in `src/carbon_aware_scheduling/scheduler/` demonstrates exceptional mathematical rigor, robust edge case handling, and deterministic behavior under severe adversarial conditions. Empirical stress testing across 6 comprehensive suites—including rapid carbon square-wave oscillations, sinusoidal frequency peaks, monotonically increasing carbon ramps, multi-node heterogeneous clusters with asymmetric regional constraints, a 200-task simultaneous deadline cliff, and negative remaining slack—passed with 100% success and zero unhandled exceptions or deadlocks.

---

## Challenges

### [Low] Challenge 1: Rapid Carbon Intensity Oscillation (Square Waves & High Frequency Jitter)

- **Assumption challenged**: That high-frequency carbon fluctuations (e.g. alternating between peak 450 $\text{gCO}_2\text{e}/\text{kWh}$ and trough 80 $\text{gCO}_2\text{e}/\text{kWh}$ every 30 seconds) will not cause scheduler thrashing, premature deadline expiration, or infinite deferral loops.
- **Attack scenario**: Constructed a 120-interval square wave and 720-step continuous sinusoidal carbon trace. Submitted tasks during dirty intervals and stepped simulation progress across multiple oscillation periods.
- **Empirical observation**:
  - `ThresholdScheduler` looked ahead within the task's feasible slack horizon (`min(rem_slack, max_deferral)`), accurately identified the upcoming trough ($t=30\text{s}$, $\text{CI}=80$), and logged a `DEFER` decision.
  - `get_next_wakeup_time` scheduled an autonomous wakeup at $t=30.0\text{s}$.
  - Upon reaching $t=30.0\text{s}$, the scheduler immediately dispatched the task to candidate nodes.
  - `FCFSScheduler` remained 100% carbon-agnostic, dispatching immediately at $t=0$ regardless of grid emissions.
  - Sinusoidal multi-task stream (20 tasks across crests, troughs, and rising phases) dispatched all 20 tasks without exceptions.
- **Blast radius**: Low. The algorithm is inherently bounded by task slack and forecast lookahead.
- **Mitigation**: Verified working as designed.

### [Low] Challenge 2: Monotonically Increasing Carbon Intensity (Futile Deferral Prevention)

- **Assumption challenged**: That tasks are never deferred when grid carbon intensity is continuously rising above threshold, preventing futile delays that would worsen emissions.
- **Attack scenario**: Generated a strictly increasing carbon ramp starting at $210 \text{gCO}_2\text{e}/\text{kWh}$ and increasing by $+1 \text{gCO}_2\text{e}/\text{kWh}$ every 10 seconds up to $1,210 \text{gCO}_2\text{e}/\text{kWh}$ (all above threshold 200). Submitted 10 delay-tolerant tasks with large slacks ($> 800\text{s}$).
- **Empirical observation**:
  - `_find_lower_ci_slot` searched the forecast horizon and returned `(False, current_time, current_ci)`.
  - All 10 tasks were dispatched immediately at $t=0$ up to cluster capacity.
  - `task.deferral_count` was strictly 0 for all tasks.
  - Audit log recorded `DISPATCH` with reason: `"CI > threshold but no cleaner window found in forecast; dispatched"`.
- **Blast radius**: Low. Futile deferral is completely suppressed.
- **Mitigation**: Verified working as designed.

### [Low] Challenge 3: Multi-Node Heterogeneous Clusters with Asymmetric Regional Constraints

- **Assumption challenged**: That multi-dimensional resource packing (vCPU and Memory GB) and regional filtering (`region_constraints`) operate deterministically without physical oversubscription or crashes when tasks request alien/unsupported regions.
- **Attack scenario**: Built an 8-node cluster across 4 regions (`UK-South`, `UK-North`, `EU-West`, `US-East`) with asymmetric CPU/RAM ratios (e.g. 8 CPU / 64 GB RAM memory-heavy node, 32 CPU / 16 GB RAM compute-heavy node). Submitted tasks with single-region, multi-region, unconstrained, memory-dominant, CPU-dominant, oversized (128 CPU), and alien region (`AP-South`) requests.
- **Empirical observation**:
  - Single-region tasks matched only candidate nodes in that region with sufficient capacity.
  - Multi-region tasks placed on the lowest alphabetical `node.id` candidate among allowed regions.
  - Alien region (`AP-South`) and oversized tasks gracefully failed to find candidate nodes and recorded `WAIT_CAPACITY` in the audit log without crashing.
  - Virtual allocations tracked during `schedule_queue` prevented concurrent oversubscription of physical nodes within a single evaluation pass.
- **Blast radius**: Low. Node selection is deterministic, safe, and fully typed.
- **Mitigation**: Verified working as designed.

### [Medium] Challenge 4: Simultaneous Deadline Cliff (200 Tasks Saturated Concurrently)

- **Assumption challenged**: That when a massive wave of tasks simultaneously crosses into the urgency window ($rem\_slack \le urgency\_slack\_threshold$), the scheduler handles resource contention, priority tie-breaking, and capacity exhaustion deterministically without deadlocks or missing tasks.
- **Attack scenario**: Submitted 200 tasks arriving at $t=0$, duration 60s, deadline 120s, with priorities 0..9. At $t=45\text{s}$, remaining slack = 15s == urgency threshold. Tested on a 10-node cluster (capacity = 10 tasks) under dirty grid conditions (500 $\text{gCO}_2\text{e}/\text{kWh}$).
- **Empirical observation**:
  - At $t=45.0\text{s}$, exactly 10 tasks were placed on candidate nodes with `action=FORCE_RUN` and reason `"deadline protection override"`.
  - All 10 placed tasks held the highest priority (priority 9).
  - The remaining 190 tasks remained safely in `self.queue` with `action=WAIT_CAPACITY` and reason `"FORCE_RUN pending: insufficient cluster capacity"`.
  - Autonomous wakeup correctly returned `next_ci_change` when future trace entries existed, or `None` when waiting purely for task completion.
  - Progressive node release drained all 200 tasks safely across 19 execution cycles with zero lost tasks.
- **Blast radius**: Medium if deadlocks occurred; however, empirical execution proved zero deadlocks.
- **Mitigation**: Verified working as designed.

### [Low] Challenge 5: Pathological Inputs, Negative Slack & Large-Scale Stress

- **Assumption challenged**: That overdue tasks ($rem\_slack < 0$), unbound scheduler instances, empty clusters, and large scale (1,000 nodes $\times$ 1,000 tasks) do not cause unhandled exceptions or severe latency.
- **Attack scenario**: Evaluated overdue tasks at $t > deadline - duration$, unbound schedulers, empty cluster `Cluster([])`, and a 1,000-node cluster with 1,000 tasks.
- **Empirical observation**:
  - Negative slack ($rem\_slack = -20.0\text{s}$) correctly categorized as urgent ($tier=0$) and dispatched via `FORCE_RUN`.
  - Unbound schedulers returned `[]` and `None` gracefully.
  - Empty cluster recorded `WAIT_CAPACITY` cleanly.
  - 1,000 nodes $\times$ 1,000 tasks evaluated and placed in 0.368s ($< 2.0\text{s}$ requirement).
- **Blast radius**: Low.
- **Mitigation**: Verified working as designed.

### [Low] Challenge 6: Non-Destructive Scheduling Discipline & Allocation Commit Lifecycle

- **Assumption challenged**: That `schedule_queue` strictly preserves the non-destructive scheduling contract, leaving physical node allocations pristine until explicitly committed by the simulator.
- **Attack scenario**: Submitted 4 tasks to a 1.0 CPU / 1.0 Memory node (each requesting 1/3 resources, plus a 4th requesting 0.01). Verified that before commitment, `node.cpu_allocated == 0.0`. Committed placements via `node.allocate(task)`, then re-evaluated `schedule_queue(0.0)`.
- **Empirical observation**:
  - Fractional 1/3 packing accommodated exactly 3 tasks within $1\times 10^{-6}$ tolerance; 4th task queued.
  - `node.cpu_allocated` remained exactly 0.0 before caller commit.
  - After committing allocations, calling `schedule_queue` again on `[t4]` yielded exactly 0 placements with `t4` held in queue.
  - `SchedulingDecision.to_dict()` verified to contain all 13 required audit fields.
- **Blast radius**: Low.
- **Mitigation**: Verified working as designed.

---

## Stress Test Results

| Test Scenario | Expected Behavior | Actual Behavior | Result |
|---|---|---|---|
| Square Wave (120 intervals, 450 vs 80 $\text{gCO}_2\text{e}$) | Defer at peak, dispatch at trough | Deferred to $t=30\text{s}$, dispatched at $t=30\text{s}$ ($\text{CI}=80$) | **PASS** |
| Sinusoidal Continuous Wave (720 steps) | Zero crashes, deferred during high CI, dispatched during low CI | 20/20 tasks dispatched cleanly without exceptions | **PASS** |
| Monotonically Increasing Carbon (210 to 1210 $\text{gCO}_2\text{e}$) | Zero futile deferrals, 100% immediate dispatch | 10/10 tasks dispatched at $t=0$, 0 deferrals | **PASS** |
| Heterogeneous Cluster (8 nodes, 4 regions, CPU/Mem asymmetry) | Region filtering, resource fit, deterministic candidate selection | Multi-region placed, alien region queued as `WAIT_CAPACITY` | **PASS** |
| Virtual Allocation Isolation | Prevent concurrent oversubscription during single tick | Candidate allocations bounded, physical node unmutated | **PASS** |
| Simultaneous Deadline Cliff (200 tasks urgent at $t=45\text{s}$) | Highest priority first via `FORCE_RUN`, remaining queued | 10 priority-9 tasks placed, 190 queued as `WAIT_CAPACITY` | **PASS** |
| Progressive Cliff Drainage (19 release cycles) | Continuous event-driven drain without lost tasks or deadlocks | 200/200 tasks drained to completion | **PASS** |
| Negative Slack Handling ($rem\_slack = -20\text{s}$) | Treat as urgent ($tier=0$), dispatch via `FORCE_RUN` | Dispatched via `FORCE_RUN`, slack recorded in audit | **PASS** |
| Unbound Schedulers & Empty Cluster | Graceful empty return or `WAIT_CAPACITY` without exceptions | Handled gracefully (no exceptions) | **PASS** |
| Scale Stress (1,000 nodes $\times$ 1,000 tasks) | High performance execution ($< 2.0\text{s}$) | Completed in 0.368s | **PASS** |
| Fractional Multi-Resource Packing (3 $\times$ 0.333333333333) | Fit within $10^{-6}$ epsilon, reject 4th task | 3 placed, 4th rejected | **PASS** |
| Decision Record Serialization | Flat dictionary with all 13 required keys | All 13 keys present and correctly mapped | **PASS** |

---

## Unchallenged Areas

1. **Preemption & Task Eviction**: Clouds may support preemption for spot instances; however, Milestone 1C explicitly models non-preemptible cloud workloads per AGENTS.md §15.
2. **Network Topology & Storage I/O**: Schedulers abstract network switch contention and disk bandwidth in Milestone 1, focusing on vCPU, Memory GB, and grid carbon.
3. **SimPy Discrete-Event Dispatch Loop**: Full end-to-end event loops involving SimPy processes and real-time telemetry will be evaluated during Milestone 1D.

---

## Conclusion & Verdict

**VERDICT: APPROVE**

Milestone 1C (Schedulers: `BaseScheduler`, `FCFSScheduler`, `ThresholdScheduler`) is robust, deterministic, mathematically sound, and fully verified against pathological and adversarial inputs.
