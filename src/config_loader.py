from pathlib import Path
import yaml


def load_config(path: str = "config/config.yaml") -> dict:
    """
    Load YAML config file as a dictionary.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    with p.open("r") as f:
        return yaml.safe_load(f)