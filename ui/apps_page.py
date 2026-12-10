"""Apps page: safe launcher for built-in Windows tools and Start-Menu applications."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton,
                               QWidget)

from integrations.application_launcher import BUILTIN_APPS, IS_WINDOWS
from integrations.command_router import ActionPlan
from ui.widgets.hud import HudPanel

_KEY_ROLE = int(Qt.ItemDataRole.UserRole)
_PATH_ROLE = _KEY_ROLE + 1
_NAME_ROLE = _KEY_ROLE + 2


class AppsPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        panel = HudPanel(ctx, "APPLICATION LAUNCHER", glyph="grid", frame_asset="panels/left_panel.png")
        root.addWidget(panel)

        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search applications…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        self.count = QLabel("")
        self.count.setProperty("role", "caption")
        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self._reload)
        self.launch_btn = QPushButton("Launch")
        self.launch_btn.setProperty("variant", "primary")
        self.launch_btn.clicked.connect(self._launch_selected)
        top.addWidget(self.search, 1)
        top.addWidget(self.count)
        top.addWidget(self.refresh_btn)
        top.addWidget(self.launch_btn)
        panel.body.addLayout(top)

        self.list = QListWidget()
        self.list.setAlternatingRowColors(False)
        self.list.setUniformItemSizes(True)
        self.list.itemDoubleClicked.connect(self._launch_item)
        self.list.itemActivated.connect(self._launch_item)
        panel.body.addWidget(self.list, 1)
        self.note = QLabel("")
        self.note.setProperty("role", "caption")
        self.note.setWordWrap(True)
        panel.body.addWidget(self.note)

        ctx.catalog.loaded.connect(self._populate)
        self._populate(ctx.catalog.apps)
        if not IS_WINDOWS:
            self.note.setText("Application discovery and launching work on Windows only.")

    def _reload(self) -> None:
        self.note.setText("Scanning the Start Menu…")
        self.ctx.catalog.refresh()

    def _populate(self, apps: list) -> None:
        self.list.clear()
        header_font = self.list.font()
        header_font.setBold(True)
        for key, (name, _target) in BUILTIN_APPS.items():
            item = QListWidgetItem(f"⚙  {name}   (built-in)")
            item.setData(_KEY_ROLE, key)
            item.setData(_PATH_ROLE, "")
            item.setToolTip("Windows built-in / common application")
            self.list.addItem(item)
        for app in apps:
            item = QListWidgetItem(f"▣  {app.name}")
            item.setData(_KEY_ROLE, "")
            item.setData(_PATH_ROLE, app.path)
            item.setData(_NAME_ROLE, app.name)
            item.setToolTip(app.path)
            self.list.addItem(item)
        self.count.setText(f"{len(apps)} installed · {len(BUILTIN_APPS)} built-in")
        if IS_WINDOWS:
            self.note.setText("" if apps else "No installed applications found yet (scan may still be running).")
        self._filter(self.search.text())

    def _filter(self, text: str) -> None:
        needle = text.strip().lower()
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setHidden(bool(needle) and needle not in item.text().lower())

    def _launch_selected(self) -> None:
        item = self.list.currentItem()
        if item is not None:
            self._launch_item(item)

    def _launch_item(self, item: QListWidgetItem) -> None:
        key, path = item.data(_KEY_ROLE), item.data(_PATH_ROLE)
        controller = self.ctx.controller
        if key:
            controller.run_plan(ActionPlan("open_app", key))
            return
        name = item.data(_NAME_ROLE) or item.text()
        result = controller.desktop.launch_installed_path(name, path)
        self.ctx.events.log_activity("app" if result.ok else "error", result.activity)
        if not result.ok:
            self.ctx.events.toast("error", "Could not launch", result.message)
        else:
            self.ctx.events.toast("success", "Launching", name)
