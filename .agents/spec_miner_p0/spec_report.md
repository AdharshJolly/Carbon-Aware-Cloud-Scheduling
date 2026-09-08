# Carbon-Aware Cloud Scheduling Platform: Authoritative System Specification (SSOT)

**Document Reference**: SSOT-SPEC-001  
**Source Documents**: 
- `Carbon_Aware_Scheduling.docx` (SSOT Consolidated Project Plan & Implementation Roadmap)
- `ORIGINAL_REQUEST.md` (Project Charter, Non-Negotiable Constraints, and Quality Gates)  
**Project**: Cloud Computing — CSE532P  
**Department**: AI and Data Science Engineering, School of Engineering and Technology, CHRIST (Deemed to be University)  
**Authors/Team**: Adharsh Jolly (2462015), Abel Georgy Wilson (2462012), Athul Paul Benny (2462052), Pavithra Alexander (2462123)  
**Date**: September 2026  
**Status**: Authoritative Master Specification (Phase 0 Complete)

---

## 1. Executive Summary & Project Charter

### 1.1 Project Mission
The objective is to design, build, validate, and evaluate a **reproducible, trace-driven, carbon-aware cloud resource scheduling platform using discrete-event simulation (SimPy)**. The platform quantitatively evaluates how shifting delay-tolerant computational workloads in time (temporal shifting) and space (spatial/geographic shifting) in response to grid carbon-intensity variations reduces total greenhouse gas emissions ($\text{CO}_2\text{e}$) while rigorously measuring operational penalties (SLA violations, queueing delay, and compute costs).

### 1.2 Development Philosophy: "Project-First"
As mandated in `ORIGINAL_REQUEST.md` and Section 1 of `Carbon_Aware_Scheduling.docx`:
1. **University Project Delivery First**: The primary objective is delivering a complete, robust, working, demonstrable platform and research report within a 12-week academic cycle. Academic/research novelty must never delay or destabilize core delivery.
2. **Strict De-scoping**: Earlier implementation drafts described 17 sequential phases including Kubernetes integration, real-time operator dashboards, and multiple secondary datasets. The SSOT explicitly de-scopes this into a 12-week plan focused on the **MUST** tier.
3. **Vertical Slice Validation**: Before ingesting full multi-gigabyte production traces, the platform must prove end-to-end functionality using a small, deterministic synthetic demo dataset across all pipeline stages:
   $$\text{Workload} \longrightarrow \text{Scheduler} \longrightarrow \text{Simulator} \longrightarrow \text{Energy Model} \longrightarrow \text{Carbon Model} \longrightarrow \text{Evaluation Engine} \longrightarrow \text{Results / Plots}$$
4. **Policy-Independent Core**: Schedulers (baseline FCFS, carbon-aware Threshold, Adaptive) are modular plug-ins evaluated against identical simulation environments, resource constraints, workload traces, energy curves, and evaluation metrics.
5. **Absolute Prohibition of Fabrication**: No synthetic field may be misrepresented as observed data. Region mapping, SLA deadlines, and server power curves are explicitly documented as modeling assumptions.

---

## 2. Research Questions & Experimental Hypotheses

The platform is designed to produce empirically rigorous answers to four central research questions (RQs):

| ID | Research Question | Operationalization / Answered By | Primary Metrics |
|:---|:---|:---|:---|
| **RQ1** | Does carbon-aware scheduling actually reduce carbon emissions versus a carbon-agnostic baseline? | Controlled policy comparison under identical workloads: **FCFS Baseline** vs. **Threshold Carbon-Aware** vs. **Adaptive (FTL-style)**. | Total $\text{CO}_2\text{e}$ (g/kg), % Carbon Reduction vs. Baseline. |
| **RQ2** | How much does forecast uncertainty (prediction error and forecast horizon) erode carbon savings? | 3-mode forecast experiment: **Mode A (Perfect Foresight)**, **Mode B (Real NESO 96h API Forecast)**, **Mode C (Injected Gaussian/Fixed Error: 5%, 10%, 20%, 30%)**. | $\Delta \text{CO}_2\text{e}$ savings loss vs. perfect foresight, Deferral regret rate. |
| **RQ3** | How much workload flexibility (scheduling slack) is required before marginal carbon returns diminish? | Controlled workload flexibility sweep across 8 discrete slack values: $[0, 15\text{m}, 30\text{m}, 1\text{h}, 2\text{h}, 4\text{h}, 8\text{h}, 24\text{h}]$. | Marginal carbon savings derivative $\frac{d(\% \text{Savings})}{d(\text{Slack})}$, Saturation plateau point. |
| **RQ4** | Is carbon reduction worth the operational cost in terms of SLA violations, wait times, and compute costs? | Multi-objective trade-off frontiers: Carbon Savings vs. SLA Violation Rate, Carbon Savings vs. Completion Delay, Carbon Savings vs. Cost. | Pareto frontier, SLA violation rate, Mean deferral delay, Total compute core-hours. |

---

## 3. System Architecture

The consolidated system architecture consists of four distinct, loosely coupled layers (Figure 1 in SSOT):

