# Capstone Presentation Script (4-Person Team)
**Project**: Carbon-Aware Cloud Resource Scheduling Platform
**Estimated Time**: 15-20 minutes

*Note: This script is divided into four professional roles. Adjust the names and roles as they fit your actual team dynamics.*

---

## Part 1: Speaker 1 (Project Lead / Visionary)
*Focus: Introduction, the big picture problem, and the conceptual solution.*

### Slide 1: Title Slide
**Visual**: Platform name, the 4 team members' names, and a high-level graphic.
**Script (Speaker 1)**: 
"Hello everyone, and welcome to our capstone presentation. We are [Team Name], and today we’ll be walking you through our project: the Carbon-Aware Cloud Resource Scheduling Platform. We built a robust simulation engine to demonstrate how datacenters can drastically reduce their carbon footprint entirely through intelligent software, without needing to replace any physical hardware."

### Slide 2: The Core Problem
**Visual**: A picture of a datacenter and a chart showing a dirty grid (e.g., coal peaks).
**Script (Speaker 1)**: 
"We all know datacenters consume massive amounts of energy. But the real problem isn't just *how much* energy they use, it's *when* they use it. The power grid is a mix of renewables and fossil fuels. At noon, the grid might be powered entirely by solar, making it 'green'. But at 8:00 PM, when solar drops off, the grid relies heavily on burning natural gas or coal, making it 'dirty'. Standard datacenter schedulers are completely blind to this. They use a First-Come, First-Served approach, blindly burning dirty energy during peak hours."

### Slide 3: The Solution (Carbon-Awareness)
**Visual**: Bullet points: Temporal Shifting (Time), Spatial Shifting (Location), Demand Shaping.
**Script (Speaker 1)**: 
"Our platform solves this by treating 'Carbon Intensity'—measured in grams of CO2 per kilowatt-hour—as a primary scheduling variable. If a workload is flexible, like an overnight AI training job or a batch data sync, our scheduler will automatically pause the job when the grid is dirty, and 'shift' it to a time when the grid is green. To explain exactly how we built the architecture to simulate this, I’ll hand it over to [Speaker 2]."

---

## Part 2: Speaker 2 (Data & Domain Architect)
*Focus: The 4-layer architecture, data ingestion, and the mathematical physics.*

### Slide 4: System Architecture (The 4 Layers)
**Visual**: 4-Layer Architecture Diagram (Ingestion -> Physics Engine -> Schedulers -> Output).
**Script (Speaker 2)**: 
"Thank you. To prove this concept works mathematically, our team engineered a strict, 4-layer Python simulation platform. We heavily decoupled the actual scheduling logic from the physics engine so we could objectively test different algorithms against each other."

### Slide 5: Data Ingestion & Physics Engine
**Visual**: Microsoft Azure Logo, NESO Logo, and the Power Formula: `P(u) = P_idle + (P_max - P_idle) * u`.
**Script (Speaker 2)**: 
"In our first layer, Data Ingestion, we didn't want to use fake data. We built pipelines to ingest real-world Microsoft Azure Virtual Machine traces, and we paired that with live half-hourly carbon intensity data from the Great Britain NESO grid. 
For our second layer, the Physics Engine, we implemented a linear power model that strictly calculates server wattage based on CPU utilization, and integrates that into true energy (kWh) and carbon emissions (gCO2e). To talk about how time actually moves forward in our simulation, here is [Speaker 3]."

---

## Part 3: Speaker 3 (Simulation & Algorithm Engineer)
*Focus: SimPy discrete-event core, algorithms, and SLA safety.*

### Slide 6: Discrete-Event Core & Schedulers
**Visual**: SimPy Logo, Event Queue Graphic, FCFS vs Carbon-Aware comparison.
**Script (Speaker 3)**: 
"Thanks. For our third layer, we built the core using SimPy, a discrete-event simulation framework in Python. Instead of ticking time continuously, our engine processes time in 'event jumps'—like job arrivals or grid changes—which makes it highly scalable. On top of this engine, we built two schedulers: a baseline First-Come, First-Served (FCFS) scheduler that ignores carbon entirely, and our advanced `ThresholdScheduler` that pauses jobs if the grid carbon exceeds a certain limit."

### Slide 7: The Business Reality (SLA Safety)
**Visual**: The Slack calculation formula: `Slack = Deadline - (Current Time + Expected Duration)`.
**Script (Speaker 3)**: 
"However, the biggest hesitation companies have with carbon-aware computing is the fear of missing deadlines and breaking Service Level Agreements (SLAs). To solve this, our scheduler includes a mathematical safety valve called a 'Force-Run'. The engine continuously calculates the remaining 'slack' of every deferred job. If a job is about to miss its deadline, the scheduler overrides the carbon threshold and forces it to run immediately. This mathematically guarantees zero SLA violations. To show you this in action, I’ll hand it over to [Speaker 4]."

---

## Part 4: Speaker 4 (Frontend & QA Engineer)
*Focus: Live interactive demo, engineering standards, and conclusion.*

### Slide 8: Live Demo (The Dashboard)
**Visual**: Open the Next.js Dashboard.
**Script (Speaker 4)**: 
"Thank you. Instead of just analyzing CSV files, we built an interactive Next.js dashboard to visualize the simulation telemetry."
*(Action: Switch to the dashboard, click on 'California', and use the 'Adaptive Threshold'.)*
"Here is a live simulation. If we look at the California grid, we see the famous 'Duck Curve'—a massive drop in carbon at noon due to solar power. When I activate our Adaptive Threshold strategy, watch the blue datacenter power draw. It completely avoids the dirty evening hours, aggressively hoarding the workloads to run exactly when the sun is shining. In this scenario, we saved massive amounts on our carbon emissions and energy costs, while our Force-Run algorithm kept SLA violations at absolute zero."

### Slide 9: Engineering Quality & Next Steps
**Visual**: Test coverage metrics (141 tests, >85% coverage), GitHub Actions logo, Docker logo.
**Script (Speaker 4)**: 
"It's important to note this isn't just a prototype; it's built to production software engineering standards. The physics engine is protected by 141 automated unit and regression tests, ensuring the mathematical invariants are never broken. For the next phase of this project, we are beginning to implement Multi-Region Spatial Shifting, allowing the engine to route workloads geographically across the globe to wherever the grid is currently the greenest."

### Slide 10: Conclusion
**Visual**: Summary KPI metrics (Total Carbon Saved, Zero SLAs broken).
**Script (Speaker 4)**: 
"In conclusion, our platform mathematically proves that software-level carbon-aware scheduling can significantly decarbonize cloud computing today, without waiting for the physical grid to transition fully to renewables. Thank you from all of us, and we'd be happy to take any questions."
