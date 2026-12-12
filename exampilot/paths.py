"""Per-user data locations."""
import os
import sys
from pathlib import Path


def data_dir() -> Path:
    """Folder for settings, history and logs (override with EXAMPILOT_HOME)."""
    override = os.environ.get("EXAMPILOT_HOME")
    if override:
        base = Path(override)
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home())) / "ExamPilot"
    else:
        base = Path.home() / ".local" / "share" / "exampilot"
    base.mkdir(parents=True, exist_ok=True)
    return base


def config_file() -> Path:
    return data_dir() / "settings.json"


def history_file() -> Path:
    return data_dir() / "history.db"


def log_file() -> Path:
    return data_dir() / "exampilot.log"
