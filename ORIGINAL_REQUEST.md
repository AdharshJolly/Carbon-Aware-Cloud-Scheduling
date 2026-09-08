# Original User Request

## 2026-09-07T05:23:30Z

Build a complete, working, demonstrable, and maintainable carbon-aware cloud resource scheduling platform using SimPy, prioritizing project delivery over immediate research novelty, designed to eventually support rigorous research studies.

Working directory: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling
Integrity mode: development
Requested team: Full team (for a major bootstrap and implementation campaign)

## Requirements

### R1. Phase 0 Discovery & Project Skeleton
Perform discovery based on the provided SSOT (`Carbon_Aware_Scheduling.docx`). Establish the repository structure, environment setup (Python 3.11+, uv), and create foundational documentation including `AGENTS.md`, `PROJECT_STATUS.md`, and workspace agent/skill definitions. 

### R2. First Vertical Slice implementation
Implement the core domain model and a discrete-event simulator using `SimPy`. Implement a carbon-agnostic baseline (FCFS) and a Threshold carbon-aware policy. Validate this entire pipeline (workload → scheduler → simulator → energy → carbon → evaluation → result) using a small, synthetic demo dataset before integrating real data.

### R3. Data Pipeline & Evaluation Engine
Build a reproducible data pipeline for Azure VM traces and NESO carbon intensity data. Build a common evaluation engine that calculates Carbon (total CO2e, savings), Performance (SLA violations, delays), and Cost metrics, ensuring all policies are evaluated consistently.

### R4. Strict Adherence to Project Rules
Follow the "PROJECT-FIRST DEVELOPMENT PHILOSOPHY". Do not advance to subsequent phases without passing defined Quality Gates. Maintain strict separation between raw data, normalized workloads, simulation state, and results. Ensure all experiments are configuration-driven and reproducible.

## Acceptance Criteria

### Bootstrap & Environment
- [ ] Environment setup (Python 3.11+, uv) is fully documented.
- [ ] Repository structure is clean and separates concerns (data, src, scripts, configs, etc.).
- [ ] `AGENTS.md` exists, is comprehensive, and reflects current project commands.
- [ ] Project-specific agents and skills are defined in `.agents/`.

### Core Simulation & Schedulers
- [ ] A small synthetic demo dataset exists and can run end-to-end.
- [ ] The SimPy discrete-event simulator executes workloads deterministically.
- [ ] FCFS scheduler works as a carbon-agnostic baseline.
- [ ] Threshold carbon-aware scheduler works and logs scheduling decisions.
- [ ] Energy and carbon calculations pass numerical validation tests.

### Evaluation & Reproducibility
- [ ] Evaluation engine produces required metrics (Carbon, Performance, Cost).
- [ ] Visualizations are generated programmatically from machine-readable results.
- [ ] Complete demo pipeline runs seamlessly from configuration.
- [ ] All required tests (Unit, Integration, Regression, Edge Cases) pass.

---

## Detailed Specification & Non-Negotiable Constraints

Below is the master specification and final constraints provided by the user. You MUST adhere to these strictly.

1. PROJECT-FIRST
The primary objective is to deliver a complete, working university project first. Research extensions must not delay or destabilize the core project.

2. DO NOT SKIP DISCOVERY
Before major implementation, inspect the repository, environment, SSOT, available datasets, and existing files. Verify assumptions rather than guessing.

3. AGENTS.md IS THE PERSISTENT PROJECT RULEBOOK
Create and maintain a comprehensive root-level AGENTS.md.
It must contain:
- project purpose
- architecture
- current project phase
- repository conventions
- setup/install commands
- test commands
- lint/format commands
- build/run commands
- data-processing commands
- experiment commands
- Docker commands where applicable
- coding rules
- testing requirements
- important assumptions
- known limitations
- quality gates
- agent workflow/handoff rules

Every agent must treat AGENTS.md as mandatory project instructions.
Whenever commands, architecture, conventions, or workflows change, update AGENTS.md.

Do not create fictional commands in AGENTS.md. Only document commands that actually work in the repository.

4. SSOT MUST REMAIN THE SOURCE OF TRUTH
Use Carbon_Aware_Scheduling.docx as the authoritative project specification.
Do not silently change its scope, assumptions, priorities, datasets, or architecture.

5. BUILD A VERTICAL SLICE FIRST
Before large-scale real-data processing, prove the architecture end-to-end using a small synthetic dataset:

workload
→ scheduler
→ simulator
→ energy
→ carbon
→ evaluation
→ results

The vertical slice must support both:
- FCFS baseline
- Threshold carbon-aware scheduling

It must produce actual metrics and at least basic visualizations.

6. MULTI-AGENT WORK MUST HAVE CLEAR OWNERSHIP
Use specialized agents for:
- architecture
- data engineering
- simulation
- scheduling
- energy/carbon modelling
- testing/verification
- reproducibility
- documentation
- research methodology review

Do not let multiple agents simultaneously modify the same critical files without coordination.

