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

## Accounting Fix (2026-12-14)
* Previously each task was charged its whole node's power at completion and carbon at its start-time intensity. Co-located tasks were double-charged and idle nodes were charged nothing, which produced fake "savings".
* Now `SimulationEngine` integrates energy and carbon exactly between events, split at carbon-intensity changes. Idle energy is cluster-level; dynamic energy is attributed to tasks by vCPU share. Total = idle + dynamic. Pinned by `tests/regression/test_accounting.py`.
* **Corrected demo result** (`configs/default.yaml`, synthetic data, 30 tasks, 4 nodes): FCFS 2342.0 gCO2e vs Threshold 2310.7 gCO2e = **1.3% savings** at identical energy (10.43 kWh). The earlier 18.24% figure was an accounting artifact and must not be cited.
* Remaining known issues: the forecast is a perfect-foresight oracle (reads the actuals); (fixed: `deferral_count` now counts once per deferral episode, forecast_min demo avg 6.07 -> 0.47); Azure `unknown` VM category is treated as delay-tolerant.

## Optimality Bound (2026-12-14)
* `evaluation/optimal.py` computes an exact offline LOWER BOUND on dynamic carbon (perfect knowledge of the trace, capacity ignored). Run: `uv run python scripts/optimality_gap.py --config configs/default.yaml`.
* Demo result: dynamic carbon is only ~9% of total (221.6 of 2342 g); idle nodes dominate. Threshold captures 71% of the shiftable saving (14.1% of 19.9% possible on dynamic carbon), but that is ~1.3% of total. With always-on nodes, shifting cannot move the total much; consolidation/power-down is the lever to test next.

## Forecast Realism (2026-12-14)
* `models/forecast.py`: schedulers can be bound to a `ForecastView` so lookahead uses a forecaster (perfect | noisy | diurnal | persistence) while accounting stays on actuals. Config: `scheduler.forecast: {type: noisy, sigma_base: 0.05, sigma_per_hour: 0.02}`. Noise parameters are assumptions, not measured NESO errors. Without a `forecast` key the old oracle behaviour remains.
* `uv run python scripts/forecast_sweep.py --config configs/default.yaml` (24 h synthetic demo): captured share of the shiftable saving is 71% oracle, 68% mild noise, 56% heavy noise. Diurnal shows 0% only because a 24 h run has no history; it needs a multi-day trace.

## Node Consolidation (2026-12-14)
* `SimulationEngine(power_management=PowerManagement(idle_timeout_seconds, wake_seconds, p_sleep_watts))`; config key `energy.power_management`. Idle nodes sleep after the timeout; a task placed on a sleeping node wakes it (node draws idle power, task starts after `wake_seconds`; dynamic power during wake is attributed to the waiting task). All three values are assumptions. First-fit placement already packs low-id nodes, so high-id nodes sleep. Pinned by `tests/regression/test_power_management.py`.
* `uv run python scripts/consolidation_compare.py --config configs/consolidation_demo.yaml` (24 h synthetic demo): always-on FCFS 2342 g; sleep FCFS 938 g (-59.9%); sleep Threshold 920 g (-60.7%). Sleeping nodes gives ~60%; carbon-aware shifting adds only ~0.8 points on top, and Threshold wakes nodes more often (13 vs 9). On this workload, infrastructure power management matters far more than carbon-aware timing.

## Real GB Data Run (2026-12-14)
* First run on real data: 14 days of NESO actuals (2026-11-01 to 2026-11-14, 672 half-hours, mean 191.6 g/kWh, range 84-279) fetched with `scripts/fetch_neso_carbon.py` into `data/processed/neso_carbon.parquet` (gitignored). Config: `configs/neso_2week.yaml` (400 SYNTHETIC tasks, 8 nodes, diurnal forecast, sleep enabled). Azure traces are still not downloaded.
* With the synthetic slack distribution (median 3 h), the offline bound allows only 3.0% dynamic-carbon savings. Threshold realises ~0.5% (diurnal forecast) and ~0.4% with a perfect forecast. The slack sweep (offline bound, delay-tolerant tasks, extra slack): +3 h 5.5%, +12 h 10.2%, +24 h 13.8%, +72 h 23.5%.
* Totals: always-on FCFS 79.8 kg; sleep FCFS 14.6 kg (-81.7%); sleep Threshold 14.58 kg. Carbon-aware shifting is invisible next to sleeping nodes at this slack.
* Takeaway: GB intensity varies little within a few hours (avg daily range ~70 g/kWh), so shifting only pays with day-scale slack or spatial shifting across regions. That is the case for step 3 (multi-region).

## Slack Sweep (2026-12-14)
`uv run python scripts/slack_sweep.py --config configs/neso_2week.yaml` (config keys `workload.slack_min_hours` / `slack_max_hours`, SYNTHETIC uniform slack; Threshold max deferral = max slack). Dynamic-carbon savings, real NESO 14 days:

