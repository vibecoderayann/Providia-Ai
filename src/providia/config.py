from __future__ import annotations

from pathlib import Path

# Resolve base repository root dynamically relative to module placement
BASE_DIR = Path(__file__).resolve().parents[2]

# Operational directories
OUTPUT_DIR = BASE_DIR / "outputs"
KEY_DIR = BASE_DIR / "keys"
DATA_DIR = BASE_DIR / "data"
MODEL_DIR = BASE_DIR / "models" / "sd-turbo"

# Sub-paths for incoming data
INPUT_DIR = DATA_DIR / "input"
SAMPLES_DIR = DATA_DIR / "samples"


def ensure_project_dirs() -> None:
    """Ensure all required runtime storage structures exist on the local filesystem."""
    for folder in (OUTPUT_DIR, KEY_DIR, INPUT_DIR, SAMPLES_DIR):
        folder.mkdir(parents=True, exist_ok=True)
