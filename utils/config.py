"""Persistent settings (QSettings, INI file) and .env loading."""
from __future__ import annotations

import getpass
import os
from pathlib import Path

from PySide6.QtCore import QObject, QSettings, Signal

from utils.envfile import SECRET_ENV_KEYS, load_env  # noqa: F401
from utils.logger import get_logger
from utils.paths import SETTINGS_FILE

log = get_logger("config")


def _default_user_name() -> str:
    """Greet the person by their own Windows account name until they type a name in Settings."""
    try:
        name = getpass.getuser().replace(".", " ").replace("_", " ").strip().title()
    except Exception:  # noqa: BLE001
        name = ""
    return name if name.lower() not in ("administrator", "user", "root", "admin") else ""


# load_env / SECRET_ENV_KEYS live in utils.envfile (pure Python); re-exported for convenience.


DEFAULTS: dict[str, object] = {
    "user/name": _default_user_name(),
    "user/city": "Sivakasi",
    "ui/theme": "Cyan",
    "ui/animation": "Medium",
    "ui/frame_images": True,
    "ui/globe_size": 100,
    "ui/robot_size": 100,
    "window/geometry": "",
    "sound/enabled": True,
    "sound/volume": 70,
    "voice/language": "en-IN",
    "voice/device": "",
    "voice/engine": "auto",
    "voice/silence_s": 1.2,
    "voice/max_s": 15,
    "tts/enabled": True,
    "tts/provider": "auto",
    "tts/rate": 100,
    "tts/voice_en": "en-IN-NeerjaNeural",
    "tts/voice_ta": "ta-IN-PallaviNeural",
    "startup/windows": False,
    "startup/greeting": True,
    "startup/maximized": True,
    "browser/default": "System default",
    "paths/music": str(Path.home() / "Music"),
    "paths/folder": str(Path.home() / "Documents"),
    "ai/provider": "auto",
    "ai/gemini_model": "",
    "ai/grok_model": "",
    "features/voice_recognition": True,
    "features/smart_search": True,
    "features/desktop_control": True,
    "features/app_launcher": True,
    "features/voice_chat": True,
}


class Config(QObject):
    changed = Signal(str, object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._qs = QSettings(str(SETTINGS_FILE), QSettings.Format.IniFormat)
        log.info("Settings file: %s", SETTINGS_FILE)

    def get(self, key: str, default: object = None) -> object:
        fallback = DEFAULTS.get(key, default)
        value = self._qs.value(key, fallback)
        if isinstance(fallback, bool):
            return value if isinstance(value, bool) else str(value).lower() in ("true", "1", "yes")
        if isinstance(fallback, int):
            try:
                return int(float(value))
            except (TypeError, ValueError):
                return fallback
        if isinstance(fallback, float):
            try:
                return float(value)
            except (TypeError, ValueError):
                return fallback
        return value if value is not None else fallback

    def get_str(self, key: str) -> str:
        return str(self.get(key, "") or "")

    def get_bool(self, key: str) -> bool:
        return bool(self.get(key, False))

    def get_int(self, key: str) -> int:
        return int(self.get(key, 0) or 0)

    def get_float(self, key: str) -> float:
        return float(self.get(key, 0.0) or 0.0)

    def set(self, key: str, value: object) -> None:
        if self._qs.contains(key) and self.get(key) == value:
            return
        self._qs.setValue(key, value)
        self._qs.sync()
        self.changed.emit(key, value)

    def sync(self) -> None:
        self._qs.sync()


def provider_env_status() -> dict[str, bool]:
    return {
        "gemini": bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")),
        "grok": bool(os.environ.get("GROK_API_KEY") or os.environ.get("XAI_API_KEY")
                     or os.environ.get("GROQ_API_KEY")),
    }
