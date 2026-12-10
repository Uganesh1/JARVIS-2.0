"""Tools page: real desktop shortcuts + live system information."""
from __future__ import annotations

import os
import platform
import sys
import time

import psutil
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QPushButton, QWidget

from integrations.command_router import ActionPlan
from ui.widgets.hud import HudPanel
from ui.widgets.quick_action_button import QuickActionButton
from utils.logger import get_logger
from utils.paths import LOGS_DIR

log = get_logger("tools")


def _bytes(n: float) -> str:
    return f"{n / 2 ** 30:.1f} GB"


def collect_system_info() -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = [
        ("Operating system", f"{platform.system()} {platform.release()} ({platform.version()[:24]})"),
        ("Machine", platform.machine() or "n/a"),
        ("Processor", platform.processor() or os.environ.get("PROCESSOR_IDENTIFIER", "n/a")),
        ("CPU cores", f"{psutil.cpu_count(logical=False) or '?'} physical / {psutil.cpu_count(logical=True)} logical"),
    ]
    freq = psutil.cpu_freq()
    if freq:
        rows.append(("CPU frequency", f"{freq.current:.0f} MHz"))
    mem = psutil.virtual_memory()
    rows.append(("Memory", f"{_bytes(mem.used)} used of {_bytes(mem.total)} ({mem.percent:.0f}%)"))
    try:
        root = os.environ.get("SystemDrive", "C:") + "\\" if sys.platform == "win32" else "/"
        disk = psutil.disk_usage(root)
        rows.append((f"Disk {root[:2]}", f"{_bytes(disk.used)} used of {_bytes(disk.total)} ({disk.percent:.0f}%)"))
    except OSError:
        pass
    battery = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    if battery:
        rows.append(("Battery", f"{battery.percent:.0f}% {'(charging)' if battery.power_plugged else '(on battery)'}"))
    uptime = time.time() - psutil.boot_time()
    rows.append(("Uptime", f"{int(uptime // 3600)} h {int(uptime % 3600 // 60)} min"))
    rows.append(("Python", f"{platform.python_version()}"))
    return rows


TOOLS = [
    ("Calculator", "icons/calculator.png", None, ActionPlan("open_app", "calculator")),
    ("Web Browser", "icons/browser.png", None, ActionPlan("open_website", "google")),
    ("File Explorer", "icons/folder.png", None, ActionPlan("open_app", "file explorer")),
    ("Notepad", None, "chat", ActionPlan("open_app", "notepad")),
    ("Task Manager", "icons/cpu.png", None, ActionPlan("open_app", "task manager")),
    ("Snipping Tool", None, "grid", ActionPlan("open_app", "snipping tool")),
    ("Screenshot", None, "monitor", ActionPlan("screenshot")),
    ("Windows Settings", "icons/settings.png", None, ActionPlan("open_app", "windows settings")),
    ("Control Panel", None, "tools", ActionPlan("open_app", "control panel")),
    ("Downloads", "icons/storage.png", None, ActionPlan("open_folder", "downloads")),
    ("Play Music", "icons/music.png", None, ActionPlan("play_music", "")),
    ("Lock Screen", "icons/power.png", None, ActionPlan("lock_screen")),
]


class ToolsPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(14)

        left = HudPanel(ctx, "DESKTOP TOOLS", glyph="tools", frame_asset="panels/left_panel.png")
        grid = QGridLayout()
        grid.setSpacing(10)
        for i, (label, icon, glyph, plan) in enumerate(TOOLS):
            b = QuickActionButton(ctx, label, icon, glyph=glyph)
            b.setMinimumSize(110, 96)
            b.clicked.connect(lambda _=False, pl=plan: ctx.controller.run_plan(ActionPlan(pl.action, pl.target)))
            grid.addWidget(b, i // 4, i % 4)
        left.body.addLayout(grid, 1)
        row = QHBoxLayout()
        logs = QPushButton("Open logs folder")
        logs.setProperty("variant", "ghost")
        logs.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(LOGS_DIR))))
        row.addWidget(logs)
        row.addStretch(1)
        left.body.addLayout(row)
        root.addWidget(left, 6)

        right = HudPanel(ctx, "SYSTEM INFORMATION", glyph="stats", frame_asset="panels/right_panel.png")
        self.table = QGridLayout()
        self.table.setHorizontalSpacing(14)
        self.table.setVerticalSpacing(8)
        right.body.addLayout(self.table)
        right.body.addStretch(1)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        right.body.addWidget(refresh, 0, Qt.AlignRight)
        root.addWidget(right, 5)
        self.refresh()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.refresh()

    def refresh(self) -> None:
        while self.table.count():
            item = self.table.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for i, (key, value) in enumerate(collect_system_info()):
            k = QLabel(key.upper())
            k.setProperty("role", "caption")
            v = QLabel(value)
            v.setWordWrap(True)
            v.setProperty("role", "feature")
            self.table.addWidget(k, i, 0, Qt.AlignTop)
            self.table.addWidget(v, i, 1)
        self.table.setColumnStretch(1, 1)