```
+----------------------------------------------------------------------------------------------------+
|                                    1. DATA INGESTION & ALIGNMENT                                    |
|  +---------------------------------------+      +-----------------------------------------------+  |
|  | Azure Public Dataset VM Traces v2     |      | NESO Carbon Intensity API (GB)                |  |
|  | (~2.6M VMs, 1.9B readings, Parquet)   |      | (Historical half-hourly + 96h forecast)       |  |
|  +-------------------+-------------------+      +-----------------------+-----------------------+  |
|                      |                                                  |                          |
|                      v                                                  v                          |
|  +---------------------------------------+      +-----------------------------------------------+  |
|  | Workload Processor (Filter, Normalize)|      | Carbon Processor (Cache, Normalize Timestamps)|  |
|  +-------------------+-------------------+      +-----------------------+-----------------------+  |
|                      |                                                  |                          |
|                      +-----------------------+--------------------------+                          |
|                                              |                                                     |
|                                              v                                                     |
|                       +-----------------------------------------------+                            |
|                       | Data Alignment Layer (Timestamp + Region Join)|                            |
|                       +----------------------+------------------------+                            |
|                                              |                                                     |
|                                              v                                                     |
|                       +-----------------------------------------------+                            |
|                       | Unified Experiment Record                     |                            |
|                       | (Job ID, Arrival, Dur, Req, DL, CI, Forecast) |                            |
|                       +-----------------------------------------------+                            |
+----------------------------------------------+-----------------------------------------------------+
                                               |
                                               v
+----------------------------------------------------------------------------------------------------+
|                                   2. CORE DOMAIN & PHYSICAL MODELS                                  |
|  +---------------------------------------+      +-----------------------------------------------+  |
|  | Workload Model                        |      | Energy Model                                  |  |
|  | - Standardized Job Schema             |      | - P(u) = P_idle + (P_peak - P_idle) * f(u)    |  |
|  | - Slack & Synthetic Deadline Engine   |      | - E = P(u) * T                                |  |
|  +-------------------+-------------------+      +-----------------------+-----------------------+  |
|                      |                                                  |                          |
|                      +-----------------------+--------------------------+                          |
|                                              |                                                     |
|                                              v                                                     |
|                       +-----------------------------------------------+                            |
|                       | Carbon Emission Model: CO2e = E * CI(t, r)    |                            |
|                       +-----------------------------------------------+                            |
+----------------------------------------------+-----------------------------------------------------+
                                               |
                                               v
+----------------------------------------------------------------------------------------------------+
|                                  3. SIMULATION & SCHEDULING ENGINE                                  |
|  +-----------------------------------------------------------------------------------------------+ |
|  | Discrete-Event Simulator (SimPy)                                                              | |
|  | - Deterministic Clock, Event Queue, Host Cluster (vCPU & Memory Capacity)                    | |
|  +-----------------------------------------------+-----------------------------------------------+ |
|                                                  |                                                 |
|         +----------------------------------------+----------------------------------------+        |
|         |                                        |                                        |        |
|         v                                        v                                        v        |
|  +--------------+                         +--------------+                         +--------------+|
|  | FCFS Baseline|                         |  Threshold   |                         |   Adaptive   ||
|  | (Carbon-     |                         | Carbon-Aware |                         |  (FTL-style) ||
|  |  Agnostic)   |                         |  Scheduler   |                         |  Scheduler   ||
|  | [MUST]       |                         |  [MUST]      |                         |  [SHOULD]    ||
|  +--------------+                         +--------------+                         +--------------+|
|                                                  |                                                 |
|                                                  v (Optional Stretch)                              |
|                                           +--------------+                                         |
|                                           | Multi-Region |                                         |
|                                           |  Relocation  |                                         |
|                                           |  [COULD]     |                                         |
|                                           +--------------+                                         |
+----------------------------------------------+-----------------------------------------------------+
                                               |
                                               v
+----------------------------------------------------------------------------------------------------+
|                                4. EVALUATION & PRESENTATION ENGINE                                 |
|  +-----------------------------------------------------------------------------------------------+ |
|  | Evaluation Engine: Carbon Savings, SLA Violations, Wait/Deferral Delay, Compute-Hours/Cost   | |
|  +--------------------+----------------------------------+------------------------------------+ |
|                       |                                  |                                    |    |
|                       v                                  v                                    v    |
|       +-------------------------------+  +-------------------------------+  +--------------------+ |
|       | Automated Experiment Matrix & |  | Kubernetes (kind) Prototype   |  | HITL Streamlit     | |
|       | Result Plots (PNG/PDF) [MUST] |  | Plugin [COULD, pick max 1]    |  | Dashboard [COULD]  | |
|       +-------------------------------+  +-------------------------------+  +--------------------+ |
+----------------------------------------------------------------------------------------------------+
```

---

## 4. Priority Tiering (MoSCoW Breakdown)

The authoritative tiering establishes the implementation order and scope protection boundaries:

| Tier | Component / Deliverable | Purpose & Rationale | Section Reference |
|:---|:---|:---|:---|
| **MUST** | Phase 0: Freeze experimental contract | Establishes identical assumptions for all policies; prevents policy drift. | §1, §6, §10 |
| **MUST** | Azure + NESO data ingestion & alignment | Aligns real VM resource demand traces with real half-hourly grid carbon intensity. | §5 |
| **MUST** | Energy model (defined & validated) | Provides justified conversion from utilization to power ($P$) and energy ($E$). | §6.2 |
| **MUST** | SimPy simulator + FCFS baseline | Provides the deterministic discrete-event core and carbon-agnostic control group. | §7 |
| **MUST** | Threshold carbon-aware policy | Implements temporal shifting based on grid carbon intensity threshold; answers RQ1. | §7 |
| **MUST** | Forecast-uncertainty experiment (3 modes) | Evaluates performance under perfect foresight, real NESO forecast, and injected errors; answers RQ2. | §8.1 |
| **MUST** | Workload-flexibility sweep (8 slack levels) | Sweeps slack from 0 to 24h to detect diminishing marginal carbon returns; answers RQ3. | §8.2 |
| **MUST** | Multi-objective evaluation & trade-off plots | Evaluates Carbon $\times$ SLA violations $\times$ Delay $\times$ Cost trade-off frontiers; answers RQ4. | §9 |
| **SHOULD** | Adaptive (FTL-style) policy | Online switching between aggressive, conservative, and threshold sub-policies based on running empirical loss. | §7 |
| **SHOULD** | Automated experiment-matrix runner | Headless batch execution running all 144 configurations with unified logging. | §8.3 |
| **COULD (Pick at most 1)** | Kubernetes (kind) scheduler prototype | Custom Go/Python out-of-tree scheduler plugin applying threshold policy to Kubernetes pods. | §11, §13 |
| **COULD (Pick at most 1)** | Human-in-the-loop Streamlit dashboard | Web GUI for visualizing cluster state, live carbon signals, and scheduler queue. | §11, §13 |
| **COULD (Pick at most 1)** | Secondary dataset validation | Running identical simulator on Google Cluster Traces v3 or Alibaba Cluster Trace. | §5.1 |
| **COULD** | Multi-region relocation policy | Spatial workload shifting across grid zones respecting region constraints. | §7 |
| **WON'T (This cycle)** | Renewable-generation-aware scheduling | Local on-site solar/wind microgrid matching. Explicitly out of scope. | §4 |