| Max slack | Bound | Threshold + oracle | Threshold + diurnal |
|---|---|---|---|
| 6 h | 4.7% | 0.4% | 0.0% |
| 12 h | 8.0% | 1.4% | 0.0% |
| 24 h | 12.8% | 2.9% | 1.1% |
| 48 h | 17.1% | 4.0% | 2.1% |
| 72 h | 20.3% | 5.1% | 2.6% |

**ForecastMinScheduler** (`scheduler/forecast_min.py`, no fixed limit; starts each delay-tolerant task in the lowest mean-forecast-CI window inside its slack, 2% minimum improvement) on the same runs:

| Max slack | Bound | FMin + oracle | FMin + diurnal |
|---|---|---|---|
| 6 h | 4.7% | 1.0% | 0.6% |
| 12 h | 8.0% | 3.5% | 1.6% |
| 24 h | 12.8% | 7.0% | 3.1% |
| 48 h | 17.1% | 10.0% | 4.5% |
| 72 h | 20.3% | 12.2% | 5.4% |

It roughly doubles Threshold's savings (oracle: 5.1% to 12.2% at 72 h, about 60% of the bound) with 0% SLA violations. With the realistic diurnal forecast the gain is smaller (2.6% to 5.4%): forecast quality is now the limiting factor. The remaining gap to the bound is capacity contention (the bound ignores it) plus forecast error.

The fixed-limit Threshold policy captures only ~25% of the bound even with an oracle. Headroom exists for a smarter policy (e.g. forecast-minimum waiting). All values are dynamic carbon only; idle carbon is unaffected.

## Multi-Region Carbon Data (2026-12-14)
Key-less adapters (`data/grid_adapters.py`) for FR (ODRE eco2mix `taux_co2`, 15-min) and DK1/DK2 (Energi Data Service `CO2Emis`, 5-min), same schema as the NESO loader. Cloud region -> zone map: `data/mappings/cloud_region_to_zone.csv` (`data/region_map.py`); regions without a free adapter (IE, NL, SE) are marked `token` (Electricity Maps / ENTSO-E key needed) and are NOT fetched. Electricity Maps returned 401 without a token.

Real 2026-11-01..14 means (gCO2e/kWh): GB 191.6 (range 84-279), DK1 101.5 (28-195), FR 51.9 (17-88). Methodologies differ per source, so cross-grid gaps are indicative, not like-for-like. Spatial gap (GB vs FR ~3.7x) is much larger than GB's within-day swing, which is the case for spatial shifting. The engine is still single-region; multi-region placement is the next piece.

Commands: `uv run python scripts/fetch_grid_carbon.py --zone FR --start 2026-11-01 --end 2026-11-14 --output data/processed/fr_carbon.parquet` (zones GB, FR, DK1, DK2).

## Testing & Quality
* 206 tests passing (Unit + Integration + E2E + Regression).
* Test coverage: 87% overall (`uv run pytest --cov=carbon_aware_scheduling`).
* `ruff`: files touched by the accounting fix are clean; 28 lint errors and 2 unformatted files remain elsewhere (e.g. `api/main.py`) and predate it.
* No mock data fabricated for telemetry; strict separation maintained.

## Next Up
* **M3: Research Experiments Matrix** (Adaptive thresholds, Slack Sweeps, Comparative baselines).

## Multi-Region Engine (spatial shifting)

`SimulationEngine(..., region_traces={region: CarbonTrace})` charges each node's energy at its own
region's intensity (nodes in unlisted regions use `carbon_trace`). `SimulationResult` gains
`carbon_by_region` / `energy_by_region`. `LowestCarbonRegionScheduler` is FCFS ordering that
places each task in the feasible region with the lowest current CI (respects
`Task.region_constraints`; never delays). Single-trace runs are unchanged (regression-tested).
Tests: `tests/regression/test_multi_region.py` (hand-computed, 5 tests).

Real data, 14 days from 2026-11-01, 8 nodes per region, sleep on, synthetic workload
(`uv run python scripts/spatial_compare.py --config configs/neso_2week.yaml`):

| Setup | Total g | Dynamic g | SLA viol. |
|---|---|---|---|
| GB only, FCFS | 14,635 | 2,611 | 0% |
| 3 regions (GB/FR/DK1), FCFS first-fit | 18,777 | 2,611 | 0% |
| 3 regions, lowest-CI region | 11,960 | 712 | 0% |

- Dynamic (workload) carbon falls 72.7% when tasks can run in FR/DK1.
- Total falls only 18.3%: each extra region's sleeping nodes draw 10 W (assumed), which adds
  about 4,100 g. Spatial shifting pays only if idle capacity elsewhere is cheap or already exists.
- Caveats: grid CI methodologies differ per source; cloud-region -> grid-zone map is an
  assumption; no data-transfer cost, latency, or data-residency model; the workload is
  synthetic and every task is allowed in all three regions.

