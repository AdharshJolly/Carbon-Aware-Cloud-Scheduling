"""YAML configuration loader with validation."""

from __future__ import annotations

from pathlib import Path

import yaml


def load_config(config_path: Path | str) -> dict:
    """Load and return a YAML configuration file as a dict.

    Args:
        config_path: Path to YAML file.

    Returns:
        Parsed configuration dictionary.

    Raises:
        FileNotFoundError: If the config file does not exist.
        yaml.YAMLError: If the file is not valid YAML.
    """
    config_path = Path(config_path)
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
    with open(config_path, encoding="utf-8") as f:
        return yaml.safe_load(f)
