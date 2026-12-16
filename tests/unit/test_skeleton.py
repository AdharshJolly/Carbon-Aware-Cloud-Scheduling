"""Unit tests verifying project skeleton, package imports, and environment integrity."""

import sys

import pytest


@pytest.mark.unit
def test_python_version():
    """Verify that Python version is 3.11 or greater."""
    assert sys.version_info >= (3, 11), f"Python >= 3.11 required, found {sys.version}"


@pytest.mark.unit
def test_package_import_and_version():
    """Verify that the carbon_aware_scheduling root package imports cleanly with valid version."""
    import carbon_aware_scheduling

    assert hasattr(carbon_aware_scheduling, "__version__")
    assert carbon_aware_scheduling.__version__ == "0.2.0"


@pytest.mark.unit
def test_subpackages_importable():
    """Verify that all core subpackages are present and importable."""
    import carbon_aware_scheduling.cli
    import carbon_aware_scheduling.data
    import carbon_aware_scheduling.energy
    import carbon_aware_scheduling.evaluation
    import carbon_aware_scheduling.models
    import carbon_aware_scheduling.scheduler
    import carbon_aware_scheduling.simulation
    import carbon_aware_scheduling.utils

    assert carbon_aware_scheduling.data is not None
    assert carbon_aware_scheduling.models is not None
    assert carbon_aware_scheduling.energy is not None
    assert carbon_aware_scheduling.scheduler is not None
    assert carbon_aware_scheduling.simulation is not None
    assert carbon_aware_scheduling.evaluation is not None
    assert carbon_aware_scheduling.utils is not None
    assert callable(carbon_aware_scheduling.cli.main)


@pytest.mark.unit
def test_core_dependencies_importable():
    """Verify that all required core third-party dependencies are installed and importable."""
    import matplotlib
    import numpy
    import pandas
    import pyarrow
    import pydantic
    import simpy
    import yaml

    assert simpy.__version__ is not None
    assert pydantic.__version__ is not None
    assert pandas.__version__ is not None
    assert numpy.__version__ is not None
    assert matplotlib.__version__ is not None
    assert yaml.__version__ is not None
    assert pyarrow.__version__ is not None


@pytest.mark.unit
def test_project_metadata_fixture(project_metadata):
    """Verify that the shared pytest conftest fixture functions correctly."""
    assert project_metadata["name"] == "carbon-aware-cloud-scheduling"
    assert project_metadata["version"] == "0.2.0"
