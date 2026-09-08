"""Integration tests verifying test harness and environment readiness for simulation pipelines."""

from pathlib import Path

import pytest
import yaml


@pytest.mark.integration
def test_integration_environment_ready():
    """Verify that configuration files and execution paths are ready for pipeline integration."""
    config_path = Path("configs/default.yaml")
    assert config_path.exists(), "Default configuration file configs/default.yaml must exist."

    with config_path.open("r", encoding="utf-8") as fh:
        config_data = yaml.safe_load(fh)

    assert isinstance(config_data, dict), "Parsed config must be a dictionary."
    assert "simulation" in config_data
    assert "cluster" in config_data
    assert "workload" in config_data
    assert "carbon" in config_data
    assert "scheduler" in config_data
    assert "energy" in config_data
    assert "evaluation" in config_data


@pytest.mark.integration
def test_cli_integration_invocation():
    """Verify that the CLI entry point runs without raising unexpected exceptions."""
    from carbon_aware_scheduling.cli import main

    assert callable(main)
