"""Small JARVIS robot companion with a state-driven animation and a live message bubble."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from core.animation_manager import TickMixin
from core.assistant_state import AssistantState as S, STATE_INFO
from ui.widgets.hud import chamfer_path, draw_glow_path, radial_glow, tflags

_STATE_ASSET = {
    S.LISTENING: "characters/jarvis_robot_listening.gif",
    S.PROCESSING: "characters/jarvis_robot_thinking.gif",
    S.THINKING: "characters/jarvis_robot_thinking.gif",
    S.EXECUTING: "characters/jarvis_robot_thinking.gif",
    S.SPEAKING: "characters/jarvis_robot_speaking.gif",
}
WAVE_ASSET = "characters/jarvis_robot_wave.gif"
IDLE_ASSET = "characters/jarvis_robot_idle.png"
WAVE_SECONDS = 4.0
BUBBLE_HOLD = 6.0


class RobotAssistantWidget(TickMixin, QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.bind_anim(ctx.anim)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(150, 90)
        self._state = ctx.controller.state.state
        self._t = 0.0
        self._wave_until = 0.0
        self._text = ""
        self._bubble_alpha = 0.0
        self._bubble_until = 0.0
        self._handle = None
        self._handle_rel: str | None = None
        self._size = QSize()
        self._box = (0.0, 0.0, 1.0, 1.0)        # shared artwork box of all robot animations
        self._aura = ctx.theme.c("accent")
        ctx.controller.state.changed.connect(self._on_state)
        ctx.controller.bubble.connect(self._on_bubble)
        ctx.theme.changed.connect(self.update)
        ctx.config.changed.connect(self._on_config)

    def _on_config(self, key: str, _value) -> None:
        if key == "ui/robot_size":
            self._refit()
            self.update()

    # -- events -----------------------------------------------------------------------------------
    def _on_state(self, _old, new, detail: str) -> None:
        self._state = new
        self._select_asset()

    def _on_bubble(self, text: str, mood: str) -> None:
        if text:
            self._text = text
            self._bubble_alpha = max(self._bubble_alpha, 0.01)
            self._bubble_until = self._t + BUBBLE_HOLD
        if mood == "wave":
            self._wave_until = self._t + WAVE_SECONDS
            self._select_asset()

    # -- asset handling ------------------------------------------------------------------------------
    def _wanted_asset(self) -> str:
        if self._t < self._wave_until and self._state in (S.IDLE, S.SUCCESS):
            return WAVE_ASSET
        return _STATE_ASSET.get(self._state, IDLE_ASSET)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        rels = sorted({WAVE_ASSET, *_STATE_ASSET.values()})
        self._box = self.ctx.assets.content_box(*rels)      # same zoom for every state: no size jumps
        self._select_asset(force=True)

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self._drop_handle()

    def _drop_handle(self) -> None:
        if self._handle is not None:
            self._handle.release()
        self._handle, self._handle_rel = None, None

    def _select_asset(self, force: bool = False) -> None:
        rel = self._wanted_asset()
        if rel == self._handle_rel and not force:
            return
        self._drop_handle()
        self._handle_rel = rel
        if rel.endswith(".gif") and self.isVisible() and self.ctx.anim.intensity != "Low":
            handle = self.ctx.assets.movie(rel)
            if handle is not None:
                self._handle = handle
                handle.acquire()
                self._refit()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._refit()

    def _robot_rect(self) -> QRectF:
        k = max(0.7, min(1.6, self.ctx.config.get_int("ui/robot_size") / 100.0))
        side = min(self.height() * 1.0, self.width() * 0.56) * k
        return QRectF(self.width() - side - 4, self.height() - side - 2, side, side)

    def _refit(self) -> None:
        rr = self._robot_rect()
        if self._handle is not None:
            self._size = self._handle.fit_zoom(QSize(int(rr.width()), int(rr.height())), self.ctx.assets.dpr,
                                               self._box)

    # -- animation --------------------------------------------------------------------------------------
    def on_tick(self, dt: float, t: float) -> None:
        self._t = t
        if self._wave_until and t >= self._wave_until:
            self._wave_until = 0.0
            self._select_asset()
        hold = self._state in (S.LISTENING, S.THINKING, S.PROCESSING, S.EXECUTING) and self._text
        target = 1.0 if (t < self._bubble_until or hold) else 0.0
        self._bubble_alpha += (target - self._bubble_alpha) * min(1.0, dt * 5.0)
        if self._bubble_alpha < 0.01 and target == 0.0:
            self._bubble_alpha = 0.0
        key = STATE_INFO[self._state][1]
        goal = self.ctx.theme.c(key)
        self._aura = QColor(
            round(self._aura.red() + (goal.red() - self._aura.red()) * min(1, dt * 4)),
            round(self._aura.green() + (goal.green() - self._aura.green()) * min(1, dt * 4)),
            round(self._aura.blue() + (goal.blue() - self._aura.blue()) * min(1, dt * 4)))
        self.update()

    # -- painting ------------------------------------------------------------------------------------------
    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        rr = self._robot_rect()
        self._draw_platform(p, rr)

        drawn = False
        bob = math.sin(self._t * 1.8) * 2.0
        if self._handle is not None and not self._size.isEmpty():
            pm = self._handle.pixmap()
            if not pm.isNull():
                w, h = self._size.width(), self._size.height()
                art_cx = (self._box[0] + self._box[2] / 2) * w
                art_bottom = (self._box[1] + self._box[3]) * h
                rect = QRectF(rr.center().x() - art_cx, rr.bottom() - art_bottom + bob, w, h)
                p.drawPixmap(rect, pm, QRectF(pm.rect()))
                drawn = True
        if not drawn and self._handle_rel and self._handle_rel.endswith(".png"):
            side = QSize(int(rr.width()), int(rr.height()))
            pm = self.ctx.assets.pixmap(self._handle_rel, side)
            if pm is not None:
                lg = self.ctx.assets.logical_size(pm)
                p.drawPixmap(QRectF(rr.center().x() - lg.width() / 2, rr.bottom() - lg.height() + bob,
                                    lg.width(), lg.height()), pm, QRectF(pm.rect()))
                drawn = True
        if not drawn:                       # GIF missing / loading: fall back to the idle PNG, then vector
            pm = self.ctx.assets.pixmap(IDLE_ASSET, QSize(int(rr.width()), int(rr.height())))
            if pm is not None:
                lg = self.ctx.assets.logical_size(pm)
                p.drawPixmap(QRectF(rr.center().x() - lg.width() / 2, rr.bottom() - lg.height() + bob,
                                    lg.width(), lg.height()), pm, QRectF(pm.rect()))
            else:
                self._draw_vector_robot(p, rr, bob)
        self._draw_bubble(p, rr)
        p.end()

    def _draw_platform(self, p: QPainter, rr: QRectF) -> None:
        base = QPointF(rr.center().x(), rr.bottom() - 4)
        radial_glow(p, base, rr.width() * 0.55, self._aura, 60)
        for scale, alpha in ((0.62, 200), (0.45, 140)):
            rect = QRectF(base.x() - rr.width() * scale, base.y() - rr.height() * 0.06,
                          rr.width() * scale * 2, rr.height() * 0.12)
            line = QColor(self._aura)
            line.setAlpha(alpha)
            glow = QColor(self._aura)
            glow.setAlpha(50)
            p.setPen(QPen(glow, 6))
            p.drawEllipse(rect)
            p.setPen(QPen(line, 1.6))
            p.drawEllipse(rect)

    def _draw_vector_robot(self, p: QPainter, rr: QRectF, bob: float) -> None:
        c = QPointF(rr.center().x(), rr.center().y() + bob)
        s = rr.width()
        col = self._aura
        p.setPen(QPen(col, 2.2))
        p.setBrush(self.ctx.theme.c("panel", 230))
        head = QRectF(c.x() - s * 0.26, c.y() - s * 0.36, s * 0.52, s * 0.40)
        p.drawRoundedRect(head, s * 0.1, s * 0.1)
        p.drawLine(QPointF(c.x(), head.top()), QPointF(c.x(), head.top() - s * 0.08))
        p.setBrush(col)
        p.drawEllipse(QPointF(c.x(), head.top() - s * 0.1), s * 0.03, s * 0.03)
        blink = 0.15 if (self._t % 4.0) < 0.12 else 1.0
        p.setBrush(col.lighter(160))
        p.setPen(Qt.NoPen)
        for dx in (-0.1, 0.1):
            p.drawEllipse(QPointF(c.x() + s * dx, head.center().y()), s * 0.04, s * 0.045 * blink)
        p.setPen(QPen(col, 2.2))
        p.setBrush(self.ctx.theme.c("panel", 230))
        body = QRectF(c.x() - s * 0.20, head.bottom() + s * 0.03, s * 0.40, s * 0.28)
        p.drawRoundedRect(body, s * 0.08, s * 0.08)
        p.drawEllipse(body.center(), s * 0.04, s * 0.04)

    def _draw_bubble(self, p: QPainter, rr: QRectF) -> None:
        if self._bubble_alpha <= 0.02 or not self._text:
            return
        theme, scale = self.ctx.theme, self.ctx.scale
        font = self.ctx.assets.font("body", 14 * scale)
        fm = QFontMetrics(font)
        max_w = max(80.0, rr.left() - 14)
        text_rect = fm.boundingRect(0, 0, int(max_w - 22), 400, Qt.TextWordWrap, self._text)
        w = min(max_w, text_rect.width() + 24)
        h = min(self.height() - 8.0, text_rect.height() + 18)
        rect = QRectF(rr.left() - w - 12, max(2.0, self.height() * 0.12), w, h)
        p.save()
        p.setOpacity(self._bubble_alpha)
        path = chamfer_path(rect, 9, "tl,br")
        tail = QPainterPath()
        tail.moveTo(rect.right(), rect.center().y() - 6)
        tail.lineTo(rect.right() + 11, rect.center().y() + 6)
        tail.lineTo(rect.right(), rect.center().y() + 8)
        path.addPath(tail)
        p.fillPath(path, theme.c("panel", 235))
        draw_glow_path(p, path, theme.c("accent", 230), 1.4, 0.8)
        p.setFont(font)
        p.setPen(theme.c("text"))
        p.drawText(rect.adjusted(11, 7, -11, -7), tflags(Qt.AlignLeft, Qt.AlignVCenter, Qt.TextWordWrap),
                   self._text)
        p.restore()
