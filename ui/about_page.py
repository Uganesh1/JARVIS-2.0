"""About page: identity, version, tech stack, AI providers and asset audit."""
from __future__ import annotations

import html
import sys

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QTextBrowser, QWidget

from ui.widgets.hud import HudPanel
from utils.constants import APP_TITLE, APP_VERSION, DEVELOPER, EXPECTED_ASSETS, FULL_FORM, TECH_STACK
from utils.paths import ASSETS_DIR, LOGS_DIR


class AboutPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(14)

        left = HudPanel(ctx, "ABOUT", glyph="info", frame_asset="panels/left_panel.png")
        self.logo = QLabel()
        self.logo.setAlignment(Qt.AlignCenter)
        pm = ctx.assets.pixmap("logo/jarvis_logo.png", QSize(150, 150))
        if pm is not None:
            self.logo.setPixmap(pm)
        else:
            self.logo.setText("J")
            self.logo.setProperty("role", "bigmark")
        name = QLabel(APP_TITLE)
        name.setProperty("role", "about-title")
        name.setAlignment(Qt.AlignCenter)
        full = QLabel(FULL_FORM)
        full.setProperty("role", "about-sub")
        full.setAlignment(Qt.AlignCenter)
        full.setWordWrap(True)
        left.body.addStretch(1)
        for w in (self.logo, name, full):
            left.body.addWidget(w)
        left.body.addSpacing(10)
        facts = QLabel(f"Version  {APP_VERSION}\nDeveloper  {DEVELOPER}\nPlatform  Python {sys.version.split()[0]} · "
                       f"{'Windows' if sys.platform == 'win32' else sys.platform}")
        facts.setAlignment(Qt.AlignCenter)
        facts.setProperty("role", "feature")
        left.body.addWidget(facts)
        left.body.addStretch(1)
        logs = QPushButton("Open logs folder")
        logs.setProperty("variant", "ghost")
        logs.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(LOGS_DIR))))
        left.body.addWidget(logs, 0, Qt.AlignHCenter)
        root.addWidget(left, 4)

        right = HudPanel(ctx, "TECHNOLOGY & STATUS", glyph="tools", frame_asset="panels/right_panel.png")
        self.info = QTextBrowser()
        self.info.setOpenLinks(False)
        right.body.addWidget(self.info, 1)
        row = QHBoxLayout()
        self.audit_btn = QPushButton("Re-check assets")
        self.audit_btn.clicked.connect(self.refresh)
        row.addWidget(self.audit_btn)
        row.addStretch(1)
        right.body.addLayout(row)
        root.addWidget(right, 7)
        ctx.controller.features_changed.connect(self.refresh)
        self.refresh()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.refresh()

    def refresh(self) -> None:
        theme = self.ctx.theme
        acc, dim, text = theme.hex("accent"), theme.hex("dim"), theme.hex("text")
        ok, warn = theme.hex("green"), theme.hex("amber")
        found, _missing = self.ctx.assets.audit()
        parts = [f'<h3 style="color:{acc};margin:2px 0;">Technology stack</h3><table cellspacing="4">']
        for name, desc in TECH_STACK:
            parts.append(f'<tr><td style="color:{text};font-weight:bold;">{html.escape(name)}</td>'
                         f'<td style="color:{dim};">{html.escape(desc)}</td></tr>')
        parts.append("</table>")
        parts.append(f'<h3 style="color:{acc};margin:10px 0 2px;">AI providers</h3><table cellspacing="4">')
        for info in self.ctx.ai.provider_status().values():
            state = (f'<span style="color:{ok}">configured</span>' if info["configured"]
                     else f'<span style="color:{warn}">not configured</span>')
            model = f' · model {html.escape(str(info["model"]))}' if info["configured"] else ""
            parts.append(f'<tr><td style="color:{text};font-weight:bold;">{html.escape(info["label"])}</td>'
                         f'<td>{state}<span style="color:{dim};">{model}</span></td></tr>')
        parts.append("</table>")
        parts.append(f'<h3 style="color:{acc};margin:10px 0 2px;">Artwork</h3>'
                     f'<p style="color:{ok};margin:2px 0;">Custom artwork files: {found} of {len(EXPECTED_ASSETS)} '
                     f'(all optional)</p>'
                     f'<p style="color:{dim};margin:2px 0;">Anything not provided is drawn by the built-in '
                     f'holographic graphics, so the app looks complete either way. Add files to '
                     f'<span style="color:{text}">{html.escape(str(ASSETS_DIR))}</span> any time to customise it.</p>')
        self.info.setHtml("".join(parts))
