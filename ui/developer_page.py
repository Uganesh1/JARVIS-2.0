"""Developer page: credits for Cosmic Author. All content comes from utils/credits.py (compiled in)."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ui.widgets.hud import HudPanel
from utils import credits
from utils.constants import APP_TITLE, APP_VERSION


class DeveloperPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(14)

        # ---- identity ------------------------------------------------------------------------
        left = HudPanel(ctx, "DEVELOPER", glyph="star", frame_asset="panels/left_panel.png")
        logo = QLabel()
        logo.setAlignment(Qt.AlignCenter)
        pm = ctx.assets.pixmap("logo/jarvis_logo.png", QSize(140, 140))
        if pm is not None:
            logo.setPixmap(pm)
        else:
            logo.setText("★")
            logo.setProperty("role", "bigmark")
        name = QLabel(credits.AUTHOR_NAME)
        name.setProperty("role", "about-title")
        name.setAlignment(Qt.AlignCenter)
        tag = QLabel(credits.TAGLINE)
        tag.setProperty("role", "about-sub")
        tag.setAlignment(Qt.AlignCenter)
        tag.setWordWrap(True)
        built = QLabel(f"{APP_TITLE}  ·  v{APP_VERSION}")
        built.setProperty("role", "caption")
        built.setAlignment(Qt.AlignCenter)
        left.body.addStretch(1)
        for w in (logo, name, tag, built):
            left.body.addWidget(w)
        left.body.addStretch(1)
        root.addWidget(left, 4)

        # ---- links ---------------------------------------------------------------------------
        right = HudPanel(ctx, "CONTACT & SUPPORT", glyph="info", frame_asset="panels/right_panel.png")
        box = QVBoxLayout()
        box.setSpacing(10)

        contact = QLabel("Contact")
        contact.setProperty("role", "feature")
        box.addWidget(contact)
        self.github_btn = self._link_button("GitHub  ·  " + credits.GITHUB_URL.replace("https://", ""),
                                            credits.GITHUB_URL)
        box.addWidget(self.github_btn)

        support = QLabel("Support the project")
        support.setProperty("role", "feature")
        box.addSpacing(8)
        box.addWidget(support)
        url, exact = credits.star_url()
        self.star_btn = self._link_button("★  Star / like the repository", url)
        self.star_btn.setProperty("variant", "primary")
        box.addWidget(self.star_btn)
        note = QLabel("Opens the repository on GitHub. Press the ★ Star button there." if exact else
                      "Opens the developer's GitHub repositories. Open the J.A.R.V.I.S repository and press ★ Star.")
        note.setProperty("role", "caption")
        note.setWordWrap(True)
        box.addWidget(note)

        insta = credits.safe_url(credits.INSTAGRAM_URL)
        if insta:
            box.addSpacing(8)
            self.insta_btn = self._link_button("Instagram", insta)
            box.addWidget(self.insta_btn)

        if not credits.is_intact():
            warn = QLabel("⚠ This build's credits were modified and may not be the original J.A.R.V.I.S.")
            warn.setProperty("role", "caption")
            warn.setProperty("tone", "warn")
            warn.setWordWrap(True)
            box.addSpacing(10)
            box.addWidget(warn)

        box.addStretch(1)
        right.body.addLayout(box, 1)
        root.addWidget(right, 7)

    def _link_button(self, text: str, url: str) -> QPushButton:
        btn = QPushButton(text)
        btn.setCursor(Qt.PointingHandCursor)
        safe = credits.safe_url(url)
        btn.setEnabled(bool(safe))
        btn.setToolTip(safe or "Link not set")
        btn.clicked.connect(lambda _=False, u=safe: u and QDesktopServices.openUrl(QUrl(u)))
        return btn
