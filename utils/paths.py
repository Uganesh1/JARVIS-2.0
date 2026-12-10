"""Central, location-independent path resolution (never relies on the CWD)."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _project_root() -> Path:
    if getattr(sys, "frozen", False):  # PyInstaller bundle
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


def _user_data_root() -> Path:
    """Writable per-user folder. Installed app: %APPDATA%\\JARVIS. From source: the project folder."""
    if getattr(sys, "frozen", False):
        base = os.environ.get("APPDATA") or os.environ.get("XDG_CONFIG_HOME") or str(Path.home())
        return Path(base) / "JARVIS"
    return _project_root()


PROJECT_ROOT = _project_root()
USER_DATA_DIR = _user_data_root()

ASSETS_DIR = PROJECT_ROOT / "assets"                 # bundled with the program
FONTS_DIR = PROJECT_ROOT / "fonts"
# Files the user adds or replaces. From source these are the same folders; in the installed app they live
# in %APPDATA%\\JARVIS so they survive updates and never need admin rights.
USER_ASSETS_DIR = USER_DATA_DIR / "assets" if USER_DATA_DIR != PROJECT_ROOT else ASSETS_DIR
USER_FONTS_DIR = USER_DATA_DIR / "fonts" if USER_DATA_DIR != PROJECT_ROOT else FONTS_DIR
BACKUP_DIR = USER_DATA_DIR / "asset_backup"
STYLES_DIR = PROJECT_ROOT / "styles"

LOGS_DIR = USER_DATA_DIR / "logs"
ENV_FILE = USER_DATA_DIR / ".env"
SETTINGS_FILE = USER_DATA_DIR / "settings.ini"


def asset_path(relative: str) -> Path:
    """Resolve a path relative to the assets folder (forward slashes accepted)."""
    parts = relative.replace("\\", "/").split("/")
    mine = USER_ASSETS_DIR.joinpath(*parts)
    if USER_ASSETS_DIR != ASSETS_DIR and mine.is_file():     # the user's own file wins over the bundled one
        return mine
    return ASSETS_DIR.joinpath(*parts)


def user_asset_path(relative: str) -> Path:
    """Where a user-supplied replacement for `relative` is written."""
    return USER_ASSETS_DIR.joinpath(*relative.replace("\\", "/").split("/"))


def font_path(name: str) -> Path:
    mine = USER_FONTS_DIR / name
    return mine if mine.is_file() else FONTS_DIR / name


def ensure_dirs() -> None:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
