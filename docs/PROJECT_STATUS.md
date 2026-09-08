# Project Status: Carbon-Aware Cloud Resource Scheduling Platform

**Current Phase:** Milestone 2 (Real Data Pipeline) - COMPLETE
**Last Updated:** 2026-09-08

## Completed Milestones
* **M0: Project Skeleton & Tooling**
  * Repository initialized, uv configured, tests/linting hooked up.
  * AGENTS.md rulebook created.
* **M1: Core Vertical Slice**
  * Domain models (Task, Node, Cluster, CarbonTrace) implemented and tested.
  * Energy/Carbon Integrators (Power curve, kWh integration, emissions) validated.
  * Schedulers (FCFS, Threshold) passing unit tests.
  * SimPy engine and Telemetry loop written and validated.
  * Synthetic trace generator and matplotlib visualizer working.
  * CLI (`uv run carbon-sim`) works E2E yielding CSVs and Plots.
* **M2: Real Data Pipeline**
  * Live NESO GB grid integration via `/intensity/date` API endpoint.
  * Offline NESO dataset caching via `scripts/fetch_neso_carbon.py`.
  * Azure Public Dataset VM Traces v2 processor (`scripts/process_azure_traces.py`).
  * Normalization logic explicitly accounts for assumed GB region mapping and generates synthetic SLAs.
  * CLI updated to parse `source: "neso_api"` / `"neso_file"` and `dataset_type: "azure_vm"`.

## Testing & Quality
* 141 tests passing (Unit + E2E).
* Test coverage is >85% across all core modules.
* `ruff` linting and formatting are 100% clean.
* No mock data fabricated for telemetry; strict separation maintained.

## Next Up
* **M3: Research Experiments Matrix** (Adaptive thresholds, Slack Sweeps, Comparative baselines).
