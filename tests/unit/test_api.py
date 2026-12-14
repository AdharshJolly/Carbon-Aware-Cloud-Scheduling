"""API smoke tests: the endpoint must return engine output, not canned numbers."""

from fastapi.testclient import TestClient

from carbon_aware_scheduling.api.main import app

client = TestClient(app)


def test_presets_listed() -> None:
    ids = {p["id"] for p in client.get("/api/presets").json()}
    assert ids == {"demo-24h", "gb-2week"}


def test_run_demo_matches_invariants() -> None:
    r = client.post("/api/run", json={"preset": "demo-24h", "num_tasks": 20})
    assert r.status_code == 200
    body = r.json()
    assert body["baseline"]["carbon_savings_pct"] == 0.0
    assert body["carbon_aware"]["total_carbon_gco2"] >= 0.0
    assert 0 < len(body["series"]["baseline"]) <= 240


def test_node_sleep_cuts_carbon() -> None:
    awake = client.post("/api/run", json={"num_tasks": 20}).json()
    asleep = client.post("/api/run", json={"num_tasks": 20, "node_sleep": True}).json()
    assert asleep["baseline"]["total_carbon_gco2"] < awake["baseline"]["total_carbon_gco2"]


def test_bad_input_rejected() -> None:
    assert client.post("/api/run", json={"preset": "nope"}).status_code == 422
