"""Home page: the main futuristic dashboard (responsive grid, no fixed pixel positions)."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QGridLayout, QWidget

from integrations.command_router import ActionPlan
from ui.widgets.activity_panel import ActivityPanel
from ui.widgets.earth_widget import EarthWidget
from ui.widgets.hologram_widget import HologramWidget
from ui.widgets.hud import HudPanel
from ui.widgets.quick_action_button import FeatureRow, QuickActionButton
from ui.widgets.robot_assistant_widget import RobotAssistantWidget
from ui.widgets.system_monitor_widget import SystemMonitorWidget
from ui.widgets.voice_panel import VoicePanel

FEATURES = [
    ("voice_recognition", "Voice Recognition", "icons/mic.png", None),
    ("smart_search", "Smart Search", "icons/search.svg", None),
    ("desktop_control", "Desktop Control", None, "monitor"),
    ("app_launcher", "Application Launcher", None, "grid"),
    ("voice_chat", "Voice Chat", None, "chat"),
]


class QuickActionsPanel(HudPanel):
    open_tools = Signal()

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, "QUICK ACTIONS", glyph="stats", frame_asset="panels/left_panel.png", parent=parent)
        c = ctx.controller
        grid = QGridLayout()
        grid.setSpacing(round(8 * ctx.scale))
        buttons = [
            ("Voice Assistant", "icons/mic.png", "Start / stop listening", c.toggle_listening),
            ("Open Browser", "icons/browser.png", "Open your default web browser",
             lambda: c.run_plan(ActionPlan("open_website", "google"))),
            ("Play Music", "icons/music.png", "Play music from your music folder (or YouTube Music)",
             lambda: c.run_plan(ActionPlan("play_music", ""))),
            ("Open Folder", "icons/folder.png", "Open your configured folder",
             lambda: c.run_plan(ActionPlan("open_folder", ""))),
            ("Calculator", "icons/calculator.png", "Launch Windows Calculator",
             lambda: c.run_plan(ActionPlan("open_app", "calculator"))),
            ("More Tools", None, "Open the Tools page", self.open_tools.emit),
        ]
        self.buttons: list[QuickActionButton] = []
        for i, (label, icon, tip, fn) in enumerate(buttons):
            b = QuickActionButton(ctx, label, icon, glyph="grid" if icon is None else None, tooltip=tip)
            b.clicked.connect(fn)
            grid.addWidget(b, i // 3, i % 3)
            self.buttons.append(b)
        grid.setRowStretch(0, 1)
        grid.setRowStretch(1, 1)
        self.body.addLayout(grid, 1)


class FeaturesPanel(HudPanel):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, "AI FEATURES", glyph="chat", frame_asset="panels/right_panel.png", parent=parent)
        self.rows = []
        for key, title, icon, glyph in FEATURES:
            row = FeatureRow(ctx, key, title, icon, glyph)
            self.body.addWidget(row, 1)
            self.rows.append(row)


class Dashboard(QWidget):
    open_tools = Signal()

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        sc = ctx.scale
        g = QGridLayout(self)
        g.setContentsMargins(14, 10, 14, 10)
        g.setHorizontalSpacing(round(14 * sc))
        g.setVerticalSpacing(round(12 * sc))

        self.system = SystemMonitorWidget(ctx)
        self.quick = QuickActionsPanel(ctx)
        self.quick.open_tools.connect(self.open_tools)
        self.hologram = HologramWidget(ctx)
        self.features = FeaturesPanel(ctx)
        self.activity = ActivityPanel(ctx)
        self.earth = EarthWidget(ctx)
        self.voice = VoicePanel(ctx)
        self.robot = RobotAssistantWidget(ctx)

        g.addWidget(self.system, 0, 0)
        g.addWidget(self.quick, 1, 0)
        g.addWidget(self.hologram, 0, 1, 2, 1)
        g.addWidget(self.features, 0, 2)
        g.addWidget(self.activity, 1, 2)
        g.addWidget(self.earth, 2, 0)
        g.addWidget(self.voice, 2, 1)
        g.addWidget(self.robot, 2, 2)

        g.setColumnStretch(0, 27)
        g.setColumnStretch(1, 44)
        g.setColumnStretch(2, 29)
        g.setRowStretch(0, 10)
        g.setRowStretch(1, 10)
        g.setRowStretch(2, 6)
        for panel in (self.system, self.quick, self.features, self.activity):
            panel.setMinimumHeight(150)
        self.voice.setMinimumHeight(96)
