# Handoff Report: SSOT Specification Mining (Phase 0)

**Agent**: `spec_miner_p0`  
**Recipient**: `parent` (ID: `55dd9e74-ea7e-4ab2-98ac-aeeaa826d715`)  
**Timestamp**: 2026-09-07T05:28:45Z  
**Deliverables Generated**:
- `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/spec_miner_p0/spec_report.md` (Authoritative Specification Document)
- `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/spec_miner_p0/handoff.md` (This 5-Component Report)
- `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/spec_miner_p0/progress.md` (Progress Log)

---

## 1. Observation

Direct observations from source documents and filesystem tools:

1. **Source Document Verification**:
   - `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/ORIGINAL_REQUEST.md` (8,868 bytes, 251 lines) was viewed in full.
   - `D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/Carbon_Aware_Scheduling.docx` (434,381 bytes) was inspected via Python standard library `zipfile` and XML element parsing (`word/document.xml`).
2. **SSOT Document Structure**:
   - Total body elements in `word/document.xml`: 118 elements (106 paragraphs, 11 tables, 1 section property).
   - Paragraphs with text: 317. Footnotes and endnotes contain no text.
   - Two diagrams embedded in `word/media/`:
     - `57b5cd48e913e4acc230cd20dfc2ce62052a5ded.png` (1779x2474 pixels): Figure 1, "Consolidated system architecture".
     - `e8b358bf42ac26c7222f8b9e93a9f38d6a73aa30.png` (1942x1074 pixels): Figure 2, "Recommended 12-Week Schedule".
3. **Key Verbatim Findings**:
   - **De-scoping Mandate** (SSOT §1, Paragraph 21): *"Taken literally, the two implementation-plan drafts describe roughly seventeen sequential phases... That is a defensible year-long research agenda. It is not a defensible single-semester scope for a four-person team unless something is explicitly cut — and right now nothing has been."*
   - **Three Foundational Risks** (SSOT §1.1, Paragraphs 23–25):
     - Region mapping: *"The Azure Public Dataset VM traces anonymize machine, deployment, and subscription identifiers for privacy and are not documented as carrying real, named geographic regions."* (Invented join caveat).
     - SLA deadlines: *"Azure VM utilization traces carry no job deadline or SLA field. Every 'SLA violation' the evaluation engine reports is measured against a deadline the team assigns, not one present in the data."*
     - Energy model: *"The trace has no machine wattage or hardware specification, only utilization percentages. Converting utilization into power draw requires an assumed idle-to-peak power curve."*
   - **Research Questions** (SSOT §2.1, Table 37):
     - RQ1: Policy comparison (FCFS vs. Threshold vs. Adaptive).
     - RQ2: Forecast modes (Perfect foresight vs. Real NESO forecast vs. Injected error: 5%, 10%, 20%, 30%).
     - RQ3: Workload-slack sweep (0, 15m, 30m, 1h, 2h, 4h, 8h, 24h).
     - RQ4: Multi-objective evaluation (Carbon × SLA × Delay × Cost).
   - **Priority Tiering** (SSOT §4, Table 43):
     - MUST: Phase 0 contract, Azure + NESO ingestion/alignment, Energy model, SimPy + FCFS baseline, Threshold policy, Forecast-uncertainty (3 modes), Slack sweep (8 levels), Multi-objective evaluation.
     - SHOULD: Adaptive (FTL) policy, Automated experiment matrix runner.
     - COULD: Kubernetes (kind) prototype (pick max 1), Streamlit dashboard (pick max 1), Secondary dataset validation (pick max 1), Multi-region relocation.
     - WON'T: Renewable-generation-aware scheduling.
   - **Workload Schema** (SSOT §6.1, Table 57): `id`, `arrival_time`, `duration`, `cpu_request`, `memory_request`, `deadline`, `priority`, `region_constraints`, `delay_tolerance`.
   - **Energy and Carbon Model** (SSOT §6.2, Paragraph 59): $E = P \times T$ and $\text{CO}_2 = E \times \text{CI}$.
   - **CLI Golden Rule** (SSOT §10, Paragraph 78):
     `python run_experiment.py --policy threshold --forecast real --forecast-horizon 4h --workload-slack 2h`
     Outputs: `metrics.csv`, `job_results.csv`, `scheduler_log.csv`, `carbon_timeseries.csv`, `plots/`.
   - **Non-Negotiables** (`ORIGINAL_REQUEST.md`, lines 52–251): Rule 1 Project-first; Rule 5 Vertical slice first with small synthetic demo dataset; Rule 8 No fabrication; Rule 9 Policy-independent core; Rule 15 Milestone 1 "CORE PROJECT VERTICAL SLICE COMPLETE".

