"""kubectl-backed controller that applies CarbonGate decisions to suspended Jobs.

Jobs opt in with the label `carbon-gate/managed=true`, are created with `spec.suspend: true`,
and carry the annotation `carbon-gate/flex-seconds` (slack after arrival + duration). The
duration comes from `spec.activeDeadlineSeconds` or the annotation `carbon-gate/duration-seconds`.
No Python Kubernetes client is needed: only `kubectl` on PATH.
"""

import json
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from carbon_aware_scheduling.k8s.gate import CarbonGate, GateDecision, GateJob

LABEL_MANAGED = "carbon-gate/managed"
ANNOTATION_FLEX = "carbon-gate/flex-seconds"
ANNOTATION_DURATION = "carbon-gate/duration-seconds"
ANNOTATION_ARRIVAL = "carbon-gate/arrival-s"
ANNOTATION_DECISION = "carbon-gate/last-decision"


@dataclass(frozen=True)
class JobView:
    """The slice of a Kubernetes Job the gate needs."""

    namespace: str
    name: str
    suspended: bool
    flex_s: float
    duration_s: float
    arrival_s: float | None


class ReplayClock:
    """Maps wall-clock time to trace time: trace_seconds = (wall - start) * speedup."""

    def __init__(self, speedup: float = 1.0, now: Callable[[], float] = time.monotonic) -> None:
        self.speedup = float(speedup)
        self._now = now
        self._t0 = now()

    def trace_seconds(self) -> float:
        return (self._now() - self._t0) * self.speedup

    def as_utc(self, start_utc: datetime) -> datetime:
        return start_utc + timedelta(seconds=self.trace_seconds())


class KubectlClient:
    """Thin kubectl wrapper; `context` pins the target cluster."""

    def __init__(self, context: str | None = None, namespace: str | None = None) -> None:
        self.context = context
        self.namespace = namespace

    def _run(self, *args: str) -> str:
        cmd = ["kubectl"]
        if self.context:
            cmd += ["--context", self.context]
        cmd += list(args)
        return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout

    def list_jobs(self) -> list[JobView]:
        scope = ["-n", self.namespace] if self.namespace else ["--all-namespaces"]
        raw = self._run("get", "jobs", *scope, "-l", f"{LABEL_MANAGED}=true", "-o", "json")
        return [parse_job(item) for item in json.loads(raw)["items"]]

    def release(self, job: JobView) -> None:
        patch = json.dumps({"spec": {"suspend": False}})
        self._run("patch", "job", job.name, "-n", job.namespace, "--type=merge", "-p", patch)

    def annotate(self, job: JobView, key: str, value: str) -> None:
        self._run("annotate", "job", job.name, "-n", job.namespace, f"{key}={value}", "--overwrite")


def parse_job(item: dict[str, Any]) -> JobView:
    """Convert a kubectl JSON Job into a JobView."""
    meta = item["metadata"]
    ann = meta.get("annotations") or {}
    spec = item.get("spec", {})
    duration = float(ann.get(ANNOTATION_DURATION, spec.get("activeDeadlineSeconds", 0)) or 0)
    arrival = ann.get(ANNOTATION_ARRIVAL)
    return JobView(
        namespace=meta.get("namespace", "default"),
        name=meta["name"],
        suspended=bool(spec.get("suspend", False)),
        flex_s=float(ann.get(ANNOTATION_FLEX, 0) or 0),
        duration_s=duration,
        arrival_s=float(arrival) if arrival is not None else None,
    )


def reconcile(
    client: KubectlClient, gate: CarbonGate, now_s: float
) -> list[tuple[JobView, GateDecision]]:
    """One control pass: decide for every suspended managed Job and release the ready ones."""
    results: list[tuple[JobView, GateDecision]] = []
    for job in client.list_jobs():
        if not job.suspended:
            continue
        if job.duration_s <= 0.0:
            continue  # cannot reason about a job with unknown duration; leave it held
        arrival = job.arrival_s
        if arrival is None:
            arrival = now_s
            client.annotate(job, ANNOTATION_ARRIVAL, f"{now_s:.1f}")
        decision = gate.decide(GateJob(job.name, arrival, job.duration_s, job.flex_s), now_s)
        if decision.release:
            client.release(job)
        client.annotate(job, ANNOTATION_DECISION, f"{decision.action}@{now_s:.0f}s")
        results.append((job, decision))
    return results


def utc_now() -> datetime:
    return datetime.now(UTC)
