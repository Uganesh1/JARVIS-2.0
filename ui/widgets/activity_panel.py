"""RECENT ACTIVITY: live, timestamped feed of real assistant events (scrolls when long)."""
from __future__ import annotations

from PySide6.QtCore import QPropertyAnimation, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter
from PySide6.QtWidgets import QFrame, QGraphicsOpacityEffect, QLabel, QScrollArea, QVBoxLayout, QWidget

from ui.widgets.hud import HudPanel
from utils.logger import get_logger

log = get_logger("activity")
MAX_ROWS = 80

_KIND_COLOUR = {
    "start": "green", "voice": "accent", "command": "light", "executed": "green", "app": "accent",
    "search": "purple", "music": "purple", "system": "amber", "info": "dim", "error": "red",
    "success": "green",
}


class ActivityRow(QWidget):
    def __init__(self, ctx, event) -> None:
        super().__init__()
        self.ctx, self.event = ctx, event
        self.setFixedHeight(round(32 * ctx.scale))
        self.setToolTip(event.text)

    def paintEvent(self, _event) -> None:  # noqa: N802
        ctx, theme, scale = self.ctx, self.ctx.theme, self.ctx.scale
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        col = theme.c(_KIND_COLOUR.get(self.event.kind, "accent"))
        h = self.height()
        cy = h / 2
        glow = QColor(col)
        glow.setAlpha(60)
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QRectF(4, cy - 8, 16, 16))
        p.setBrush(col)
        p.drawEllipse(QRectF(8, cy - 4, 8, 8))

        time_font = ctx.assets.font("body", 12.5 * scale)
        time_text = self.event.time.strftime("%H:%M")
        fm_t = QFontMetrics(time_font)
        tw = fm_t.horizontalAdvance(time_text) + 4
        p.setFont(time_font)
        p.setPen(theme.c("dim"))
        p.drawText(QRectF(self.width() - tw, 0, tw, h), Qt.AlignVCenter | Qt.AlignRight, time_text)

        font = ctx.assets.font("ui", 15 * scale, bold=True)
        p.setFont(font)
        p.setPen(theme.c("text") if self.event.kind != "error" else theme.c("red").lighter(130))
        text = QFontMetrics(font).elidedText(self.event.text, Qt.ElideRight, self.width() - tw - 34)
        p.drawText(QRectF(28, 0, self.width() - tw - 32, h), Qt.AlignVCenter | Qt.AlignLeft, text)
        p.setPen(theme.c("accent", 28))
        p.drawLine(26, h - 1, self.width() - 4, h - 1)
        p.end()


class ActivityPanel(HudPanel):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, "RECENT ACTIVITY", icon="icons/notification.svg", glyph="history",
                         frame_asset="panels/right_panel.png", parent=parent)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.viewport().setAutoFillBackground(False)
        container = QWidget()
        container.setAutoFillBackground(False)
        self._list = QVBoxLayout(container)
        self._list.setContentsMargins(0, 0, 0, 0)
        self._list.setSpacing(0)
        self._list.addStretch(1)
        self.scroll.setWidget(container)
        self.body.addWidget(self.scroll, 1)
        self._empty = QLabel("No activity yet")
        self._empty.setProperty("role", "caption")
        self._empty.setAlignment(Qt.AlignCenter)
        self._list.insertWidget(0, self._empty)
        self._rows: list[ActivityRow] = []
        for event in reversed(list(ctx.events.history)):
            self._add(event, animate=False)
        ctx.events.activity.connect(lambda e: self._add(e, animate=True))

    def _add(self, event, animate: bool) -> None:
        self._empty.hide()
        row = ActivityRow(self.ctx, event)
        self._list.insertWidget(0, row)
        self._rows.insert(0, row)
        while len(self._rows) > MAX_ROWS:
            old = self._rows.pop()
            self._list.removeWidget(old)
            old.deleteLater()
        if animate and self.ctx.anim.intensity != "Low":
            effect = QGraphicsOpacityEffect(row)
            row.setGraphicsEffect(effect)
            anim = QPropertyAnimation(effect, b"opacity", row)
            anim.setDuration(380)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.finished.connect(lambda r=row: r.setGraphicsEffect(None))
            anim.start(QPropertyAnimation.DeleteWhenStopped)
        self.scroll.verticalScrollBar().setValue(0)