---

## 2. Logic Chain

1. **Step 1: Establishing Authority**: `ORIGINAL_REQUEST.md` (lines 58, 84–86) designates `Carbon_Aware_Scheduling.docx` as the Single Source of Truth (SSOT). All architectural models, formulas, and priorities must strictly derive from it.
2. **Step 2: Reconciling Scope**: Early project drafts contained 17 sprawling phases. Observation 3 confirms the SSOT author team deliberately pruned this to a 12-week schedule centered around 8 MUST-tier items, 2 SHOULD-tier items, and at most 1 COULD-tier stretch goal. Downstream agents must not attempt all stretch items.
3. **Step 3: Acknowledging Data Realities**: Ingesting Azure traces without acknowledging that region fields are anonymized and deadlines are absent would violate Rule 8 ("NO FABRICATION"). The logic dictates that the Data Alignment Layer and Workload Model must treat region alignment and deadline slack as explicit, configurable modeling assumptions.
4. **Step 4: Ensuring Policy Equivalence**: Rule 9 requires that FCFS and Threshold share an identical simulation pipeline. Thus, the domain models (`Job`, `ClusterState`), discrete-event engine (`SimPy`), power calculator, carbon emission calculator, and evaluation engine must be completely decoupled from scheduler policy logic.
5. **Step 5: Defining the Vertical Slice**: Because full Azure VM trace ingestion is multi-gigabyte and complex, Milestone 1 must prove the entire pipeline end-to-end using a deterministic synthetic workload and mock carbon series before loading the real dataset.
6. **Step 6: Synthesizing the Complete Contract**: All formulas, schemas, policies, CLI parameters, and directory layouts were compiled into `spec_report.md` as the definitive Phase 0 blueprint.

---

## 3. Caveats

1. **Secondary Datasets**: Google Cluster Traces v3 and Alibaba Cluster Traces were examined in the survey table (§5.1) but are categorized as COULD-tier stretch validation candidates. They are not required for Milestone 1 or the core study.
2. **Hardware Power Telemetry**: Neither Azure v2 nor NESO provides real-time server wattage measurements. Power is modeled as an empirical function of CPU utilization $P(u) = P_{\text{idle}} + (P_{\text{peak}} - P_{\text{idle}}) \cdot u$. Sensitivity testing of this curve is required in Phase 4.
3. **Stretch Item Selection**: The SSOT leaves the choice among Kubernetes kind prototype, Streamlit dashboard, and secondary dataset validation open (pick at most one in Weeks 10–11). It is strongly recommended to defer this decision until all MUST and SHOULD items pass quality gates.

---

## 4. Conclusion

The specification mining is complete and verified. The authoritative specification document has been created at:
`D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/spec_miner_p0/spec_report.md`

All 20 features, 10 edge cases, mathematical formulas, standardized schemas, evaluation metrics, and non-negotiable constraints have been codified. The system is ready for Phase 0 sign-off and immediate bootstrap of Milestone 1 (Core Vertical Slice).

---

## 5. Verification Method

To independently verify this specification mining report:

1. **Verify Deliverable Files**:
   ```powershell
   Test-Path "D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/spec_miner_p0/spec_report.md"
   Test-Path "D:/Ongoing Projects/Carbon-Aware-Cloud-Scheduling/.agents/spec_miner_p0/handoff.md"
   ```
2. **Verify Text Extraction from SSOT DOCX**:
   Run the following Python one-liner to confirm the 15 sections and 11 tables verbatim:
   ```powershell
   python -c "import zipfile, xml.etree.ElementTree as ET; z = zipfile.ZipFile('Carbon_Aware_Scheduling.docx'); root = ET.fromstring(z.read('word/document.xml')); ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}; print('Paragraphs:', len(root.findall('.//w:p', ns)), 'Tables:', len(root.findall('.//w:tbl', ns)))"
   ```
   *Expected Output*: `Paragraphs: 317 Tables: 11`
3. **Invalidation Condition**:
   This specification would be invalidated if the project stakeholders explicitly amend `Carbon_Aware_Scheduling.docx` to re-introduce removed stretch goals or alter the primary datasets.