Every agent handoff must include:
- what was changed
- files affected
- tests run
- test results
- known issues
- next action

7. TEST BEFORE CLAIMING COMPLETION
"It runs" is not sufficient.
Every major component must have appropriate unit/integration/regression tests.

Do not mark a milestone complete if its quality gate has not passed.

8. NO FABRICATION
Never invent:
- dataset fields
- geographic metadata
- SLA/deadline observations
- power measurements
- carbon measurements
- experiment results

If something is unavailable, document the limitation and design around it explicitly.

In particular:
- Azure geographic metadata must be verified rather than assumed.
- Synthetic deadlines must remain clearly labelled as synthetic.
- Power consumption must be modelled as estimated unless actual telemetry exists.

9. KEEP THE CORE ARCHITECTURE POLICY-INDEPENDENT
FCFS and Threshold must use the same:
- workload representation
- simulator
- energy model
- carbon model
- evaluation engine

Do not create separate simulation pipelines for different schedulers.

10. REPRODUCIBILITY
All meaningful runs must be configuration-driven.
Do not rely on manual spreadsheet calculations or manually edited result files.

Every experiment/run should preserve:
- configuration
- random seed where applicable
- input/data version
- generated metrics
- scheduler decisions/logs
- relevant metadata

11. RESEARCH OBJECTIVES SHOULD BE PRESERVED, NOT PRIORITIZED OVER DELIVERY
While implementing the project, identify opportunities that naturally support the eventual research goals:
- carbon reduction
- forecast uncertainty
- workload flexibility
- carbon/SLA/delay/cost trade-offs
- scheduler robustness

Record these opportunities, but do not expand the implementation scope unnecessarily.

12. DO NOT ADD AI/ML JUST FOR THE SAKE OF IT
Do not introduce machine learning, reinforcement learning, LLMs, or other unnecessary technologies unless a later, explicitly justified requirement calls for them.

13. DO NOT START STRETCH GOALS YET
Do not implement:
- Kubernetes
- dashboard
- secondary datasets

until the core project is working and validated.

Only one stretch goal may eventually be selected.

14. MAINTAIN PROJECT STATUS
Continuously maintain:
docs/PROJECT_STATUS.md

It must clearly state:
- current phase
- completed work
- active work
- blocked work
- known issues
- next milestone
- research opportunities
- validation status

15. FIRST MILESTONE
The first milestone should be:

"CORE PROJECT VERTICAL SLICE COMPLETE"

Definition of Done:
- project environment works
- repository structure exists
- AGENTS.md exists
- agents/skills are configured
- domain models exist
- synthetic demo dataset exists
- simulator works
- FCFS works
- Threshold works
- energy model works
- carbon calculation works
- evaluation works
- basic plots work
- tests pass
- complete demo can be run from documented commands

Only after this milestone passes should the team proceed aggressively into the real Azure + NESO pipeline.

16. IMPORTANT
Do not stop merely because the initial architecture is complete.
After discovery and planning, proceed into implementation automatically according to the approved milestones.

However, if you encounter a genuinely blocking ambiguity that materially affects architecture or data validity, document it clearly in PROJECT_STATUS.md and surface it before making an irreversible assumption.

Proceed with the full multi-agent bootstrap now.

At the end of the initial bootstrap, provide:
- agents created
- skills created
- files created/modified
- architecture established
- commands established
- tests completed
- quality gates passed
- current project status
- blockers
- next milestone

## 2026-09-08T03:24:53Z

You are resuming a partially-completed university project build. The project is a Carbon-Aware Cloud Resource Scheduling Platform using SimPy.

Working directory: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling
Integrity mode: development

## CURRENT STATE (verified by running pytest)

The following milestones are COMPLETE and MUST NOT be touched or rewritten:
- M0: Repository scaffold, AGENTS.md, pyproject.toml, configs, tests structure — DONE
- M1A: Core domain models (task.py, node.py, cluster.py, carbon_trace.py in src/carbon_aware_scheduling/models/) — DONE (35 unit tests passing)
- M1B: Energy & Carbon engines (power_model.py, carbon_calc.py in src/carbon_aware_scheduling/energy/) — DONE (30 unit tests passing)

Current test run: 98 passed, 91 skipped (e2e stubs). All ruff checks pass.

## WHAT REMAINS — implement these in order, do NOT skip ahead:

### Milestone 1C: Schedulers
Implement in `src/carbon_aware_scheduling/scheduler/`:
1. `base.py` — Abstract `BaseScheduler` with a policy-independent interface. Every scheduler receives: pending tasks, current simulation time, current ClusterState, CarbonTrace. Returns a scheduling decision.
2. `fcfs.py` — `FCFSScheduler` (carbon-agnostic, first-come first-served by arrival_time, subject to resource availability)
3. `threshold.py` — `ThresholdScheduler` (defer delay-tolerant tasks when CI > configurable threshold AND a lower-CI feasible slot exists AND job can still meet deadline; force-run if deadline urgency requires it). Must log: current CI, threshold, selected execution time, deferral duration, deadline, decision reason.
4. Unit tests in `tests/unit/test_schedulers.py` — cover FCFS ordering, threshold deferral logic, force-run on deadline, resource-constrained decisions, edge cases.

