"""Run-at-login registration (Windows, current user only)."""
from __future__ import annotations

import sys
from pathlib import Path

from utils.logger import get_logger
from utils.paths import PROJECT_ROOT

log = get_logger("startup")
_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_NAME = "JARVIS"


def supported() -> bool:
    return sys.platform == "win32"


def _command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    runner = pythonw if pythonw.is_file() else exe
    return f'"{runner}" "{PROJECT_ROOT / "main.py"}"'


def is_enabled() -> bool:
    if not supported():
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _KEY) as key:
            winreg.QueryValueEx(key, _NAME)
            return True
    except OSError:
        return False


def set_enabled(enabled: bool) -> bool:
    if not supported():
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, _NAME, 0, winreg.REG_SZ, _command())
            else:
                try:
                    winreg.DeleteValue(key, _NAME)
                except FileNotFoundError:
                    pass
        log.info("Start with Windows: %s", enabled)
        return True
    except OSError as exc:
        log.error("Could not update startup entry: %s", exc)
        return False
