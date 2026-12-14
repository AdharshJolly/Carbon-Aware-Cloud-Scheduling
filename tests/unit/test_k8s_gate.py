"""Carbon-gate decision and controller tests (fake kubectl client; no cluster needed)."""

from carbon_aware_scheduling.k8s import CarbonGate, GateJob, JobView, ReplayClock, reconcile
from carbon_aware_scheduling.models import CarbonTrace

HOUR = 3600.0


def _trace() -> CarbonTrace:
    # hour 0: 400 (dirty); hours 1-5: 100 (clean)
    return CarbonTrace([0.0, HOUR], [400.0, 100.0])


def test_flexible_job_is_held_then_released_when_clean() -> None:
    gate = CarbonGate(_trace(), mode="threshold", ci_limit=200.0, urgency_margin_s=600.0)
    job = GateJob("a", arrival_s=0.0, duration_s=1800.0, flex_s=4 * HOUR)
    held = gate.decide(job, 0.0)
    assert (held.release, held.action, held.current_ci) == (False, "HOLD", 400.0)
    assert held.target_time_s == HOUR
    assert gate.decide(job, HOUR).release is True


def test_deadline_forces_release_on_dirty_grid() -> None:
    gate = CarbonGate(_trace(), mode="threshold", ci_limit=200.0, urgency_margin_s=600.0)
    # slack at t=0 is 1000 s, but only 500 s remain after the margin check at t=500 -> forced
    job = GateJob("b", arrival_s=0.0, duration_s=1800.0, flex_s=1000.0)
    d = gate.decide(job, 500.0)
    assert (d.release, d.action) == (True, "FORCE_RUN")


def test_zero_flex_releases_immediately() -> None:
    gate = CarbonGate(_trace(), ci_limit=200.0)
    d = gate.decide(GateJob("c", 0.0, 600.0, 0.0), 0.0)
    assert d.release and d.action == "RELEASE"


def test_forecast_min_holds_for_cleaner_window() -> None:
    gate = CarbonGate(_trace(), mode="forecast_min", urgency_margin_s=600.0)
    d = gate.decide(GateJob("d", 0.0, 1800.0, 4 * HOUR), 0.0)
    assert not d.release and d.target_time_s == HOUR


def test_replay_clock_scales_time() -> None:
    t = [100.0]
    clock = ReplayClock(speedup=3600.0, now=lambda: t[0])
    t[0] = 102.0
    assert clock.trace_seconds() == 7200.0


class _FakeClient:
    def __init__(self, jobs: list[JobView]) -> None:
        self.jobs = jobs
        self.released: list[str] = []
        self.notes: dict[tuple[str, str], str] = {}

    def list_jobs(self) -> list[JobView]:
        return self.jobs

    def release(self, job: JobView) -> None:
        self.released.append(job.name)

    def annotate(self, job: JobView, key: str, value: str) -> None:
        self.notes[(job.name, key)] = value


def test_reconcile_releases_only_ready_jobs() -> None:
    gate = CarbonGate(_trace(), ci_limit=200.0, urgency_margin_s=600.0)
    jobs = [
        JobView("ns", "flex", True, 4 * HOUR, 1800.0, None),
        JobView("ns", "noflex", True, 0.0, 600.0, None),
        JobView("ns", "running", False, 4 * HOUR, 1800.0, 0.0),
        JobView("ns", "noduration", True, 4 * HOUR, 0.0, None),
    ]
    client = _FakeClient(jobs)
    out = reconcile(client, gate, 0.0)  # type: ignore[arg-type]
    assert client.released == ["noflex"]
    assert {j.name for j, _ in out} == {"flex", "noflex"}
    assert client.notes[("flex", "carbon-gate/arrival-s")] == "0.0"