### Milestone 1D: SimPy Simulation Engine
Implement in `src/carbon_aware_scheduling/simulation/`:
1. `engine.py` — Discrete-event SimPy simulation. Models: workload arrival, resource allocation/release, scheduling decisions, execution, completion, deadline evaluation, energy/carbon tracking per interval. Must be deterministic given same input + seed.
2. `monitor.py` — Telemetry monitor: records per-timestep node power, energy, emissions, allocation state. Writes to structured logs.
3. Must be 100% policy-independent — scheduler is injected, not hardcoded.
4. Unit + integration tests.

### Milestone 1E: Synthetic Data Generator, Evaluation Engine, Visualizations, CLI
1. `src/carbon_aware_scheduling/data/synthetic.py` — Deterministic synthetic workload generator (configurable: n_tasks, seed, CPU/mem distributions, arrival rate, deadline slack distribution). Output: list of Task objects.
2. `src/carbon_aware_scheduling/data/carbon_synthetic.py` — Deterministic synthetic carbon intensity timeseries generator (configurable: duration_hours, seed, base CI, variation pattern). Output: CarbonTrace.
3. `src/carbon_aware_scheduling/evaluation/engine.py` — Common evaluation engine consuming simulation results. Calculates:
   - Carbon: total CO2e, carbon savings %, carbon savings grams vs baseline
   - Performance: SLA violation rate %, avg wait time, avg deferral time, makespan
   - Cost: compute-hours proxy
   ALL policies evaluated using IDENTICAL engine — no per-scheduler metrics logic.
4. `src/carbon_aware_scheduling/evaluation/visualizations.py` — Headless matplotlib plots: carbon timeline, FCFS vs Threshold emissions bar, SLA violation comparison, average delay comparison, carbon savings comparison, carbon vs SLA trade-off scatter. All saved to `results/` dir.
5. Update `src/carbon_aware_scheduling/cli.py` — Full working CLI that reads `configs/default.yaml`, runs both FCFS and Threshold through the same simulator, writes metrics CSV + scheduler log CSV + carbon timeseries CSV + plots to `results/<run_id>/`.
6. Update `configs/default.yaml` with all required parameters: n_tasks, seed, simulation duration, node specs, threshold, deadline slack, output dir.
7. Unit + integration tests for all of the above.

### Milestone 1F: End-to-End Vertical Slice Verification
1. Run the full demo pipeline: `uv run carbon-sim --config configs/default.yaml`
2. Verify it produces metrics.csv, job_results.csv, scheduler_log.csv, carbon_timeseries.csv, and plots/ in results/demo/
3. Fix the 91 skipped e2e tests — they should now pass with real implementation in place.
4. Run `uv run pytest` — ALL tests must pass (0 skipped that aren't explicitly marked as requiring real external data).
5. Run `uv run ruff check .` and `uv run ruff format --check .` — zero violations.
6. Update `docs/PROJECT_STATUS.md` to reflect Milestone 1 COMPLETE.
7. Update `AGENTS.md` if any commands changed.

## NON-NEGOTIABLE CONSTRAINTS

1. Use the SAME workload representation, simulator, energy model, carbon model, and evaluation engine for BOTH FCFS and Threshold — no separate pipelines.
2. All runs must be configuration-driven (YAML). No hardcoded experiment parameters.
3. Every run must preserve: config, seed, metrics, scheduler decisions, metadata.
4. Synthetic deadlines must be clearly labelled as synthetic — never presented as observed data.
5. Power consumption must remain estimated (linear model) — never claimed as measured telemetry.
6. Do not invent dataset fields, geographic metadata, or experiment results.
7. No ML, RL, or AI/ML additions.
8. Do not implement Kubernetes, dashboards, or secondary datasets.
9. Test before claiming completion. "It runs" is not sufficient — unit, integration, and regression tests required.
10. Do not modify M0/M1A/M1B files unless fixing a genuine bug discovered during integration.

## ACCEPTANCE CRITERIA (must all be true before declaring done)

- [ ] `uv run carbon-sim --config configs/default.yaml` completes successfully end-to-end
- [ ] `results/demo/` (or configured output dir) contains: metrics.csv, job_results.csv, scheduler_log.csv, carbon_timeseries.csv, and plots/
- [ ] FCFS and Threshold both run and produce different carbon metrics (Threshold should show carbon savings)
- [ ] `uv run pytest` passes with 0 failures and minimal skips
- [ ] `uv run ruff check .` passes with 0 violations
- [ ] `docs/PROJECT_STATUS.md` is updated to reflect Milestone 1F COMPLETE
- [ ] AGENTS.md reflects all actual working commands

Proceed autonomously through M1C → M1D → M1E → M1F. Use the independent review/challenger pattern to verify each milestone before advancing. Report back when the full vertical slice is complete with a summary of: files created, tests passing, commands verified, and any issues encountered.

