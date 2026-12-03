"""Repo-relative locations, so scripts run from any directory on any OS."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
ALIASES_PATH = REPO_ROOT / "src" / "data" / "aliases.json"
