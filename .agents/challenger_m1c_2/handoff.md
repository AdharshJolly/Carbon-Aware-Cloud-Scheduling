# Milestone 1C (Schedulers) Empirical Challenge Handoff Report

**Agent**: `challenger_m1c_2`  
**Roles**: Critic, Specialist  
**Milestone**: Milestone 1C (Schedulers: BaseScheduler, FCFSScheduler, ThresholdScheduler)  
**Date**: 2026-09-08  
**Workspace Root**: `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling`  
**Target Files Evaluated**:
- `src/carbon_aware_scheduling/scheduler/base.py`
- `src/carbon_aware_scheduling/scheduler/fcfs.py`
- `src/carbon_aware_scheduling/scheduler/threshold.py`
- `src/carbon_aware_scheduling/scheduler/__init__.py`
- `tests/unit/test_schedulers.py`
- `scripts/verify_m1c_stress.py`

---

## 1. Observation

1. **Test Suite Execution & Regression Checks**:
   - `uv run pytest tests/unit/test_schedulers.py -v`:
     `40 passed in 0.20s` (100% pass rate).
   - `uv run pytest tests/unit/ -v`:
     `112 passed in 0.90s` (100% pass rate across domain models, energy engine, and schedulers).
   - `uv run pytest`:
     `138 passed, 91 skipped in 1.36s` (0 failures, 91 skipped e2e placeholders preserved for M1D/M1F).
   - `uv run pytest --cov=carbon_aware_scheduling.scheduler --cov-report=term-missing tests/unit/test_schedulers.py`:
     Achieved 97% line coverage across the `carbon_aware_scheduling.scheduler` subsystem (269/278 statements).
   - `uv run ruff check .`:
     `All checks passed!` (0 lint errors across entire repository).
   - `uv run ruff format --check .`:
     `32 files already formatted` (0 formatting diffs).

2. **Empirical Adversarial Stress Suite (`scripts/verify_m1c_stress.py`) Execution**:
   - Command: `uv run python scripts/verify_m1c_stress.py`
   - Exit code: `0`
   - Output log:
     ```
     =================================================================
        Milestone 1C Schedulers: Empirical Adversarial Stress Suite   
     =================================================================

     --- [Challenge 1] Rapidly Oscillating Carbon Intensity ---
       [Pass] Rapid oscillation: square wave deferred and dispatched cleanly; sinusoidal test dispatched 20/20 tasks without exceptions.

     --- [Challenge 2] Monotonically Increasing Carbon (No Futile Deferral) ---
       [Pass] Monotonically increasing carbon: all 10 tasks dispatched at t=0 with 0 futile deferrals. Audit reason confirmed: 'CI > threshold but no cleaner window found in forecast; dispatched'.

     --- [Challenge 3] Heterogeneous Cluster with Regional Constraints ---
       [Pass] Heterogeneous cluster: multi-region matching (4 placed), alien region and oversized tasks gracefully queued as WAIT_CAPACITY, virtual reservations strictly prevent oversubscription.

     --- [Challenge 4] Simultaneous Deadline Cliff ---
       [Pass] Simultaneous deadline cliff: 200 tasks urgent at t=45.0s. 10 highest-priority tasks dispatched via FORCE_RUN, 190 queued as WAIT_CAPACITY. Queue fully and safely drained across 19 release cycles without deadlocks.

     --- [Challenge 5] Pathological & Boundary Conditions ---
       [Pass] Pathological conditions: negative slack handled cleanly with FORCE_RUN; unbound schedulers and empty clusters handled without exceptions; 1,000 nodes x 1,000 tasks scheduled in 0.368s (< 2.0s).

     --- [Challenge 6] Numerical Invariants & Floating-Point Boundaries ---
       [Pass] Numerical invariants: fractional 1/3 packing strictly verified, repeated evaluation is idempotent, max_deferral=0 clamp verified, decision serialization contains all 13 required audit keys.

     =================================================================
        ALL EMPIRICAL ADVERSARIAL STRESS TESTS PASSED SUCCESSFULLY!   
     =================================================================
     ```

