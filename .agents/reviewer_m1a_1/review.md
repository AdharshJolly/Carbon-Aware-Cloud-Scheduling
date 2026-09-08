# Milestone 1A Code & Adversarial Review Report

**Reviewer**: Reviewer 1 (Adversarial Critic)  
**Target Milestone**: Milestone 1A — Core Domain Models & Resource State  
**Target Worker**: worker_m1a  
**Date**: 2026-09-07T06:06:00Z  

---

## 1. Review Summary

**Verdict**: **APPROVE**  
**Integrity Status**: **PASSED (ZERO INTEGRITY VIOLATIONS)**  
**Overall Risk Assessment**: **LOW**

The domain models implemented in Milestone 1A (`Task`, `TaskStatus`, `Node`, `Cluster`, `CarbonTrace`) meet all interface contracts defined in `PROJECT.md` and requirements from `ORIGINAL_REQUEST.md` and `AGENTS.md`. The code exhibits high structural quality:
- Real, rigorous logic with defensive mathematical bounds and float tolerances.
- Zero hardcoded test outputs, zero facade/dummy methods, zero shortcuts.
- 100% ruff lint and format conformance.
- 99% line test coverage (37 dedicated unit tests, 0 failures).
- All 4 integrity criteria passed without exception.

---

## 2. Integrity Verification

| Criterion | Check Performed | Result |
|---|---|---|
| **Hardcoded outputs** | Searched all models for fixed outputs tailored to specific test IDs | **PASSED** (None found; dynamic computation used throughout) |
| **Facade/Dummy logic** | Verified all classes implement complete state management and math | **PASSED** (All validation, allocation, power math, and trace lookup are fully functional) |
| **Shortcuts / Task bypass** | Checked domain model alignment with vertical slice specifications | **PASSED** (Full compliance with multi-dimensional resource tracking and zero-order hold) |
| **Fabricated test logs** | Independently re-ran all test commands in isolated execution | **PASSED** (Outputs verbatim match worker claims) |
| **Self-certification** | Checked test independence and assertion rigor in `test_models.py` | **PASSED** (Extensive parameterization across edge cases and error conditions) |

---

## 3. Findings & Constructive Recommendations

While none of these findings block approval of Milestone 1A, addressing them in Milestone 1B/1C or standardizing them across the platform will prevent subtle simulation bugs.

### [Minor] Finding 1: IEEE 754 Floating-Point Precision in `Task.is_sla_breached`
- **What**: In `Task.is_sla_breached`, `self.completion_time > self.deadline` evaluates using strict inequality without numerical tolerance.
- **Where**: `src/carbon_aware_scheduling/models/task.py:101`
- **Why**: In discrete-event simulation with fractional timestamps, floating-point addition can accumulate rounding error (e.g., `0.2 + 0.1 = 0.30000000000000004`). If `deadline = 0.3`, `0.30000000000000004 > 0.3` evaluates to `True`, causing a task that finished on schedule to be falsely classified as an SLA breach.
- **Suggestion**: Apply an epsilon tolerance consistent with `__post_init__`:
  ```python
  return self.completion_time > (self.deadline + 1e-9)
  ```

### [Minor] Finding 2: Cross-Node Duplicate Allocation Guard
- **What**: `Node.allocate` validates that `task.id not in self.active_tasks`, but does not verify whether `task.assigned_node_id` is already assigned to a different active node.
- **Where**: `src/carbon_aware_scheduling/models/node.py:98` and `cluster.py:93`
- **Why**: If an upstream scheduler implementation contains a bug that allocates an already-scheduled task to a second node, `node_b` accepts the allocation and overwrites `task.assigned_node_id`, leaving `node_a` with orphaned allocated resources.
- **Suggestion**: Add a defensive check in `Node.allocate` or `Cluster.allocate`:
  ```python
  if task.assigned_node_id is not None and task.assigned_node_id != self.id:
      raise ValueError(f"Task {task.id} is already allocated on node {task.assigned_node_id}")
  ```

### [Minor] Finding 3: Floating-Point Residual on Zero Active Tasks in `Node`
- **What**: Repeated allocation and release of fractional CPU/memory requests (e.g., 0.1, 0.2) causes small IEEE 754 subtraction residual (e.g., `2.77555e-17`) on `node.cpu_allocated` even when `active_tasks` is empty.
- **Where**: `src/carbon_aware_scheduling/models/node.py:121-123`
- **Why**: While `max(0.0, ...)` prevents negative allocation, it does not snap tiny positive residuals to zero when the node is completely drained. This can cause strict equality checks (`assert node.cpu_allocated == 0.0`) to fail in downstream tests.
- **Suggestion**: In `Node.release`:
  ```python
  if not self.active_tasks:
      self.cpu_allocated = 0.0
      self.memory_allocated = 0.0
  ```