---

## 5. Data Sources & Schema Specifications

### 5.1 Workload Trace Datasets

#### Primary Dataset: Azure Public Dataset (VM Traces v2, 2019)
- **Scale**: $\approx 2.6 \times 10^6$ VMs, $1.9 \times 10^9$ 5-minute resource utilization readings.
- **Access**: Azure Open Datasets / Public Blob Storage.
- **Format**: CSV / Parquet.
- **Raw Tables Used**:
  - `vm_table`: VM ID, subscription ID, deployment ID, VM type, core count, memory capacity, start time, end time.
  - `vm_cpu_readings`: 5-minute bucketed average/percentile CPU utilization.
- **Data Engineering Requirements**:
  - Filter down to a representative sampling window (e.g., 7 to 30 days) to allow tractable simulation.
  - Parse and normalize timestamps to absolute UTC or relative simulation seconds ($t=0$).
  - Convert raw core allocations and average utilization percentages into effective resource demand.

#### Secondary Candidates (Stretch Goals Only):
- **Google Cluster Workload Traces v3 (2019)**: Borg cell traces across 8 compute cells; multi-terabyte BigQuery format.
- **Alibaba Cluster Trace (2017/2018)**: Co-located online and batch services on Fuxi cluster with GPU and memory metrics.

### 5.2 Carbon-Intensity Data Sources

#### Primary Source: NESO Carbon Intensity API (Great Britain National Grid ESO)
- **URL / Endpoint**: `https://api.carbonintensity.org.uk/`
- **Authentication**: Free public access, no API key required.
- **Temporal Resolution**: Half-hourly settlement periods (48 readings per day).
- **Core Endpoints**:
  1. `/intensity/{from}/{to}`: Historical actual carbon intensity ($\text{gCO}_2\text{/kWh}$).
  2. `/intensity/{from}/fw48h` or `/intensity/{from}/fw96h`: Real published forecast up to 48/96 hours ahead.
  3. `/regional/intensity/{from}/{to}`: Regional intensity breakdown across 14 DNO grid regions in GB.
- **Output Schema**:
  - `from`: ISO 8601 start timestamp (UTC).
  - `to`: ISO 8601 end timestamp (UTC).
  - `intensity.forecast`: Forecasted carbon intensity ($\text{gCO}_2\text{/kWh}$).
  - `intensity.actual`: Actual recorded carbon intensity ($\text{gCO}_2\text{/kWh}$).
  - `intensity.index`: Categorical index (`very low`, `low`, `moderate`, `high`, `very high`).

#### Secondary Source: Electricity Maps API
- 50+ countries globally; hourly to 5-minute resolution; free tier limited, historical access commercial. Used only if spatial multi-region policy is selected.

### 5.3 Data Alignment Layer & Unified Record Schema

The Data Alignment Layer joins the workload trace and the carbon intensity time series.
Raw timestamps are aligned to half-hourly settlement intervals $[t_k, t_k + 30\text{m}]$.

#### Standardized Internal Workload Schema (Unified Job Record)
Every job entering the scheduling queue is normalized to the following canonical schema:

| Field Name | Type | Unit / Range | Description & Source |
|:---|:---|:---|:---|
| `id` | string | UUID / Alphanumeric | Unique job/VM identifier from trace. |
| `arrival_time` | float | Seconds ($s \ge 0$) | Simulation timestamp when job is submitted. |
| `duration` | float | Seconds ($s > 0$) | Total execution duration ($T = \text{end\_time} - \text{start\_time}$). |
| `cpu_request` | float | Cores ($c \ge 1$) | Virtual CPU cores requested. |
| `memory_request`| float | Gigabytes ($\text{GB} > 0$)| Memory capacity requested. |
| `deadline` | float | Seconds ($s \ge \text{arrival} + \text{duration}$) | Synthetic SLA deadline: $\text{arrival\_time} + \text{duration} + \text{slack}$. |
| `priority` | int | $[0, 3]$ | 0 = Best-effort/Batch, 1 = Normal, 2 = High, 3 = Critical. |
| `region_constraints`| list[str]| Regional zone codes | Allowed execution regions (default: `['UK-GB']`). |
| `delay_tolerance`| bool | `True` / `False` | True if job can be deferred; False for real-time/interactive tasks. |
| `avg_cpu_util` | float | $[0.0, 1.0]$ | Observed mean CPU utilization from trace readings. |

---

## 6. Physical & Mathematical Models

### 6.1 Server Energy Consumption Model

Cloud servers exhibit non-linear power draw depending on CPU utilization. Because hardware power telemetry is not present in the Azure trace, power is modeled based on standard server benchmark profiles (SPECpower_ssj2008 / published datacenter telemetry).

