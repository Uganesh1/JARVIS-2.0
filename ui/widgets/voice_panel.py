"""Bottom voice-interaction panel: mic, waveform, status, command text, send."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QLabel, QLineEdit, QSizePolicy, QVBoxLayout

from core.assistant_state import AssistantState as S, STATE_INFO
from ui.widgets.hud import HudPanel, draw_glyph
from ui.widgets.voice_visualizer import MicButton, VoiceVisualizer


class GlyphButton(QAbstractButton):
    """Round glyph button (send / stop / clear)."""

    def __init__(self, ctx, glyph: str, tooltip: str, parent=None) -> None:
        super().__init__(parent)
        self.ctx, self._glyph = ctx, glyph
        self._hover = False
        self.setToolTip(tooltip)
        self.setAccessibleName(tooltip)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        ctx.theme.changed.connect(self.update)

    def set_glyph(self, glyph: str) -> None:
        self._glyph = glyph
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        side = round(46 * self.ctx.scale)
        return QSize(side, side)

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        from PySide6.QtCore import QPointF, QRectF
        from PySide6.QtGui import QPen
        theme = self.ctx.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        col = theme.c("accent")
        if not self.isEnabled():
            p.setOpacity(0.35)
        c = QPointF(self.width() / 2, self.height() / 2)
        r = min(self.width(), self.height()) / 2 - 3
        p.setBrush(theme.c("accent2", 150 if self._hover else 80))
        p.setPen(QPen(col, 2.0 if self._hover else 1.5))
        p.drawEllipse(c, r, r)
        size = r * 1.0
        draw_glyph(p, self._glyph, QRectF(c.x() - size / 2, c.y() - size / 2, size, size), theme.c("light"), 2.0)
        if self.hasFocus():
            p.setPen(QPen(theme.c("light"), 1.2, Qt.DotLine))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, r + 1, r + 1)
        p.end()


class VoicePanel(HudPanel):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, "", frame_asset="panels/voice_panel.png", parent=parent)
        self.controller = ctx.controller
        lay = QHBoxLayout()
        lay.setSpacing(round(14 * ctx.scale))
        self.body.addLayout(lay, 1)

        self.mic = MicButton(ctx)
        self.mic.clicked.connect(self._mic_clicked)
        lay.addWidget(self.mic, 0, Qt.AlignVCenter)

        self.visualizer = VoiceVisualizer(ctx)
        lay.addWidget(self.visualizer, 3)

        col = QVBoxLayout()
        col.setSpacing(2)
        col.addStretch(1)
        self.status = QLabel(STATE_INFO[S.IDLE][0])
        self.status.setProperty("role", "voice-status")
        self.field = QLineEdit()
        self.field.setPlaceholderText("Type a command (English, தமிழ் or Tanglish) and press Enter…")
        self.field.setClearButtonEnabled(True)
        self.field.setMaxLength(400)
        self.field.setAccessibleName("Command text")
        self.field.returnPressed.connect(self._send)
        self.field.textChanged.connect(self._sync_buttons)
        col.addWidget(self.status)
        col.addWidget(self.field)
        col.addStretch(1)
        lay.addLayout(col, 4)

        self.send_btn = GlyphButton(ctx, "send", "Send command")
        self.send_btn.clicked.connect(self._send)
        self.stop_btn = GlyphButton(ctx, "stop", "Stop speaking")
        self.stop_btn.clicked.connect(self.controller.stop_speaking)
        self.stop_btn.hide()
        lay.addWidget(self.stop_btn, 0, Qt.AlignVCenter)
        lay.addWidget(self.send_btn, 0, Qt.AlignVCenter)

        self._clear_timer = QTimer(self)
        self._clear_timer.setSingleShot(True)
        self._clear_timer.timeout.connect(self._clear_shown)
        self._shown_text = ""
        self.controller.state.changed.connect(self._on_state)
        self.controller.transcript.connect(self._on_transcript)
        self._sync_buttons()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        side = max(54, min(104, self.height() - 22))
        if side != self.mic.width():
            self.mic.set_side(side)
        for b in (self.send_btn, self.stop_btn):
            side_b = max(34, min(52, int(side * 0.55)))
            b.setFixedSize(side_b, side_b)

    # -- actions --------------------------------------------------------------------------------------------
    def _mic_clicked(self) -> None:
        if self.controller.state.state == S.SPEAKING:
            self.controller.stop_speaking()
        self.controller.toggle_listening()

    def _send(self) -> None:
        text = self.field.text().strip()
        if not text or text == self._shown_text:
            return
        self.field.clear()
        self.controller.submit_text(text, source="text")

    def _sync_buttons(self) -> None:
        busy = self.controller.state.busy
        self.send_btn.setEnabled(bool(self.field.text().strip()) and not busy
                                 and self.field.text() != self._shown_text)

    # -- state ------------------------------------------------------------------------------------------------
    def _on_state(self, _old, new, detail: str) -> None:
        text = detail or STATE_INFO[new][0]
        if new == S.EXECUTING:
            text = f"Executing: {detail}"
        self.status.setText(text if len(text) < 90 else text[:87] + "…")
        key = STATE_INFO[new][1]
        self.status.setProperty("tone", key)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.stop_btn.setVisible(new == S.SPEAKING)
        if new == S.LISTENING:
            self._clear_shown()
        self._sync_buttons()

    def _on_transcript(self, text: str) -> None:
        self._shown_text = text
        self.field.blockSignals(True)
        self.field.setText(text)
        self.field.blockSignals(False)
        self._clear_timer.start(6000)
        self._sync_buttons()

    def _clear_shown(self) -> None:
        if self._shown_text and self.field.text() == self._shown_text:
            self.field.blockSignals(True)
            self.field.clear()
            self.field.blockSignals(False)
        self._shown_text = ""
        self._sync_buttons()
