"""Waveform visualiser (real mic level while listening, TTS envelope while speaking)
plus the glowing microphone button. Both are tick-driven and only run while visible."""
from __future__ import annotations

import math
from collections import deque

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QSizePolicy, QWidget

from core.animation_manager import TickMixin
from core.assistant_state import AssistantState as S, STATE_INFO
from ui.widgets.hud import radial_glow
from utils.theme import lerp_color

_STATE_GIF = {
    S.IDLE: "animations/pulse_animation.gif", S.LISTENING: "animations/listening_animation.gif",
    S.PROCESSING: "animations/scanning_animation.gif", S.THINKING: "animations/voice_processing.gif",
    S.SPEAKING: "animations/audio_wave.gif", S.EXECUTING: "animations/loading_animation.gif",
}


class VoiceVisualizer(TickMixin, QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.bind_anim(ctx.anim)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumHeight(36)
        self._hist: deque[float] = deque([0.0] * 160, maxlen=160)
        self._level = 0.0
        self._t = 0.0
        self._state = ctx.controller.state.state
        self._colour = ctx.theme.c(STATE_INFO[self._state][1])
        self._gif = None
        self._gif_size = QSize()
        self._flash = 0.0
        ctx.controller.state.changed.connect(self._on_state)

    # -- gif backdrop ---------------------------------------------------------------------------------
    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._set_gif(_STATE_GIF.get(self._state))

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self._set_gif(None)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self._gif is not None:
            self._gif_size = self._gif.fit(QSize(self.width(), self.height()), self.ctx.assets.dpr)

    def _set_gif(self, rel: str | None) -> None:
        if self._gif is not None:
            self._gif.release()
            self._gif = None
        if rel and self.ctx.anim.intensity != "Low":
            handle = self.ctx.assets.movie(rel)
            if handle is not None:
                self._gif = handle
                handle.acquire()
                self._gif_size = handle.fit(QSize(self.width(), self.height()), self.ctx.assets.dpr)

    def _on_state(self, _old, new, _detail: str) -> None:
        self._state = new
        if new == S.SUCCESS:
            self._flash = 1.0
        if self.isVisible():
            self._set_gif(_STATE_GIF.get(new))

    # -- animation ----------------------------------------------------------------------------------------
    def on_tick(self, dt: float, t: float) -> None:
        self._t = t
        raw = self.ctx.controller.audio_level()
        self._level += (raw - self._level) * min(1.0, dt * 14.0)
        self._hist.appendleft(self._level)
        target = self.ctx.theme.c(STATE_INFO[self._state][1])
        self._colour = lerp_color(self._colour, target, min(1.0, dt * 5.0))
        if self._flash > 0:
            self._flash = max(0.0, self._flash - dt * 1.4)
        self.update()

    def _bar_value(self, i: int, n: int) -> float:
        st, t = self._state, self._t
        x = i / max(1, n - 1)
        if st in (S.LISTENING, S.SPEAKING):
            hist = self._hist[min(len(self._hist) - 1, int(i * 1.6))]
            jitter = 0.78 + 0.22 * math.sin(i * 1.9 + t * 11)
            return max(0.04, hist * jitter * (1.0 - 0.35 * x))
        if st == S.PROCESSING:                              # scanner
            pos = (t * 0.9) % 1.0
            return 0.10 + 0.85 * math.exp(-((x - pos) ** 2) / 0.006)
        if st == S.THINKING:
            return 0.12 + 0.38 * (0.5 + 0.5 * math.sin(x * 9 - t * 4.0)) ** 2
        if st == S.EXECUTING:
            return 0.10 + 0.55 * (0.5 + 0.5 * math.sin(x * 14 - t * 9.0))
        if st == S.SUCCESS:
            return 0.12 + 0.65 * self._flash * (0.6 + 0.4 * math.sin(i * 0.7)) + 0.05
        if st == S.ERROR:
            return 0.10 + 0.12 * abs(math.sin(i * 2.3 + t * 18))
        return 0.07 + 0.05 * (0.5 + 0.5 * math.sin(x * 7 + t * 1.2))      # IDLE: slow breathing

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        if w < 20 or h < 10:
            return
        if self._gif is not None and not self._gif_size.isEmpty():
            pm = self._gif.pixmap()
            if not pm.isNull():
                p.save()
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
                p.setOpacity(0.55)
                rect = QRectF((w - self._gif_size.width()) / 2, (h - self._gif_size.height()) / 2,
                              self._gif_size.width(), self._gif_size.height())
                p.drawPixmap(rect, pm, QRectF(pm.rect()))
                p.restore()

        gap = max(2.0, 2.4 * self.ctx.scale)
        bar_w = max(2.5, 4.0 * self.ctx.scale)
        n = max(8, int(w / (bar_w + gap)))
        mid = h / 2
        base = self._colour
        for i in range(n):
            v = max(0.0, min(1.0, self._bar_value(i, n)))
            half = max(1.5, v * (h / 2 - 2))
            x = i * (bar_w + gap)
            shade = base.lighter(100 + int(60 * v))
            shade.setAlpha(int(110 + 145 * v))
            glow = QColor(base)
            glow.setAlpha(int(22 + 40 * v))
            p.setPen(Qt.NoPen)
            p.setBrush(glow)
            p.drawRoundedRect(QRectF(x - 1.5, mid - half - 1.5, bar_w + 3, 2 * half + 3), 2, 2)
            p.setBrush(shade)
            p.drawRoundedRect(QRectF(x, mid - half, bar_w, 2 * half), bar_w / 2, bar_w / 2)
        p.end()


class MicButton(TickMixin, QAbstractButton):
    """Large glowing microphone button; its ring animation reflects the assistant state."""

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.bind_anim(ctx.anim)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Microphone")
        self.setToolTip("Click to speak (click again to stop)")
        self._state = ctx.controller.state.state
        self._colour = ctx.theme.c(STATE_INFO[self._state][1])
        self._t = 0.0
        self._level = 0.0
        self._hover = False
        self._side = 84
        ctx.controller.state.changed.connect(lambda _o, n, _d: setattr(self, "_state", n))
        ctx.theme.changed.connect(self.update)

    def set_side(self, side: int) -> None:
        self._side = side
        self.setFixedSize(side, side)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self._side, self._side)

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        super().leaveEvent(event)

    def on_tick(self, dt: float, t: float) -> None:
        self._t = t
        raw = self.ctx.controller.audio_level()
        self._level += (raw - self._level) * min(1.0, dt * 12.0)
        target = self.ctx.theme.c(STATE_INFO[self._state][1])
        self._colour = lerp_color(self._colour, target, min(1.0, dt * 5.0))
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        c = QRectF(0, 0, w, h).center()
        r = min(w, h) / 2 - 4
        col, st, t, lvl = self._colour, self._state, self._t, self._level

        glow_boost = 0.25 if self._hover else 0.0
        pulse = 0.5 + 0.5 * math.sin(t * (2.4 if st == S.LISTENING else 1.1))
        radial_glow(p, c, r * (1.25 + 0.15 * pulse + 0.25 * lvl), col,
                    int(60 + 60 * pulse + 80 * lvl + 80 * glow_boost))

        # disc
        disc = QColor(self.ctx.theme.c("bg", 235))
        p.setPen(Qt.NoPen)
        p.setBrush(disc)
        rr = r * 0.80
        p.drawEllipse(c, rr, rr)

        # outer ring(s)
        halo = QColor(col)
        halo.setAlpha(70)
        p.setPen(QPen(halo, 7))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(c, rr, rr)
        ring = QColor(col)
        p.setPen(QPen(ring, 2.4))
        p.drawEllipse(c, rr, rr)

        ring_rect = QRectF(c.x() - r * 0.95, c.y() - r * 0.95, r * 1.9, r * 1.9)
        if st in (S.PROCESSING, S.THINKING, S.EXECUTING):         # spinner = processing indicator
            speed = 380 if st == S.PROCESSING else 250
            p.setPen(QPen(col.lighter(140), 3.4, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(ring_rect, int(-t * speed * 16), 100 * 16)
            p.drawArc(ring_rect, int((-t * speed + 180) * 16), 60 * 16)
        elif st == S.LISTENING:
            for k in range(2):
                phase = (t * 0.8 + k * 0.5) % 1.0
                a = QColor(col)
                a.setAlpha(int((1 - phase) * 170))
                p.setPen(QPen(a, 2))
                rad = rr + phase * r * 0.55
                p.drawEllipse(c, rad, rad)
        elif st == S.SPEAKING:
            a = QColor(col)
            a.setAlpha(150)
            p.setPen(QPen(a, 2.4))
            rad = rr + 3 + lvl * r * 0.25
            p.drawEllipse(c, rad, rad)
        else:
            dim = QColor(col)
            dim.setAlpha(110)
            p.setPen(QPen(dim, 1.4, Qt.DashLine))
            p.drawEllipse(ring_rect)

        # icon
        icon = int(rr * 1.05)
        pm = self.ctx.assets.pixmap("icons/mic.png", QSize(icon, icon))
        if pm is not None:
            lg = self.ctx.assets.logical_size(pm)
            p.drawPixmap(round(c.x() - lg.width() / 2), round(c.y() - lg.height() / 2), pm)
        else:
            self._draw_mic(p, c, rr * 0.55, col.lighter(150))
        if self.hasFocus():
            p.setPen(QPen(self.ctx.theme.c("light"), 1.5, Qt.DotLine))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, r, r)
        p.end()

    @staticmethod
    def _draw_mic(p: QPainter, c, size: float, col: QColor) -> None:
        pen = QPen(col, max(2.0, size * 0.14), Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        body = QRectF(c.x() - size * 0.32, c.y() - size * 0.85, size * 0.64, size * 1.2)
        p.drawRoundedRect(body, size * 0.32, size * 0.32)
        p.drawArc(QRectF(c.x() - size * 0.62, c.y() - size * 0.45, size * 1.24, size * 1.1),
                  200 * 16, 140 * 16)
        p.drawLine(QPointF(c.x(), c.y() + size * 0.55), QPointF(c.x(), c.y() + size * 0.85))