#### Power Draw Formulation:
For a physical node $m$ with CPU utilization $u(t) \in [0.0, 1.0]$:
$$P_m(t) = P_{\text{idle}} + (P_{\text{peak}} - P_{\text{idle}}) \times f(u(t))$$

Where standard linear or mildly non-linear power-to-utilization curves apply:
- **Linear Model (Default Baseline)**:
  $$f(u(t)) = u(t) \implies P_m(t) = P_{\text{idle}} + (P_{\text{peak}} - P_{\text{idle}}) \cdot u(t)$$
- **Non-Linear Model (Polynomial / Square)**:
  $$f(u(t)) = \alpha \cdot u(t) + (1 - \alpha) \cdot u(t)^2, \quad \alpha \approx 0.7$$

#### Reference Physical Server Parameters:
- Dual-socket Intel Xeon / AMD EPYC standard cloud node (e.g., 64 cores, 256 GB RAM):
  - $P_{\text{idle}} = 100 \text{ Watts}$ (idle power when server is on with no load)
  - $P_{\text{peak}} = 350 \text{ Watts}$ (full load at 100% CPU utilization)
- **Per-Job Attributable Power**:
  For job $j$ occupying $c_j$ cores with average utilization $u_j$ on an $M$-core host:
  $$P_j(t) = \left( \frac{c_j}{M} \times P_{\text{idle}} \right) + (P_{\text{peak}} - P_{\text{idle}}) \times \left( \frac{c_j}{M} \cdot u_j \right)$$

#### Total Energy Consumption:
For job $j$ executing from $t_{\text{start}}$ to $t_{\text{end}} = t_{\text{start}} + \text{duration}_j$:
$$E_j = \int_{t_{\text{start}}}^{t_{\text{end}}} P_j(t) \, dt \approx P_j \times \text{duration}_j \quad (\text{in Joules or Watt-hours})$$
Converting to kilowatt-hours ($\text{kWh}$):
$$E_j \, [\text{kWh}] = \frac{P_j \, [\text{Watts}] \times \text{duration}_j \, [\text{seconds}]}{3600 \times 1000}$$

### 6.2 Carbon Emission Model

Emissions are determined by multiplying energy consumed in each discrete time bucket by the grid's carbon intensity at that time.

#### Grid Carbon Intensity $\text{CI}(t, r)$:
$\text{CI}(t, r)$ represents the average or marginal carbon intensity ($\text{gCO}_2\text{e/kWh}$) in region $r$ during interval $[t, t + \Delta t]$.

#### Job Carbon Footprint:
For a job running across discrete time intervals $k \in \mathcal{K}$:
$$\text{CO}_2\text{e}_j = \sum_{k \in \mathcal{K}} E_{j, k} \times \text{CI}(t_k, r) \quad [\text{gCO}_2\text{e}]$$

#### Cluster Total Emissions:
$$\text{Total CO}_2\text{e} = \sum_{j=1}^N \text{CO}_2\text{e}_j$$

---

## 7. Scheduling Policy Specifications

All policies adhere to a standard scheduling interface:
`schedule(job_queue: List[Job], cluster: ClusterState, carbon_signal: CarbonSignalProvider) -> SchedulingDecisions`

```
                                 +-------------------------+
                                 | Job Arrives in Queue    |
                                 +------------+------------+
                                              |
                                              v
                              +-------------------------------+
                              | delay_tolerance == True?      |
                              +-------+---------------+-------+
                                      |               |
                                 NO   |               | YES
                                      |               v
                                      |   +-------------------------------+
                                      |   | CI_current <= Threshold?      |
                                      |   +-------+---------------+-------+
                                      |           |               |
                                      |      YES  |               | NO
                                      |           |               v
                                      |           |   +-------------------------------+
                                      |           |   | Exists lower-CI slot before   |
                                      |           |   | force-run deadline?           |
                                      |           |   +-------+---------------+-------+
                                      |           |           |               |
                                      |           |      YES  |               | NO
                                      |           |           v               v
                                      |           |      +---------+     +---------+
                                      |           |      |  DEFER  |     |  FORCE  |
                                      |           |      |  (Wait) |     |   RUN   |
                                      |           |      +---------+     +----+----+
                                      |           |                           |
                                      v           v                           v
                                 +-------------------------------------------------+
                                 | Dispatch to Cluster when Resources Available     |
                                 +-------------------------------------------------+
```

### 7.1 Baseline: First-Come, First-Served (FCFS) [MUST]
- **Type**: Carbon-Agnostic, Work-Conserving Control Policy.
- **Logic**:
  1. Maintain an ordered FIFO queue by `arrival_time`.
  2. For the head-of-line job $j$:
     - Check if available cluster capacity $\text{CPU}_{\text{avail}} \ge c_j$ and $\text{Mem}_{\text{avail}} \ge m_j$.
     - If available, immediately dispatch $j$ to run.
     - If insufficient capacity, wait until currently executing jobs release resources.
  3. Ignores current carbon intensity, forecasts, deadlines, and slack.

### 7.2 Carbon-Aware Threshold Scheduler [MUST]
- **Type**: Carbon-Aware, Temporal-Shifting Policy.
- **Parameters**:
  - $\theta$: Carbon intensity threshold ($\text{gCO}_2\text{/kWh}$) or quantile cutoff $q \in [0, 1]$ computed over the rolling forecast window.
  - $H$: Forecast horizon ($H = 4\text{h}, 8\text{h}, 24\text{h}$, or $96\text{h}$).
