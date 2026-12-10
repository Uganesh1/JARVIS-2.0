"""Colour palettes and stylesheet loading. Widgets read colours from Theme at paint time."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor

from utils.logger import get_logger
from utils.paths import STYLES_DIR

log = get_logger("theme")

_BASE = {
    "bg": "#020611", "text": "#e6f6ff", "dim": "#7fa6c4",
    "green": "#2cff9a", "amber": "#ffb020", "red": "#ff3b4e",
}

PALETTES: dict[str, dict[str, str]] = {
    "Cyan": {**_BASE, "accent": "#19d3ff", "accent2": "#1f6bff", "purple": "#8a4dff",
             "light": "#bff3ff", "panel": "#041430"},
    "Neon Purple": {**_BASE, "accent": "#b76bff", "accent2": "#5b6bff", "purple": "#ff4fd8",
                    "light": "#f0d9ff", "panel": "#12062e", "bg": "#07020f"},
    "Emerald": {**_BASE, "accent": "#27f2b0", "accent2": "#12b5ff", "purple": "#6f7bff",
                "light": "#c9ffe9", "panel": "#03201c", "bg": "#01100d"},
}


class Theme(QObject):
    changed = Signal()

    def __init__(self, name: str = "Cyan") -> None:
        super().__init__()
        self.name = name if name in PALETTES else "Cyan"

    @property
    def names(self) -> list[str]:
        return list(PALETTES)

    def set_theme(self, name: str) -> None:
        if name in PALETTES and name != self.name:
            self.name = name
            log.info("Theme changed to %s", name)
            self.changed.emit()

    def hex(self, key: str) -> str:
        return PALETTES[self.name][key]

    def c(self, key: str, alpha: int | None = None) -> QColor:
        colour = QColor(PALETTES[self.name][key])
        if alpha is not None:
            colour.setAlpha(max(0, min(255, int(alpha))))
        return colour

    def __getattr__(self, key: str) -> QColor:  # theme.accent, theme.red, ...
        if key.startswith("_") or key not in PALETTES["Cyan"]:
            raise AttributeError(key)
        return self.c(key)

    def _rgb(self, key: str) -> str:
        c = QColor(PALETTES[self.name][key])
        return f"{c.red()}, {c.green()}, {c.blue()}"

    def stylesheet(self, scale: float, families: dict[str, str]) -> str:
        path = STYLES_DIR / "theme.qss"
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            log.error("Cannot read %s: %s", path, exc)
            return ""
        tokens = {
            "%ACCENT%": self.hex("accent"), "%ACCENT2%": self.hex("accent2"),
            "%PURPLE%": self.hex("purple"), "%TEXT%": self.hex("text"),
            "%DIM%": self.hex("dim"), "%PANEL%": self.hex("panel"), "%BG%": self.hex("bg"),
            "%GREEN%": self.hex("green"), "%RED%": self.hex("red"), "%AMBER%": self.hex("amber"),
            "%ACCENT_RGB%": self._rgb("accent"), "%PANEL_RGB%": self._rgb("panel"),
            "%FS%": f"{round(15 * scale)}px", "%FS_SM%": f"{round(13 * scale)}px",
            "%FS_LG%": f"{round(19 * scale)}px",
            "%FONT_UI%": f'"{families.get("ui", "Segoe UI")}", "Segoe UI"',
            "%FONT_TITLE%": f'"{families.get("title", "Segoe UI")}", "Segoe UI"',
            "%FONT_BODY%": f'"{families.get("body", "Segoe UI")}", "Segoe UI"',
        }
        for token, value in tokens.items():
            text = text.replace(token, value)
        return text


def lerp_color(a: QColor, b: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    return QColor(
        round(a.red() + (b.red() - a.red()) * t),
        round(a.green() + (b.green() - a.green()) * t),
        round(a.blue() + (b.blue() - a.blue()) * t),
        round(a.alpha() + (b.alpha() - a.alpha()) * t),
    )