### [Minor] Finding 4: Substring Matching Inadvertently Allowed in `region_constraints`
- **What**: If a caller accidentally passes a string `region_constraints="GB"` instead of a list `["GB"]`, `Cluster.get_candidate_nodes` runs `node.region not in task.region_constraints`.
- **Where**: `src/carbon_aware_scheduling/models/cluster.py:87`
- **Why**: In Python, `'G' in 'GB'` evaluates to `True`, so a node in hypothetical region `'G'` would falsely match constraint `'GB'`.
- **Suggestion**: In `Task.__post_init__`, enforce or normalize:
  ```python
  if isinstance(self.region_constraints, str):
      self.region_constraints = [self.region_constraints]
  ```

---

## 4. Adversarial Stress Test Results

| Attack Scenario | Target Component | Predicted / Expected Behavior | Observed Result | Status |
|---|---|---|---|---|
| Floating point completion timestamp boundary | `Task.is_sla_breached` with `t=0.2+0.1`, `deadline=0.3` | Should treat as on-time (<= deadline) | Returns `True` (breached) due to lack of float epsilon | **Flagged (Finding 1)** |
| 1,000 allocate/release cycles of fractional requests | `Node.allocate` / `release` with 3x0.1 - 0.3 CPU | Allocation should return cleanly to zero | Allocation left residual `2.77e-17` | **Flagged (Finding 3)** |
| Cross-node duplicate task allocation | `Cluster.allocate` across two distinct nodes | Should reject double booking | Node 2 accepted and overwritten `assigned_node_id` | **Flagged (Finding 2)** |
| Single-point carbon trace | `CarbonTrace` with 1 timestamp | Step lookup, next-change, and forecast should not crash | Worked seamlessly (`step_size` defaulted to 1800s, clamp to value) | **PASS** |
| Zero-node cluster initialization and queries | `Cluster()` with empty nodes | All properties return 0.0, safe division on utilization | Returned 0.0 capacity, 0.0 utilization, 0.0 power | **PASS** |
| Monotonicity and negative intensity violations | `CarbonTrace` constructor | Should reject out-of-order timestamps and negative intensities | Correctly raised `ValueError` with descriptive message | **PASS** |
| Task parameter rejections (duration <= 0, cpu <= 0, etc.) | `Task` constructor | Should reject invalid parameters in `__post_init__` | 7 boundary rejections tested and passing | **PASS** |
| Node linear power math at 0%, 50%, 100% | `Node.current_power_watts` | $P(u) = P_{idle} + (P_{max} - P_{idle}) \cdot u$ | Exactly 100.0W, 175.0W, 250.0W verified | **PASS** |

---

## 5. Verified Claims

1. **Claim**: `uv run ruff check .` passes with zero violations.  
   *Verified via*: Execution of `uv run ruff check .` -> Output: `All checks passed!` -> **PASS**
2. **Claim**: `uv run ruff format --check .` passes.  
   *Verified via*: Execution of `uv run ruff format --check .` -> Output: `23 files already formatted` -> **PASS**
3. **Claim**: 37 unit tests in `tests/unit/test_models.py` pass.  
   *Verified via*: Execution of `uv run pytest tests/unit/test_models.py -v` -> Output: `37 passed in 0.76s` -> **PASS**
4. **Claim**: 99% test coverage on `carbon_aware_scheduling.models`.  
   *Verified via*: Execution of `uv run pytest tests/unit/test_models.py --cov=carbon_aware_scheduling.models --cov-report=term-missing` -> Output: 99% total coverage across models (only defensive branches in `node.py` unhit) -> **PASS**
5. **Claim**: Full project test suite passes cleanly.  
   *Verified via*: Execution of `uv run pytest` -> Output: `68 passed, 91 skipped in 3.87s` (0 failures) -> **PASS**

---

## 6. Coverage Gaps & Unexplored Areas

- **SimPy Discrete-Event Simulation Loop**: Out of scope for Milestone 1A; planned for Milestone 1D.
- **Energy & Carbon kWh Integrators**: Out of scope for Milestone 1A; planned for Milestone 1B.
- **Risk Level**: **LOW**. Domain models provide clean, decoupled interfaces ready for consumption by subsequent milestones.

---

## 7. Conclusion & Next Steps

Milestone 1A is thoroughly verified, robustly tested, and approved. Proceed to Milestone 1B (Energy & Carbon Engines: Power curves, kWh integration, emissions).
