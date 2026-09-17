# Carbon-Aware Cloud Resource Scheduling Platform
**Comprehensive Architecture, Implementation, & Presentation Guide**

This document serves as an exhaustive manual and complete teardown of the Carbon-Aware Cloud Resource Scheduling Platform. It covers the core components, data pipelines, and mathematical models in detail, focusing strictly on the project's domain logic and architectural concepts. The poster guide template at the end is tailored for a conceptual and architectural presentation.

---

## Part 1: Comprehensive System Teardown

### 1. Platform Overview & Mission
The Carbon-Aware Cloud Resource Scheduling Platform is a robust discrete-event simulation framework. 

**The Core Problem:** Cloud datacenters are massive energy consumers. The carbon intensity of the power grid (measured in $\text{gCO}_2\text{e}/\text{kWh}$) fluctuates significantly based on the real-time mix of renewable and fossil fuel energy generation. Traditional datacenters employ First-Come, First-Served (FCFS) schedulers that execute tasks immediately, blindly consuming energy during peak carbon-intensive periods.

**The Solution:** The platform simulates a "Carbon-Aware" environment where delay-tolerant workloads (e.g., batch processing, data pipelines, media rendering) are intelligently paused and deferred until the grid's carbon intensity drops. 

**The Goal:** Provide a deterministic, policy-independent pipeline that strictly quantifies the trade-off between **Carbon Reduction** and **SLA Compliance** (Service Level Agreements) without relying on physical hardware deployments.

---

### 2. Deep Architecture: The Four-Layer Stack
The platform is built on a strict separation of concerns, ensuring that the scheduling logic is entirely decoupled from the simulation physics.

#### Layer 1: Data Ingestion, Processing, & Alignment
This layer handles the ETL (Extract, Transform, Load) pipelines for computing demand and energy supply.
*   **Workload Pipeline (Azure VM Traces):**
    *   Ingests raw datacenter telemetry.
    *   Since raw traces lack explicit user deadlines, the pipeline includes a deterministic generator that applies synthetic SLA deadlines based on strict probability distributions.
    *   Extracts task arrival times, required CPU cores, requested Memory (GB), and required execution duration.
*   **Grid Telemetry Pipeline (NESO Integration):**
    *   Interfaces with the **National Energy System Operator (NESO)** for Great Britain.
    *   Fetches real-world, half-hourly carbon intensity forecasts and actuals.
    *   Includes an offline caching mechanism to ensure reproducibility without relying on live external endpoints during simulation runs.
*   **The Temporal Aligner:**
    *   A critical reconciliation engine. Workload events occur at the millisecond level, while grid data changes every 30 minutes. The aligner standardizes timestamps, ensuring the simulation engine queries the exact carbon intensity for any given nanosecond of simulated time.

#### Layer 2: Domain Entities & Mathematical Physics
This layer represents the stateful objects and the physics engine.
*   **Infrastructure Models:**
    *   `CloudNode`: Represents a single physical server. Tracks total/allocated vCPU, total/allocated Memory, region metadata, and hardcoded power boundaries ($P_{idle}$ and $P_{max}$).
    *   `ClusterState`: The aggregate resource pool. Manages the lifecycle of nodes and provides fast O(1) lookups for available capacity.
*   **Workload Model (`Task`):**
    *   Tracks a rigorous state machine: `Arrived` $\rightarrow$ `Queued` $\rightarrow$ `Running` $\rightarrow$ `Completed` (or `Failed`).
    *   Calculates real-time "Slack" (the buffer time before an SLA violation occurs).
*   **Power & Energy Engine:**
    *   **Linear Power Curve:** A node's instantaneous power draw (Watts) is calculated based on CPU utilization ($u$):
        $$P(u) = P_{idle} + (P_{max} - P_{idle}) \times u$$
    *   **Energy Integrator:** Converts power into Energy (Kilowatt-hours) over a time delta ($\Delta t$):
        $$E (\text{kWh}) = \frac{P(u) \times \Delta t}{3,600,000}$$
    *   **Carbon Integrator:** Calculates absolute emissions at any simulation step:
        $$\text{Total CO}_2\text{e} = E \times \text{Current Grid Carbon Intensity } (t)$$

#### Layer 3: The Discrete-Event Simulation Core
This is the operational heart of the system. Instead of ticking continuously (which is computationally expensive), time "jumps" from one event to the next.
*   **The Event Environment:** Manages the priority queue of all future events (e.g., job arrivals, job completions).
*   **The Dispatch Loop:** A continuous process that wakes up whenever a new task arrives or a running task completes. It queries the active Scheduler for placement decisions.
*   **The Telemetry Monitor:** A background process that samples the `ClusterState` at fixed intervals (e.g., every 60 seconds of simulated time), logging current aggregate utilization, power draw, and carbon emissions to an in-memory buffer.

#### Layer 4: Schedulers & Decision Logic
All schedulers inherit from an abstract interface, allowing hot-swapping.
*   **FCFS Scheduler (The Baseline):** Sorts the queue by arrival time and priority. If a node has enough free vCPU/Memory, the task is bound and executed immediately. Totally ignorant of grid conditions.
*   **Threshold Scheduler (Carbon-Aware):**
    *   *Condition 1:* Queries the Temporal Aligner for current carbon intensity. If $CI > \text{Max\_Threshold}$, tasks are kept in the queue.
    *   *Condition 2 (The Safety Valve):* Calculates `slack = deadline - (current_time + duration)`. If `slack` drops below a critical safety margin, the scheduler flags the task as `FORCE_RUN`. It overrides the carbon threshold and executes immediately to prevent SLA failure.

