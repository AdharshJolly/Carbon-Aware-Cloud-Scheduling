## 2026-09-08T03:27:48Z

You are a Spec Miner agent extracting all detailed requirements and constraints for Milestone 1C Schedulers.

Working Directory: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/spec_miner_m1c
Authoritative Request: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/ORIGINAL_REQUEST.md
Authoritative Rulebook: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/AGENTS.md
Project Document: D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/PROJECT.md

Scope & Instructions:
1. Read ORIGINAL_REQUEST.md, AGENTS.md, and PROJECT.md carefully.
2. Mine all explicit and implicit specifications for:
   - BaseScheduler: abstract contract, methods (bind, on_task_arrival, on_task_completion, schedule_queue, get_next_wakeup_time), decision records.
   - FCFSScheduler: carbon-agnostic baseline, arrival order, resource constraints, tie-breaking, queue management.
   - ThresholdScheduler:
     * Configurable carbon intensity threshold.
     * Deferral logic: when to defer delay-tolerant tasks (CI > threshold AND a lower-CI feasible slot exists AND task can still meet deadline).
     * Non-delay-tolerant tasks behavior (must run immediately if resources available).
     * Urgency / FORCE_RUN logic: when deadline is near (remaining slack <= 0 or slack < safety window), override threshold and schedule immediately.
     * Logging fields: current CI, threshold, selected execution time, deferral duration, deadline, decision reason.
     * Re-evaluation and wakeup triggers.
   - Unit tests required in tests/unit/test_schedulers.py: coverage of FCFS ordering, threshold deferral, force-run on deadline, resource constraints, edge cases.
3. Write your complete findings to D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/spec_miner_m1c/handoff.md following the 5-component handoff protocol.
4. DO NOT write or modify any source code files. You are strictly read-only.
5. Send a message to parent when done.