- **Logic**:
  1. When job $j$ arrives at time $t$:
  2. If $j.\text{delay\_tolerance} == \text{False}$ or $j.\text{priority} == \text{Critical}$: Dispatch via FCFS immediately.
  3. Calculate force-run deadline:
     $$t_{\text{force}} = j.\text{deadline} - j.\text{duration}$$
  4. If $t \ge t_{\text{force}}$:
     - **Force-Run**: Must dispatch immediately to prevent SLA violation.
  5. If $t < t_{\text{force}}$:
     - Obtain current carbon intensity $\text{CI}_{\text{current}} = \text{CI}(t)$.
     - Obtain forecasted carbon intensity profile $\widehat{\text{CI}}(\tau)$ for $\tau \in [t, t_{\text{force}}]$.
     - If $\text{CI}_{\text{current}} \le \theta$:
       - Carbon intensity is acceptable: Dispatch job $j$ if resources are available.
     - If $\text{CI}_{\text{current}} > \theta$:
       - Check if there exists $\tau^* \in (t, t_{\text{force}}]$ such that $\widehat{\text{CI}}(\tau^*) < \text{CI}_{\text{current}}$.
       - If yes: **Defer** job $j$ until $\tau^*$.
       - If no: Current slot is already the lowest available before deadline; dispatch immediately.

### 7.3 Adaptive Scheduler (Follow-The-Leader Inspired) [SHOULD]
- **Type**: Multi-Heuristic Online Switching / Meta-Policy.
- **Logic**:
  1. Maintains a candidate pool of sub-policies $\mathcal{P} = \{ \pi_{\text{aggressive}}, \pi_{\text{moderate}}, \pi_{\text{conservative}}, \pi_{\text{fcfs}} \}$ with varying threshold quantiles ($q = 0.2, 0.4, 0.6, 1.0$).
  2. Tracks a sliding-window loss function $\mathcal{L}_k(\pi)$ over the past $W$ time steps:
     $$\mathcal{L}(\pi) = w_{\text{carbon}} \cdot \frac{\text{Emissions}(\pi)}{\text{Emissions}_{\text{fcfs}}} + w_{\text{sla}} \cdot \text{SLA\_Violations}(\pi) + w_{\text{delay}} \cdot \frac{\text{Delay}(\pi)}{\text{Delay}_{\text{max}}}$$
  3. Dynamically routes incoming jobs or sets operating threshold based on the minimum cumulative loss sub-policy.

### 7.4 Multi-Region Relocation Scheduler [COULD]
- **Type**: Spatial Workload Shifting Policy (Stretch Goal).
- **Logic**:
  1. For arriving delay-tolerant job $j$ with allowed regions $\mathcal{R}_j = j.\text{region\_constraints}$:
  2. Query carbon intensities $\{\text{CI}(t, r) \mid r \in \mathcal{R}_j\}$.
  3. If $\min_{r \in \mathcal{R}_j} \text{CI}(t, r) < \text{CI}(t, r_{\text{local}}) - \Delta_{\text{transfer\_penalty}}$:
     - Migrate job dispatch to region $r^* = \arg\min \text{CI}(t, r)$, factoring in data transfer delay and egress cost.

---

## 8. Experiment Design & Parameter Matrix

The experimental matrix forms a full orthogonal grid evaluated by the automated experiment runner:

$$\text{Policies (3)} \times \text{Forecast Modes (6)} \times \text{Slack Levels (8)} = 144 \text{ Configurations}$$

### 8.1 Forecast Modes (Addressing RQ2)
1. **Mode A — Perfect Foresight**:
   The scheduler observes the actual ground-truth future carbon intensity time series:
   $$\widehat{\text{CI}}(t) = \text{CI}_{\text{actual}}(t)$$
   Serves as the theoretical upper bound on carbon savings.
2. **Mode B — Real NESO API Forecast**:
   The scheduler observes the published operational forecast from the NESO API:
   $$\widehat{\text{CI}}(t) = \text{CI}_{\text{neso\_forecast}}(t)$$
   Reflects realistic grid operational conditions.
3. **Mode C — Controlled Injected Error**:
   Synthetic noise injected into the actual signal to evaluate scheduler degradation:
   $$\widehat{\text{CI}}(t) = \text{CI}_{\text{actual}}(t) \times (1 + \epsilon_k), \quad \epsilon_k \in \{\pm 0.05, \pm 0.10, \pm 0.20, \pm 0.30\}$$
   Where errors are frozen across 4 discrete levels: **5%, 10%, 20%, and 30%** Mean Absolute Percentage Error (MAPE).

### 8.2 Workload Flexibility Sweep (Addressing RQ3)
Workload slack is systematically varied across 8 discrete evaluation points:
$$\text{Slack} \in \{ 0, 15\text{m}, 30\text{m}, 1\text{h}, 2\text{h}, 4\text{h}, 8\text{h}, 24\text{h} \}$$

For each job $j$, the synthetic deadline is established as:
$$\text{deadline}_j = \text{arrival\_time}_j + \text{duration}_j + \text{slack}$$

---

## 9. Evaluation Engine & Metrics Formulation

The evaluation engine computes performance across three foundational dimensions (Carbon, Performance, Cost):

### 9.1 Carbon Metrics
1. **Total Cluster $\text{CO}_2\text{e}$**:
   $$\text{Emissions}_{\pi} = \sum_{j=1}^N \text{CO}_2\text{e}_j \quad [\text{gCO}_2\text{e} \text{ or } \text{kgCO}_2\text{e}]$$
2. **Relative Carbon Savings (%)**:
   $$\text{Savings}(\%) = \frac{\text{Emissions}_{\text{FCFS}} - \text{Emissions}_{\pi}}{\text{Emissions}_{\text{FCFS}}} \times 100\%$$

