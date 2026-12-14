# Technical Defense & Q&A Cheat Sheet
**Project**: Carbon-Aware Cloud Resource Scheduling Platform

*Keep this sheet handy during your presentation Q&A. If the faculty asks about the "physics" or mathematical validity of your simulation, use these exact formulas and explanations.*

---

## 1. How do you calculate Server Power Consumption?
**The Question**: "How do you know how much power a server is drawing if this is just a software simulation?"
**The Answer**: "We use a calibrated **Linear Utilization Power Model**. We know that a server draws a baseline amount of power just by being turned on (Idle Power), and a maximum amount under 100% load. We calculate the instantaneous power dynamically based on how many CPU cores are currently allocated."

**The Formula**:
`P(u) = P_idle + (P_max - P_idle) * u`
*   `P(u)`: Instantaneous Power in Watts
*   `P_idle`: Power when doing nothing (e.g., 50W)
*   `P_max`: Power at 100% CPU utilization (e.g., 200W)
*   `u`: Current CPU utilization percentage (0.0 to 1.0)

---

## 2. How do you calculate Energy (kWh) from Power?
**The Question**: "Your simulation jumps forward in time. How do you accurately calculate the total energy consumed during those jumps?"
**The Answer**: "Because our SimPy engine is discrete-event, we calculate the energy for every discrete interval ($\Delta t$). We take the instantaneous power calculated previously, multiply it by the duration of the event in seconds, and convert it to Kilowatt-hours."

**The Formula**:
`E = (P * Δt) / 3,600,000`
*   `E`: Energy consumed in kWh
*   `P`: Instantaneous Power in Watts
*   `Δt`: The time interval in seconds (Wait time between simulation events)
*   *Note: We divide by 3,600,000 to convert Watt-seconds (Joules) into Kilowatt-hours.*

---

## 3. How do you calculate Carbon Emissions?
**The Question**: "How exactly is the Carbon Intensity data applied to the workloads?"
**The Answer**: "We use a **Zero-Order Hold step interpolation** on the Great Britain NESO grid data. This means whatever the carbon intensity is at the start of a simulation interval, we hold it constant for that interval. We simply multiply the interval's energy by that exact carbon intensity."

**The Formula**:
`Emissions = E * CI(t)`
*   `Emissions`: Total grams of CO2 equivalent (gCO2e)
*   `E`: Energy consumed in the interval (kWh)
*   `CI(t)`: The Grid Carbon Intensity at that specific time (gCO2e/kWh)

---

## 4. How does the 'Force-Run' SLA guarantee actually work?
**The Question**: "You claim zero SLA violations. How does the scheduler mathematically know when to panic and run a job?"
**The Answer**: "Every time the scheduler wakes up, it calculates the **Remaining Slack** for every job sitting in the deferred queue. Slack is the maximum amount of time a job can be delayed before it becomes physically impossible to finish before its deadline. If the slack drops to zero or below, the scheduler overrides the carbon threshold and dispatches the job immediately."

**The Formula**:
`Slack = Deadline - (Current Time + Expected Duration)`
*   If `Slack > 0`: The job is safe to keep delaying.
*   If `Slack <= 0`: **ACTION: FORCE_RUN**. The job must start right now.

---

## 5. Why did you use SimPy instead of standard looping?
**The Question**: "Why did you build a discrete-event simulator instead of just using a standard `for loop` through the timestamps?"
**The Answer**: "A standard loop ticking every second would be computationally massive and very slow. **Discrete-Event Simulation (SimPy)** allows the engine to 'sleep' and instantly jump forward in time to the next important event—like a job arriving, a job finishing, or the grid carbon changing. This makes our engine capable of simulating months of datacenter traffic in just a few seconds while retaining 100% mathematical precision."