---

### 3. Execution, Configuration, & Outputs
The platform is designed to be 100% reproducible and configuration-driven. No hardcoded logic exists in the executable paths.
*   **Configuration Files:** Every parameter (random seeds, file paths, node counts, thresholds) is defined in centralized configuration files.
*   **Output Artifacts:** Upon completion, the system generates a data directory containing:
    *   **Metrics Ledger:** High-level KPIs (Total Carbon, Total Energy, SLA Violation %, Carbon Savings %).
    *   **Job Results:** A ledger of every single task, noting its exact arrival, start, finish, and deadline times.
    *   **Scheduler Audit Log:** An audit trail of every decision (e.g., why a task was deferred, when a `FORCE_RUN` was triggered).
    *   **Carbon Timeseries:** The granular, time-series output from the Telemetry Monitor.
    *   **Visualizations:** Automated generation of Gantt charts showing cluster utilization overlapping the carbon curve, and SLA vs. Carbon scatter plots.

---

### 4. Future System Roadmap
The next phases of the project focus on scaling, deployment, and enhanced visibility:
1.  **Multi-Region Spatial Shifting:** Upgrading the `ClusterState` to support geographically distributed nodes. This will allow the scheduler to route workloads to different datacenters based on which region's grid is currently the greenest, rather than just delaying execution in time.
2.  **Containerized Deployment:** Packaging the simulation environment into standalone containers to ensure it runs identically across any operating system or cloud environment.
3.  **Interactive Dashboards:** Building a local dashboard to dynamically visualize the timeseries data. Users will be able to scrub through the timeline and watch the scheduler dispatch tasks as the carbon intensity fluctuates.
4.  **Automated Integrity Pipelines:** Setting up automated pipelines to run regression tests and a small deterministic simulation on every change, protecting the integrity of the physics engine and mathematical invariants.

---
---

## Part 2: Technical Poster Presentation Template

*Use this blueprint for designing an architecture-focused presentation poster.*

### Title Section
*   **Title**: Carbon-Aware Cloud Resource Scheduling
*   **Subtitle**: A Deterministic, Discrete-Event Simulation Platform for Green Datacenters
*   **Keywords**: Cloud Architecture, Green IT, Event-Driven Simulation, Distributed Systems, Carbon Intensity.

### Panel 1: The Core Problem
*   **Context**: Datacenters run continuously, often pulling power when the grid relies heavily on coal and gas.
*   **The Challenge**: Standard First-Come, First-Served (FCFS) schedulers are carbon-agnostic. Delaying workloads blindly causes SLA violations.
*   **The Goal**: Engineer a robust simulation pipeline to implement Carbon-Aware scheduling algorithms that mathematically guarantee SLA compliance while minimizing emissions.

### Panel 2: System Architecture & Data Pipelines
*   **Architecture Flow**:
    *   *Ingestion*: Azure VM Traces $\rightarrow$ Data Processor $\rightarrow$ SLA Generator.
    *   *Grid Data*: NESO System $\rightarrow$ Temporal Aligner (30-min intervals).
    *   *Engine*: Event Queue $\rightarrow$ Active Scheduler $\rightarrow$ Node Allocation.

### Panel 3: Physics & Mathematical Engine
*   *(Include these exact formulas on the poster to demonstrate technical rigor)*
*   **Utilization to Power (Watts)**: $P(u) = P_{idle} + (P_{max} - P_{idle}) \times u$
*   **Power to Energy (kWh)**: $E = \frac{P \times \Delta t}{3,600,000}$
*   **Energy to Emissions**: $\text{CO}_2\text{e} = E \times I(t)$ (where $I(t)$ is real-time grid intensity).

### Panel 4: The Schedulers & Decision Logic
*   **FCFS (Baseline)**: Binds tasks immediately upon arrival to available vCPU/Memory.
*   **Threshold Scheduler**:
    *   *Blocker*: Defers tasks if Grid Carbon exceeds the configured maximum threshold.
    *   *The "FORCE_RUN" Safety Valve*: Continuously calculates Slack ($Deadline - Expected Completion$). If Slack hits 0, the threshold is overridden, guaranteeing strict SLA compliance.

### Panel 5: Artifacts & Outputs
*   **Configuration**: 100% configuration-file driven (no hardcoded state).
*   **Output Generation**:
    *   KPI Metrics (Total Carbon, Energy, Makespan).
    *   Audit trail of all `FORCE_RUN` and deferral events.
*   *(Visual Layout)*: Include a sample Gantt chart generated by the platform showing tasks actively avoiding the "peaks" of the carbon intensity curve.

### Panel 6: Engineering Roadmap
*   **Spatial Shifting**: Enabling cross-region workload routing.
*   **Containerization**: Sandboxing the pipeline for universal deployment.
*   **Observability**: Developing an interactive dashboard for real-time telemetry playback.
*   **Automated Validation**: Enforcing strict mathematical invariant tests on all structural changes.