### 9.2 Performance & Quality of Service (QoS) Metrics
1. **SLA Violation Rate**:
   $$\text{SLA Violation Rate} = \frac{1}{N} \sum_{j=1}^N \mathbb{I}(\text{completion\_time}_j > \text{deadline}_j)$$
2. **Mean Wait Time**:
   $$\bar{W} = \frac{1}{N} \sum_{j=1}^N (\text{start\_time}_j - \text{arrival\_time}_j)$$
3. **Mean Deferral Time**:
   $$\bar{D}_{\text{defer}} = \frac{1}{N_{\text{deferred}}} \sum_{j \in \mathcal{J}_{\text{deferred}}} t_{\text{held}}$$
4. **Normalized Completion Delay**:
   $$\bar{\Delta} = \frac{1}{N} \sum_{j=1}^N \frac{(\text{completion\_time}_j - \text{arrival\_time}_j) - \text{duration}_j}{\text{duration}_j}$$

### 9.3 Compute Cost Metrics
1. **Total Compute Core-Hours**:
   $$\text{CoreHours} = \sum_{j=1}^N \left( c_j \times \frac{\text{duration}_j}{3600} \right)$$
2. **On-Demand Financial Cost Proxy**:
   $$\text{Cost} = \sum_{j=1}^N \left( c_j \times \frac{\text{duration}_j}{3600} \times \mathcal{P}_{\text{core-hr}} + m_j \times \frac{\text{duration}_j}{3600} \times \mathcal{P}_{\text{gb-hr}} \right)$$
   Where default cloud proxy rates are $\mathcal{P}_{\text{core-hr}} = \$0.04\text{/vCPU-hr}$ and $\mathcal{P}_{\text{gb-hr}} = \$0.005\text{/GB-hr}$.

### 9.4 Multi-Objective Trade-Off Formulation (RQ4)
No policy is evaluated on carbon savings in isolation. The evaluation engine plots:
- **Carbon Savings vs. SLA Violation Rate** (Pareto curve)
- **Carbon Savings vs. Average Queueing Delay**
- **Carbon Savings vs. Total Financial Cost**

---

## 10. Reproducibility Contract ("The Golden Rule")

### 10.1 Command-Line Interface (CLI) Specification
Every experiment must execute deterministically from CLI flags or YAML configuration files without manual code modifications:

```bash
python run_experiment.py \
    --config experiments/configs/default_run.yaml \
    --policy threshold \
    --forecast real \
    --forecast-horizon 4h \
    --workload-slack 2h \
    --seed 42 \
    --output-dir experiments/results/run_001
```

### 10.2 Structured Result Artifacts
Every execution run must generate a self-contained output directory containing:
1. `metrics.csv`: High-level aggregated summary (Total Carbon, Savings %, SLA Violations, Mean Wait, Cost).
2. `job_results.csv`: Per-job granular records (`id`, `arrival`, `start`, `finish`, `deadline`, `slack`, `energy_kwh`, `carbon_g`, `sla_violated`).
3. `scheduler_log.csv`: Event-by-event logging of scheduler decisions (deferrals, force-runs, dispatches, threshold comparisons).
4. `carbon_timeseries.csv`: Aligned time series of grid carbon intensity, forecasts, and cluster energy draw per time step.
5. `plots/`: Automated visualization figures:
   - `carbon_vs_time.png`
   - `tradeoff_carbon_vs_sla.png`
   - `slack_sweep_curve.png`
   - `forecast_error_degradation.png`

---

## 11. Repository Architecture & Layout

The directory structure must adhere strictly to Section 13 of the SSOT:

```
carbon-aware-scheduling/
├── README.md
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── AGENTS.md
├── docs/
│   ├── PROJECT_STATUS.md
│   ├── architecture.md
│   ├── methodology.md
│   ├── data_dictionary.md
│   └── experiments.md
├── data/
│   ├── raw/                # Immutable raw Azure & NESO datasets
│   ├── processed/          # Cleaned, filtered Parquet files
│   └── mappings/           # Explicit region/time alignment tables
├── src/
│   ├── __init__.py
│   ├── data/               # Ingestion, filtering, alignment pipelines
│   ├── models/             # Domain dataclasses (Job, Cluster, Host)
│   ├── energy/             # Power and carbon emission models
│   ├── forecasting/        # Forecast providers (Perfect, Real, Error-injected)
│   ├── scheduler/          # FCFS, Threshold, Adaptive policies
│   ├── simulation/         # SimPy discrete-event simulation engine
│   ├── evaluation/         # Multi-objective metrics, aggregation, trade-offs
│   └── utils/              # Config parsers, logging, math helpers
├── experiments/
│   ├── configs/            # YAML configuration files
│   ├── runs/               # Automation matrix runners
│   └── results/            # Run outputs (metrics.csv, logs, plots)
├── notebooks/              # Exploration and verification notebooks
├── tests/                  # Unit, integration, regression, edge cases
├── figures/                # Publication-ready plots and architecture diagrams
├── kubernetes/             # (COULD stretch goal only: manifests, plugin)
└── dashboard/              # (COULD stretch goal only: Streamlit HITL app)
```

---

## 12. Documented Limitations, Assumptions & Non-Negotiables

As mandated in SSOT Sections 1.1 and 5.3, and `ORIGINAL_REQUEST.md` Rule 8 ("NO FABRICATION"):

1. **Region Mapping Assumption**:
   - *Observation*: Azure Public Dataset VM Traces anonymize machine IDs, deployment IDs, and geographic zones for privacy.
   - *Documented Assumption*: Joining Azure VM traces with Great Britain NESO carbon data is an assumed modeling alignment, not a verified historical co-location. This must be explicitly documented in all academic reports.
