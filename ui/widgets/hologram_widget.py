"""Central holographic AI core: layered GIF/PNG assets + procedural rotating rings.

Layer order (bottom -> top): state glow, platform, central glow, hologram circle (rotating),
rings GIF + procedural rings, AI core, energy particles, state effects (scan line / bursts).
GIF layers are limited by the animation-intensity setting so the Iris Xe iGPU stays smooth.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QSizePolicy, QWidget

from core.animation_manager import TickMixin
from core.assistant_state import AssistantState as S, STATE_INFO
from ui.widgets.hud import radial_glow
from utils.theme import lerp_color

# state -> (ring spin multiplier, pulse speed)
_MOTION = {
    S.IDLE: (1.0, 1.1), S.LISTENING: (1.5, 2.6), S.PROCESSING: (2.4, 3.2),
    S.THINKING: (3.0, 3.6), S.SPEAKING: (1.4, 2.0), S.EXECUTING: (2.0, 4.0),
    S.SUCCESS: (1.2, 1.6), S.ERROR: (0.6, 5.0),
}
_COMP = QPainter.CompositionMode
_RING_SPECS = [  # radius factor, speed deg/s, width, segments, alpha
    (1.00, 14.0, 2.2, 4, 190), (0.90, -22.0, 1.6, 6, 150), (0.80, 34.0, 2.6, 3, 170),
    (0.69, -48.0, 1.4, 8, 120),
]
_LAYERS = {
    "Low": ("core",), "Medium": ("core", "rings", "platform", "glow"),
    "High": ("core", "rings", "platform", "glow", "particles"),
}
_GLOW_ASSET = {"accent": "effects/cyan_glow.png", "light": "effects/cyan_glow.png",
               "accent2": "effects/blue_glow.png", "purple": "effects/purple_glow.png"}
_GIFS = {"core": "holograms/ai_core.gif", "rings": "holograms/hologram_rings.gif",
         "platform": "holograms/hologram_platform.gif", "particles": "holograms/energy_particles.gif"}


class HologramWidget(TickMixin, QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.bind_anim(ctx.anim)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(320, 300)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Click the core to talk to JARVIS")
        self._state = S.IDLE
        self._colour = ctx.theme.c("accent")
        self._angles = [0.0] * len(_RING_SPECS)
        self._spin = 1.0
        self._pulse_speed = 1.1
        self._pulse = 0.0
        self._t = 0.0
        self._level = 0.0
        self._burst = 0.0           # success burst 0..1 (1 = just started)
        self._circle_angle = 0.0
        self._handles: dict[str, object] = {}
        self._acquired: list[object] = []
        self._sizes: dict[str, QSize] = {}
        ctx.controller.state.changed.connect(self._on_state)
        ctx.theme.changed.connect(self.update)
        ctx.config.changed.connect(self._on_config)

    # -- lifecycle -------------------------------------------------------------------------------
    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._sync_layers()

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self._release_layers()

    def _wanted(self) -> tuple[str, ...]:
        return _LAYERS.get(self.ctx.anim.intensity, _LAYERS["Medium"])

    def _sync_layers(self) -> None:
        self._release_layers()
        self._handles = {}
        for name in self._wanted():
            handle = self.ctx.assets.movie(_GIFS[name]) if name in _GIFS else None
            if handle is not None:
                self._handles[name] = handle
                handle.acquire()
                self._acquired.append(handle)
        self._refit()

    def _release_layers(self) -> None:
        for handle in self._acquired:
            handle.release()
        self._acquired.clear()

    def _on_config(self, key: str, _value: object) -> None:
        if key == "ui/animation" and self.isVisible():
            self._sync_layers()

    # -- geometry -----------------------------------------------------------------------------------
    def _geometry(self) -> tuple[QPointF, float]:
        w, h = self.width(), self.height()
        radius = max(40.0, min(w * 0.46, h * 0.40))
        return QPointF(w / 2, h * 0.43), radius

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._refit()

    def _refit(self) -> None:
        _centre, r = self._geometry()
        dpr = self.ctx.assets.dpr
        specs = {"core": 2 * r * 0.66, "rings": 2 * r * 1.04, "particles": 2 * r * 1.0,
                 "platform": 2 * r * 1.28}
        for name, handle in self._handles.items():
            size = round(specs[name])
            self._sizes[name] = handle.fit(QSize(size, size), dpr)

    # -- state ----------------------------------------------------------------------------------------
    def _on_state(self, old, new, _detail: str) -> None:
        self._state = new
        if new == S.SUCCESS:
            self._burst = 1.0

    def mousePressEvent(self, event) -> None:  # noqa: N802
        centre, r = self._geometry()
        pos = event.position()
        if math.hypot(pos.x() - centre.x(), pos.y() - centre.y()) <= r * 0.8:
            self.ctx.controller.toggle_listening()

    # -- animation ---------------------------------------------------------------------------------------
    def on_tick(self, dt: float, t: float) -> None:
        spin_t, pulse_t = _MOTION[self._state]
        self._spin += (spin_t - self._spin) * min(1.0, dt * 3.0)
        self._pulse_speed += (pulse_t - self._pulse_speed) * min(1.0, dt * 3.0)
        self._t = t
        self._pulse = 0.5 + 0.5 * math.sin(t * self._pulse_speed)
        for i, spec in enumerate(_RING_SPECS):
            self._angles[i] = (self._angles[i] + spec[1] * self._spin * dt) % 360.0
        self._circle_angle = (self._circle_angle + 9.0 * self._spin * dt) % 360.0
        target = self.ctx.theme.c(STATE_INFO[self._state][1])
        self._colour = lerp_color(self._colour, target, min(1.0, dt * 4.0))
        level = self.ctx.controller.audio_level()
        self._level += (level - self._level) * min(1.0, dt * 10.0)
        if self._burst > 0:
            self._burst = max(0.0, self._burst - dt * 0.9)
        self.update()

    # -- painting ------------------------------------------------------------------------------------------
    def _draw_movie(self, p: QPainter, name: str, centre: QPointF, mode, opacity: float) -> bool:
        handle = self._handles.get(name)
        size = self._sizes.get(name)
        if handle is None or size is None or size.isEmpty():
            return False
        pm = handle.pixmap()
        if pm.isNull():
            return False
        p.save()
        p.setCompositionMode(mode)
        p.setOpacity(opacity)
        rect = QRectF(centre.x() - size.width() / 2, centre.y() - size.height() / 2,
                      size.width(), size.height())
        p.drawPixmap(rect, pm, QRectF(pm.rect()))
        p.restore()
        return True

    def _draw_still(self, p: QPainter, rel: str, centre: QPointF, diameter: float, mode,
                    opacity: float, angle: float = 0.0) -> bool:
        side = round(diameter)
        pm = self.ctx.assets.pixmap(rel, QSize(side, side))
        if pm is None:
            return False
        p.save()
        p.setCompositionMode(mode)
        p.setOpacity(opacity)
        p.translate(centre)
        if angle:
            p.rotate(angle)
        logical = self.ctx.assets.logical_size(pm)
        p.drawPixmap(QRectF(-logical.width() / 2, -logical.height() / 2, logical.width(),
                            logical.height()), pm, QRectF(pm.rect()))
        p.restore()
        return True

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        centre, r = self._geometry()
        col = self._colour
        pulse, level = self._pulse, self._level
        wanted = self._wanted()
        screen, plus = _COMP.CompositionMode_Screen, _COMP.CompositionMode_Plus

        # 1. state glow (coloured glow artwork when available, procedural otherwise)
        radial_glow(p, centre, r * (1.25 + 0.06 * pulse + 0.12 * level), col, int(30 + 24 * pulse))
        glow_rel = _GLOW_ASSET.get(STATE_INFO[self._state][1])
        if glow_rel:
            self._draw_still(p, glow_rel, centre, 2 * r * (1.55 + 0.05 * pulse), plus,
                             min(1.0, 0.40 + 0.30 * pulse + 0.25 * level))

        # 2. platform
        if not ("platform" in wanted and self._draw_movie(
                p, "platform", QPointF(centre.x(), centre.y() + r * 0.98), screen, 0.9)):
            self._draw_platform_fallback(p, centre, r, col)
        self._draw_floor_light(p, centre, r, col, pulse)

        # 3. central glow still
        if "glow" in wanted:
            self._draw_still(p, "holograms/central_ai_glow.png", centre, 2 * r * 1.15, plus,
                             0.38 + 0.30 * pulse)

        # 4. rotating hologram circle
        self._draw_still(p, "holograms/hologram_circle.png", centre, 2 * r * 0.98, screen,
                         0.55, self._circle_angle)

        # 4b. drifting particle texture inside the hologram sphere
        if self.ctx.anim.intensity != "Low":
            self._draw_texture(p, centre, r)

        # 5. rings (gif + always-on procedural rings)
        has_gif_rings = "rings" in wanted and self._draw_movie(p, "rings", centre, screen, 0.85)
        self._draw_rings(p, centre, r, col, faint=has_gif_rings)

        # 6. AI core
        core_d = 2 * r * 0.66 * (1.0 + 0.035 * level + 0.012 * pulse)
        drawn = False
        if "core" in wanted and self._handles.get("core") is not None:
            drawn = self._draw_movie(p, "core", centre, screen, 1.0)
        if not drawn:
            drawn = self._draw_still(p, "holograms/ai_core.png", centre, core_d,
                                     _COMP.CompositionMode_SourceOver, 1.0)
        if not drawn:
            self._draw_orb_fallback(p, centre, r * 0.33, col, pulse)

        # 7. energy particles
        if "particles" in wanted:
            self._draw_movie(p, "particles", centre, plus, 0.85)

        # 8. state effects
        self._draw_state_fx(p, centre, r, col, level)
        p.end()

    def _draw_texture(self, p: QPainter, c: QPointF, r: float) -> None:
        tile = self.ctx.assets.pixmap("effects/particle_texture.png")
        if tile is None or tile.width() < 8 or tile.height() < 8:
            return
        clip = QPainterPath()
        clip.addEllipse(c, r * 1.02, r * 1.02)
        p.save()
        p.setClipPath(clip)
        p.setCompositionMode(_COMP.CompositionMode_Plus)
        p.setOpacity(0.26 + 0.10 * self._pulse)
        ox, oy = int(self._t * 16) % tile.width(), int(self._t * 10) % tile.height()
        area = QRect(int(c.x() - r * 1.02), int(c.y() - r * 1.02), int(2.04 * r), int(2.04 * r))
        p.drawTiledPixmap(area, tile, QPoint(ox, oy))
        p.restore()

    # -- procedural pieces ------------------------------------------------------------------------------------------
    def _draw_rings(self, p: QPainter, c: QPointF, r: float, col: QColor, faint: bool) -> None:
        for i, (factor, _spd, width, segments, alpha) in enumerate(_RING_SPECS):
            radius = r * factor
            rect = QRectF(c.x() - radius, c.y() - radius, 2 * radius, 2 * radius)
            a = int(alpha * (0.45 if faint else 1.0))
            halo = QColor(col)
            halo.setAlpha(int(a * 0.28))
            line = QColor(col)
            line.setAlpha(a)
            span = 360.0 / segments
            arc = span * (0.55 if i % 2 == 0 else 0.35)
            for seg in range(segments):
                start = (self._angles[i] + seg * span) * 16
                p.setPen(QPen(halo, width * 3.4, Qt.SolidLine, Qt.RoundCap))
                p.drawArc(rect, int(start), int(arc * 16))
                p.setPen(QPen(line, width, Qt.SolidLine, Qt.RoundCap))
                p.drawArc(rect, int(start), int(arc * 16))
        # tick marks on the outer ring
        p.save()
        p.translate(c)
        p.rotate(-self._angles[0] * 0.5)
        tick = QColor(col)
        tick.setAlpha(110)
        p.setPen(QPen(tick, 1.2))
        outer = r * 1.07
        for k in range(72):
            length = 7 if k % 6 == 0 else 3
            p.drawLine(QPointF(outer, 0), QPointF(outer + length, 0))
            p.rotate(5)
        p.restore()

    def _draw_platform_fallback(self, p: QPainter, c: QPointF, r: float, col: QColor) -> None:
        base = QPointF(c.x(), c.y() + r * 1.0)
        for i, scale in enumerate((1.05, 0.82, 0.58)):
            rect = QRectF(base.x() - r * scale, base.y() - r * scale * 0.16,
                          2 * r * scale, r * scale * 0.32)
            glow = QColor(col)
            glow.setAlpha(60 - i * 12)
            p.setPen(QPen(glow, 6))
            p.drawEllipse(rect)
            line = QColor(col)
            line.setAlpha(220 - i * 40)
            p.setPen(QPen(line, 1.8))
            p.drawEllipse(rect)

    def _draw_floor_light(self, p: QPainter, c: QPointF, r: float, col: QColor, pulse: float) -> None:
        """Light cone rising from the platform to the core."""
        base_y = c.y() + r * 0.98
        grad = QLinearGradient(QPointF(c.x(), base_y), QPointF(c.x(), c.y() - r * 0.2))
        top, bottom = QColor(col), QColor(col)
        top.setAlpha(0)
        bottom.setAlpha(int(34 + 26 * pulse))
        grad.setColorAt(0.0, bottom)
        grad.setColorAt(1.0, top)
        path_w = r * 0.78
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        p.drawPolygon([QPointF(c.x() - path_w, base_y), QPointF(c.x() + path_w, base_y),
                       QPointF(c.x() + r * 0.35, c.y() - r * 0.2),
                       QPointF(c.x() - r * 0.35, c.y() - r * 0.2)])

    def _draw_orb_fallback(self, p: QPainter, c: QPointF, radius: float, col: QColor, pulse: float) -> None:
        grad = QRadialGradient(c, radius)
        core = QColor(col).lighter(170)
        mid = QColor(col)
        edge = QColor(col)
        mid.setAlpha(170)
        edge.setAlpha(10)
        grad.setColorAt(0.0, core)
        grad.setColorAt(0.45, mid)
        grad.setColorAt(1.0, edge)
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        rr = radius * (1.0 + 0.05 * pulse)
        p.drawEllipse(c, rr, rr)
        p.setPen(QPen(self.ctx.theme.c("light", 200), 1.5))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(c, radius * 0.62, radius * 0.62)
        font = self.ctx.assets.font("title", radius * 0.34)
        p.setFont(font)
        p.setPen(self.ctx.theme.c("light"))
        p.drawText(QRectF(c.x() - radius, c.y() - radius, 2 * radius, 2 * radius), Qt.AlignCenter, "J.A.R.V.I.S")

    def _draw_state_fx(self, p: QPainter, c: QPointF, r: float, col: QColor, level: float) -> None:
        st, t = self._state, self._t
        if st == S.LISTENING:                       # sound-reactive expanding rings
            for k in range(3):
                phase = (t * 0.9 + k / 3.0) % 1.0
                radius = r * (0.45 + 0.7 * phase)
                ring = QColor(col)
                ring.setAlpha(int((1 - phase) * (70 + 150 * level)))
                p.setPen(QPen(ring, 2.0))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(c, radius, radius)
        elif st in (S.PROCESSING, S.THINKING, S.EXECUTING):   # scan sweep + orbit dots
            sweep = (t * (0.9 if st == S.PROCESSING else 0.6)) % 1.0
            y = c.y() - r * 0.45 + sweep * r * 0.9
            line = QColor(col)
            line.setAlpha(200)
            glow = QColor(col)
            glow.setAlpha(50)
            half = math.sqrt(max(0.0, (r * 0.45) ** 2 - (y - c.y()) ** 2)) + r * 0.12
            p.setPen(QPen(glow, 7))
            p.drawLine(QPointF(c.x() - half, y), QPointF(c.x() + half, y))
            p.setPen(QPen(line, 1.6))
            p.drawLine(QPointF(c.x() - half, y), QPointF(c.x() + half, y))
            if st == S.THINKING:
                dot = QColor(col).lighter(150)
                p.setPen(Qt.NoPen)
                p.setBrush(dot)
                for k in range(3):
                    ang = t * 2.6 + k * 2.094
                    p.drawEllipse(QPointF(c.x() + math.cos(ang) * r * 0.58,
                                          c.y() + math.sin(ang) * r * 0.58), 4.5, 4.5)
        if self._burst > 0:                         # success confirmation burst
            grow = 1.0 - self._burst
            self._draw_still(p, "effects/light_flare.png", c, 2 * r * (0.7 + 0.9 * grow),
                             _COMP.CompositionMode_Plus, min(1.0, self._burst * 1.1))
            ring = QColor(self.ctx.theme.c("green"))
            ring.setAlpha(int(200 * self._burst))
            p.setPen(QPen(ring, 3.0 + 4 * self._burst))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, r * (0.5 + 0.8 * grow), r * (0.5 + 0.8 * grow))
        if st == S.ERROR:
            flicker = 0.5 + 0.5 * math.sin(t * 14)
            red = QColor(self.ctx.theme.c("red"))
            red.setAlpha(int(40 + 70 * flicker))
            p.setPen(QPen(red, 3))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, r * 0.97, r * 0.97)