## Advisor Mode

`src/carbon_aware_scheduling/advisor/` turns a usage export (CSV: `job_id`, `start_utc`,
`duration_hours` or `end_utc`, `vcpus`, optional `memory_gb`, `flex_hours`) into `Task`s, sizes a
cluster to the peak concurrent vCPUs (x1.25 headroom), and replays it as-run (FCFS), under
Threshold, and under ForecastMin (oracle and diurnal forecast), with the offline bound.
Power uses Cloud Carbon Footprint provider fallback W/vCPU (AWS 0.74-3.5, GCP 0.71-4.26,
Azure 0.78-3.76; [methodology](https://www.cloudcarbonfootprint.org/docs/methodology/)); PUE is
off unless `--pue` is given.

Run: `uv run python scripts/advise.py --usage data/synthetic/sample_usage.csv --zone GB
--carbon-file data/processed/neso_carbon.parquet` (omit `--carbon-file` to fetch live data).
Tests: `tests/unit/test_advisor.py` (hand-computed).

Sample (SYNTHETIC 150-job usage, 60% of jobs given 24 h flexibility, real GB data 2026-11-01..14):
Threshold-oracle 5.5%, ForecastMin-oracle 11.6%, ForecastMin-diurnal 6.6% dynamic-carbon
savings; ceiling 12.5%. Idle energy (4,525 g) exceeds dynamic (2,330 g) and no policy changes it.

Limits: a usage export has no deadlines, so `flex_hours` is user-supplied; the replay is
single-region; it ingests a generic CSV, not provider-specific billing formats (AWS CUR, GCP
billing export, Azure cost export) yet.

## Kubernetes Carbon Gate (local prototype)

`src/carbon_aware_scheduling/k8s/`: `gate.py` is pure decision logic that reuses
`ThresholdScheduler` / `ForecastMinScheduler._find_lower_ci_slot`, so cluster and simulator
use the same rules. `controller.py` drives Jobs through `kubectl` (no Python k8s client).
`scripts/k8s_gate.py` runs the loop; `configs/k8s/demo-jobs.yaml` holds three demo Jobs.

Verified on a local `kind` v0.33.0 cluster (`carbon-gate`), replaying real GB data from
2026-11-01 15:00 UTC at 3600x (oracle forecast, threshold = window median 146 gCO2e/kWh):

- `no-flex`: released at once (delay-intolerant).
- `tight-deadline` (40 min slack): released at once, no better slot inside its slack.
- `flexible-batch` (12 h slack): held while CI was 191 to 147, released at 22:49 UTC at CI 135.
- All three Jobs ran to completion.

Limits: replay of a cached trace only (no live signal or real forecast); it gates Job start
only (no cluster-wide placement, no node sleep); Jobs without a duration annotation are held
indefinitely; one-pod-per-Job demo workloads; carbon is not measured in-cluster. Behind a
TLS-intercepting network, image pulls inside `kind` fail (x509); the demo used a locally
saved `alpine:latest` loaded with `kind load image-archive`. Tests: `tests/unit/test_k8s_gate.py`
(fake client, no cluster).

## `scheduler.policy: forecast_min` (CLI/config)

`carbon-sim` compares FCFS with one carbon-aware policy chosen by `scheduler.policy`:
`threshold` (default) or `forecast_min`. `fcfs` (the legacy value in older configs) and a
missing key map to `threshold`, so existing configs behave as before; unknown values raise
`ValueError`. ForecastMin reads `max_deferral_hours` and `urgency_slack_threshold_seconds`
from the `scheduler.threshold` block. `configs/default.yaml` now says `policy: "threshold"`.
Demo: `uv run carbon-sim --config configs/forecast_min_demo.yaml` (synthetic 24 h workload,
perfect forecast): 1.5% carbon savings vs FCFS, 0% SLA violations. Tests:
`tests/unit/test_cli_policy.py`.

## Wake-aware Threshold / ForecastMin

`scheduler.threshold.wake_aware: true` (default `false`) makes both carbon-aware policies aware
of node sleep. The engine publishes `scheduler.asleep_nodes` (live set) and
`scheduler.wake_seconds`; the policy then (1) prefers already-awake nodes when placing and
(2) adds `wake_seconds` to the urgency margin and shrinks the deferral horizon by it, so a wake
delay cannot by itself push a task past its deadline. FCFS is unchanged.
Measured effect with the assumed sleep parameters (600 s timeout, 120 s wake, 10 W) is small:
2-week real-data run, threshold 14579.1 -> 14580.9 g (wakes 73 -> 70); forecast_min
14471.1 -> 14457.3 g (wakes 67 -> 66); 24 h demo up to 0.6% lower. SLA violations stayed 0%
in every case, so the deadline protection is not exercised by these workloads.
Tests: `tests/unit/test_wake_aware.py`.