2. **Synthetic Deadlines**:
   - *Observation*: Azure VM traces contain start times, durations, and CPU utilization, but no customer SLA deadlines.
   - *Documented Assumption*: Deadlines are synthetically assigned based on a parameterized slack model ($\text{arrival} + \text{duration} + \text{slack}$).
3. **Underdetermined Energy Telemetry**:
   - *Observation*: Azure traces lack hardware telemetry, CPU power draw, or server model identifiers.
   - *Documented Assumption*: Power consumption is estimated using a standard dual-socket server power profile ($P_{\text{idle}} = 100\text{W}, P_{\text{peak}} = 350\text{W}$) with linear utilization scaling.
4. **Geographic Coverage**:
   - NESO covers Great Britain only. Multi-region extensions require external APIs (Electricity Maps) and explicit data locality constraints.
5. **No Unnecessary AI/ML**:
   - No reinforcement learning, deep learning, or LLM-based schedulers are permitted in the core pipeline. All scheduling must be algorithmic and deterministic.

---

## 13. Quality Gates & Definition of Done

### Phase 0 Gate: Experimental Contract Frozen
- [x] Authoritative SSOT mined and documented (`spec_report.md`).
- [x] Architecture, mathematical formulas, datasets, and policies fully defined.
- [x] Non-negotiable constraints and limitations acknowledged.

### Milestone 1 Gate: Core Vertical Slice Complete (First Milestone)
- [ ] Working Python 3.11+ / uv environment.
- [ ] Clean repository structure following Section 11.
- [ ] Root `AGENTS.md` and `docs/PROJECT_STATUS.md` created.
- [ ] Core domain models implemented (`Job`, `ClusterState`).
- [ ] Synthetic demo dataset created (deterministic small workload + mock carbon timeseries).
- [ ] SimPy discrete-event simulation engine working.
- [ ] FCFS baseline policy running deterministically.
- [ ] Threshold carbon-aware policy running with decision logging.
- [ ] Energy and carbon numerical models validated against unit tests.
- [ ] Evaluation engine producing `metrics.csv` (Carbon, SLA, Cost).
- [ ] Automated plotting generating basic visualization.
- [ ] Unit and integration test suite passing.

---

## 14. Comprehensive Feature Discovery Table

| # | Category | Feature | Description | Inputs | Outputs | Error Behavior | Discovered Via |
|:---|:---|:---|:---|:---|:---|:---|:---|
| 1 | Ingestion | Azure VM Trace Parser | Ingests and parses Azure Public Dataset VM Traces v2 (2019) from CSV/Parquet into normalized VM records. | Raw Azure trace files (`vm_table`, `cpu_readings`) | Standardized VM record streams | Throws `SchemaMismatchError` if expected fields are missing | SSOT §5.1, §6.1 |
| 2 | Ingestion | NESO API Client | Fetches half-hourly GB grid carbon intensity data and 96h forecasts from NESO API. | HTTP date range query, forecast endpoint | Structured Carbon Intensity timeseries | Retries with backoff; falls back to cached offline parquet | SSOT §5.2 |
| 3 | Alignment | Data Alignment Layer | Joins VM workload records with carbon intensity time steps based on simulation clock. | Normalized jobs, carbon timeseries | Aligned simulation experiment dataset | Raises `AlignmentGapError` if carbon signal has missing time intervals | SSOT §3, Figure 1 |
| 4 | Modeling | Standardized Workload Model | Defines `Job` dataclass with `id`, `arrival`, `duration`, `cpu`, `memory`, `deadline`, `slack`, `tolerance`. | Raw trace fields + slack parameter | Internal canonical `Job` instance | Validates `deadline >= arrival + duration`, rejects negative durations | SSOT §6.1, Table 57 |
| 5 | Modeling | Server Power Model | Computes server power draw $P(u) = P_{\text{idle}} + (P_{\text{peak}} - P_{\text{idle}}) \cdot u$. | Host CPU utilization $u \in [0, 1]$, server config | Power draw in Watts | Clamps utilization to $[0.0, 1.0]$; logs warning if exceeded | SSOT §6.2 |
| 6 | Modeling | Job Energy Attribution | Integrates power draw over execution duration: $E_j = P_j \times T_j$. | Job duration, assigned cores, host power specs | Energy in kWh | Rejects non-positive durations | SSOT §6.2 |
| 7 | Modeling | Carbon Emission Calculator | Computes $\text{CO}_2\text{e} = E \times \text{CI}(t, r)$ per time step. | Energy consumed (kWh), Grid intensity ($\text{gCO}_2/\text{kWh}$) | Total $\text{gCO}_2\text{e}$ emissions | Rejects negative carbon intensity | SSOT §6.2 |
| 8 | Simulation | SimPy Discrete-Event Core | Coordinates simulation clock, event loops, resource queues, and job states. | Jobs, Cluster capacity, Scheduling policy | Simulation event trace, execution timestamps | Raises `SimulationDeadlockError` if resources leak or events stall | SSOT §3, §7 |
| 9 | Policy | FCFS Baseline Scheduler | Schedules jobs strictly in FIFO order as soon as compute resources are free (carbon-agnostic control). | Job queue, available cluster resources | Job allocation events | Queues jobs if capacity is insufficient | SSOT §7, Table 62 |
| 10 | Policy | Threshold Carbon-Aware Scheduler | Defers delay-tolerant jobs when current CI exceeds $\theta$ and better slot exists before deadline; force-runs otherwise. | Job queue, CI signal, Forecast, Threshold $\theta$ | Dispatch or Defer decisions | Force-runs job if current time reaches $t_{\text{deadline}} - t_{\text{duration}}$ | SSOT §7, Table 62 |
| 11 | Policy | Adaptive (FTL) Scheduler | Tracks rolling performance of sub-policies and dynamically shifts scheduling logic. | Job queue, historical window metrics | Dynamic policy selection | Falls back to Threshold if candidate sub-policies fail | SSOT §7, Table 62 |
| 12 | Policy | Multi-Region Relocation | Dispatches jobs to remote lower-carbon regions subject to network and constraint rules. | Jobs, multi-region CI, network delay table | Remote region assignment | Falls back to local execution if no valid region found | SSOT §7, Table 62 |
| 13 | Experiment | Forecast Uncertainty Engine | Evaluates policies under Perfect Foresight, Real NESO Forecast, and Injected Error (5–30%). | Ground truth CI, forecast mode, error level | Simulated forecast signal provided to scheduler | Validates error bounds; ensures noise maintains $\text{CI} \ge 0$ | SSOT §8.1 |
| 14 | Experiment | Workload Flexibility Sweeper | Evaluates carbon savings across 8 slack values: $[0, 15\text{m}, 30\text{m}, 1\text{h}, 2\text{h}, 4\text{h}, 8\text{h}, 24\text{h}]$. | Workload trace, slack configuration list | Multi-run evaluation dataset | Flags invalid negative slack values | SSOT §8.2 |
| 15 | Experiment | Automated Experiment Matrix Runner | Batch runner executing 144 parameter configurations deterministically from YAML config. | Config YAML, seed, parameter grid | Batch execution directory with all run logs | Catches run-level failures and logs stack trace to `runner.log` | SSOT §8.3, §10 |
| 16 | Evaluation | Multi-Objective Evaluator | Computes Carbon savings %, SLA violation rate, Wait/deferral delay, and Compute costs. | Job execution logs, Baseline run logs | `metrics.csv`, trade-off tables | Handles division by zero if baseline emissions are zero | SSOT §9, Table 74 |
| 17 | Visualization | Automated Plot Generator | Generates publication-ready figures (Pareto frontiers, timeseries, sensitivity curves). | `metrics.csv`, `job_results.csv` | PNG / PDF figures in `plots/` | Gracefully skips plot generation if matplotlib/dependencies fail | SSOT §10 |
| 18 | Interface | Golden Rule CLI Interface | Standard CLI `run_experiment.py` accepting policy, forecast, horizon, slack, and seed flags. | CLI arguments / YAML | Reproducible run artifact directory | Exits with status code 1 and usage help on invalid arguments | SSOT §10 |
| 19 | Extension | Kubernetes Scheduler Plugin | Out-of-tree Kubernetes scheduler evaluating pod carbon intensity (stretch goal). | Kubernetes Pod manifests, cluster nodes, CI API | Pod binding decisions | Falls back to default kube-scheduler if plugin crashes | SSOT §4, §11 |
| 20 | Extension | HITL Streamlit Dashboard | Visual dashboard displaying cluster utilization, live grid intensity, and queue state (stretch goal). | Live simulation state, API feeds | Interactive web interface | Displays error banner if simulator disconnects | SSOT §4, §11 |

