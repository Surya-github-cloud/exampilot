"""Non-secret user settings, stored as JSON. API keys are never written here."""
import json
import logging
import os
from dataclasses import asdict, dataclass, field, fields

from . import paths

log = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.8-flash"

DEFAULT_SHORTCUTS = {
    "open_image": "Ctrl+O",
    "paste_image": "Ctrl+Shift+V",
    "ask": "Ctrl+Return",
    "cancel": "Esc",
    "clear": "Ctrl+L",
    "copy_answer": "Ctrl+Shift+C",
    "history": "Ctrl+H",
    "settings": "Ctrl+,",
    "compact": "Ctrl+M",
}


@dataclass
class Settings:
    model: str = DEFAULT_MODEL
    timeout_seconds: int = 90
    tesseract_path: str = ""
    ocr_language: str = "eng"
    save_history: bool = True
    always_on_top: bool = True
    minimize_to_tray: bool = True
    practice_mode: bool = False
    global_hotkey: str = "Ctrl+Alt+E"
    accepted_use_notice: bool = False
    shortcuts: dict = field(default_factory=lambda: dict(DEFAULT_SHORTCUTS))


def load() -> Settings:
    settings = Settings()
    path = paths.config_file()
    if not path.exists():
        return settings
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("settings root is not an object")
    except (OSError, ValueError) as exc:
        log.warning("Settings unreadable, using defaults: %s", exc)
        return settings
    for item in fields(Settings):
        value = raw.get(item.name)
        current = getattr(settings, item.name)
        if type(value) is not type(current):
            continue
        if item.name == "shortcuts":
            current.update({k: v for k, v in value.items() if k in current and isinstance(v, str)})
        else:
            setattr(settings, item.name, value)
    settings.timeout_seconds = min(max(settings.timeout_seconds, 10), 600)
    return settings


def save(settings: Settings) -> None:
    path = paths.config_file()
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(asdict(settings), indent=2), encoding="utf-8")
    os.replace(temp, path)