3. **Detailed Observations per Adversarial Challenge**:
   - **Challenge 1 (Rapid Carbon Oscillation)**: Tested a 120-interval square wave alternating between 450 and 80 $\text{gCO}_2\text{e}/\text{kWh}$ every 30s. At $t=0$ (dirty interval), `ThresholdScheduler` deferred to $t=30\text{s}$ (the trough), recording `action=DEFER` with `selected_execution_time=30.0` and `deferral_duration=30.0`. Next wakeup time was accurately scheduled for $t=30.0\text{s}$. At $t=30.0\text{s}$, the task was immediately placed on `node-1`. Conversely, `FCFSScheduler` dispatched immediately at $t=0$, remaining 100% carbon-agnostic. A 720-step continuous sinusoidal wave dispatched 20/20 mixed tasks without error.
   - **Challenge 2 (Monotonically Increasing Carbon)**: Tested a strictly increasing ramp ($210 \to 1,210 \text{gCO}_2\text{e}/\text{kWh}$, all $> threshold$). 10 delay-tolerant tasks with slacks up to 800s were submitted. `_find_lower_ci_slot` returned `(False, current_time, current_ci)`. All 10 tasks were dispatched immediately at $t=0$ with 0 deferrals (`deferral_count == 0`), confirming that futile deferral is strictly prevented.
   - **Challenge 3 (Heterogeneous Cluster & Regional Constraints)**: Tested an 8-node cluster across 4 regions (`UK-South`, `UK-North`, `EU-West`, `US-East`) with diverse CPU/RAM capacities. Verified deterministic node sorting by alphabetical `node.id`. Tasks requesting alien regions (`AP-South`) or oversized resources (128 CPU) gracefully queued with `action=WAIT_CAPACITY` and never raised unhandled exceptions.
   - **Challenge 4 (Simultaneous Deadline Cliff)**: Tested 200 tasks arriving at $t=0$ (duration 60s, deadline 120s, priority 0..9) on a 10-node cluster under dirty grid conditions ($500 \text{gCO}_2\text{e}/\text{kWh}$). At $t=45\text{s}$, remaining slack reached $15\text{s} == urgency\_threshold$, causing all 200 tasks to become urgent simultaneously. Exactly 10 tasks were placed with `action=FORCE_RUN`, all possessing the highest priority (priority 9). The remaining 190 tasks remained in `self.queue` with `action=WAIT_CAPACITY` and reason containing `"FORCE_RUN pending: insufficient cluster capacity"`. Progressive release drained all 200 tasks across 19 execution batches without deadlocks.
   - **Challenge 5 (Pathological Inputs & Scale)**: Tasks with negative remaining slack (evaluated at $t > deadline - duration$) were correctly classified as urgent ($tier=0$) and dispatched via `FORCE_RUN`. Unbound schedulers and empty clusters returned empty lists or recorded `WAIT_CAPACITY` cleanly. A cluster of 1,000 nodes and 1,000 tasks executed in 0.368s.
   - **Challenge 6 (Numerical Invariants & Allocation Lifecycle)**: Verified fractional packing of 3 tasks each requesting $1/3$ CPU and $1/3$ Memory on a 1.0/1.0 node within $10^{-6}$ epsilon. Verified the non-destructive scheduling contract: physical node allocation remained 0.0 before commitment; after caller commitment, subsequent schedule calls correctly recognized capacity exhaustion. `SchedulingDecision.to_dict()` produced all 13 required audit keys.

---

## 2. Logic Chain

1. **Policy-Independent Architecture**: `BaseScheduler` provides a clean separation of concerns. Schedulers only calculate placements and wakeups; they do not mutate physical node state, preserving the discrete-event lifecycle for the upcoming SimPy engine (Milestone 1D).
2. **Empirical Robustness under Extreme Carbon Dynamics**:
   - In oscillating regimes, `ThresholdScheduler` reliably identifies future troughs within feasible slack windows and wakes up on time to exploit clean energy.
   - In monotonic ramps, `ThresholdScheduler` suppresses futile delays by recognizing that future slots are dirtier, immediately dispatching work-conservingly.
   - In baseline mode, `FCFSScheduler` ignores carbon entirely, ensuring clean benchmarking against carbon-aware policies.
3. **Safety against SLA Deadline Violations**:
   - The two-tier sorting discipline (`tier 0` urgent, `tier 1` delay-intolerant, `tier 2` delay-tolerant) guarantees that tasks approaching the urgency threshold are prioritized ahead of all other tasks.
   - When multiple tasks hit the deadline cliff simultaneously, priority tie-breaking and deterministic sorting allocate available nodes to the highest priority jobs, while remaining jobs wait without error or state corruption.
4. **Physical and Numerical Invariants**:
   - Multi-dimensional resource packing (CPU and Memory) operates within strict tolerances ($1\times 10^{-6}$).
   - Regional filtering isolates datacenter constraints accurately.
   - Large-scale simulations (1,000 nodes $\times$ 1,000 tasks) run in 0.368s, well within the sub-second university project benchmark.
5. **Quality & Standard Compliance**: All 112 unit tests pass, 0 lint warnings exist across the entire codebase, and all files comply with `ruff format`.

---

## 3. Caveats

1. **Preemption Abstracted**: Schedulers do not preempt or evict running tasks. Once allocated by the simulator, tasks execute non-preemptibly per AGENTS.md §15.
2. **Caller Allocation Responsibility**: Because `schedule_queue` adheres to the non-destructive scheduling discipline via virtual allocations, the calling simulation engine (Milestone 1D) is strictly responsible for invoking `node.allocate(task)` when launching placed tasks and `node.release(task)` upon task completion.
3. **Downstream SimPy Integration**: Full discrete-event loop integration and telemetry monitoring belong to Milestone 1D and were not evaluated here.

---

## 4. Conclusion

**VERDICT: APPROVE**

Milestone 1C (Schedulers: `BaseScheduler`, `FCFSScheduler`, `ThresholdScheduler`) is empirically verified, resilient under pathological inputs, mathematically correct, and completely ready to proceed to Milestone 1D (SimPy Simulation Engine).

---

## 5. Verification Method

To independently reproduce all empirical verification results:

```powershell
# 1. Execute the empirical adversarial stress suite (6 challenge suites)
uv run python scripts/verify_m1c_stress.py

# 2. Run the scheduler unit test suite with verbose output
uv run pytest tests/unit/test_schedulers.py -v

# 3. Run all unit tests across the entire repository
uv run pytest tests/unit/ -v

# 4. Verify scheduler test coverage (>= 90% required; 97% achieved)
uv run pytest --cov=carbon_aware_scheduling.scheduler --cov-report=term-missing tests/unit/test_schedulers.py

# 5. Verify full test suite
uv run pytest

# 6. Verify zero lint errors or warnings
uv run ruff check .

# 7. Verify formatting compliance
uv run ruff format --check .
```