---

## 15. Edge Cases & Boundary Conditions

| # | Feature | Edge Case Input / Condition | Expected / Observed Behavior | Source |
|:---|:---|:---|:---|:---|
| 1 | Threshold Policy | Zero Slack ($\text{slack} = 0$) | $t_{\text{force}} = \text{deadline} - \text{duration} = \text{arrival}$. Job cannot be deferred at all; Threshold policy must behave identically to FCFS. | SSOT §8.2 |
| 2 | Threshold Policy | Monotonically Increasing Carbon Intensity | Forecast indicates carbon intensity is strictly rising. Deferring would increase emissions. Policy must immediately dispatch job rather than holding it. | SSOT §7.2 |
| 3 | Threshold Policy | Carbon Intensity Permanently Above Threshold | $\text{CI}(t) > \theta$ for the entire lifetime of the job. Job must defer until $t = t_{\text{force}}$, then force-run, triggering a logged force-run event. | SSOT §7.2 |
| 4 | Threshold Policy | Inverted / Inaccurate Forecast (Mode C) | Forecast incorrectly predicts a low-carbon window that never occurs. Policy defers job until force-run deadline, incurring delay without achieving carbon savings. Evaluation engine flags as forecast degradation. | SSOT §8.1 |
| 5 | Workload Model | Extreme Job Duration ($T > 24\text{h}$) | Long-running job spans multiple diurnal carbon peaks and troughs. Energy calculation must integrate time-varying $\text{CI}(t)$ over all active intervals. | SSOT §6.2 |
| 6 | Workload Model | Delay Intolerance Flag Set (`delay_tolerance=False`) | Job is marked non-deferrable (e.g. interactive VM). Policy must immediately dispatch regardless of high carbon intensity or slack availability. | SSOT §6.1 |
| 7 | Simulation Core | Insufficient Cluster Capacity at Force-Run Deadline | Job reaches $t_{\text{force}}$, but all hosts are at 100% capacity. Job cannot dispatch; must wait in priority queue. Once dispatched, completion time exceeds deadline, triggering a true SLA violation. | SSOT §7.2, §9 |
| 8 | Power Model | Host at Zero Utilization ($u = 0.0$) | Idle host still consumes base idle power ($P_{\text{idle}} = 100\text{W}$). Cluster-level energy must account for idle baseline power unless hosts are dynamically powered down. | SSOT §6.2 |
| 9 | Data Alignment | Daylight Saving Time (DST) / Clock Shift in Grid Data | NESO settlement periods change during clock changeovers (46 or 50 half-hours per day). Time parsing must use UTC timestamps strictly. | SSOT §5.2 |
| 10 | Experiment Runner | Random Seed Reproducibility | Identical configuration run with `--seed 42` must yield bit-for-bit identical `metrics.csv`, `job_results.csv`, and event logs. | SSOT §10 |
