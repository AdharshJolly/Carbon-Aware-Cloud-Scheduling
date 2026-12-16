"""Global pytest configuration, custom markers, and shared test fixtures."""

from pathlib import Path
from typing import Any

import pytest
import yaml


def pytest_configure(config: pytest.Config) -> None:
    """Register custom markers to adhere to --strict-markers."""
    config.addinivalue_line("markers", "e2e: end-to-end requirement tests")
    config.addinivalue_line("markers", "tier1: tier 1 feature coverage tests")
    config.addinivalue_line("markers", "tier2: tier 2 boundary and corner case tests")
    config.addinivalue_line("markers", "tier3: tier 3 cross-feature combination tests")
    config.addinivalue_line("markers", "tier4: tier 4 real-world application scenario tests")


@pytest.fixture
def project_metadata() -> dict[str, str]:
    """Return basic project metadata for testing."""
    return {
        "name": "carbon-aware-cloud-scheduling",
        "version": "0.2.0",
    }


@pytest.fixture
def default_config_path() -> Path:
    """Return path to the baseline configuration file."""
    path = Path("configs/default.yaml")
    assert path.exists(), f"Default config not found at {path}"
    return path


@pytest.fixture
def sample_config_dict(default_config_path: Path) -> dict[str, Any]:
    """Load and return the parsed default configuration dictionary."""
    with open(default_config_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


@pytest.fixture
def temp_config_file(tmp_path: Path, sample_config_dict: dict[str, Any]):
    """Factory fixture to create temporary YAML configuration files for testing."""

    def _create_config(overrides: dict[str, Any] | None = None) -> Path:
        config = dict(sample_config_dict)
        if overrides:
            for key, val in overrides.items():
                if isinstance(val, dict) and key in config and isinstance(config[key], dict):
                    config[key].update(val)
                else:
                    config[key] = val
        out_file = tmp_path / "test_config.yaml"
        with open(out_file, "w", encoding="utf-8") as f:
            yaml.dump(config, f, default_flow_style=False)
        return out_file

    return _create_config
