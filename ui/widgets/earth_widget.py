"""Holographic Earth on an orbital platform (bottom-left). Lightweight: one GIF + still glow."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from core.animation_manager import TickMixin
from ui.widgets.hud import radial_glow


class EarthWidget(TickMixin, QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.bind_anim(ctx.anim)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(120, 90)
        self._t = 0.0
        self._online: bool | None = None
        self._earth = None
        self._orbit = None
        self._earth_size = QSize()
        self._orbit_size = QSize()
        self._earth_box = self._orbit_box = (0.0, 0.0, 1.0, 1.0)
        ctx.weather.updated.connect(lambda _d: self._set_online(True))
        ctx.weather.unavailable.connect(lambda why: self._set_online(False if why == "Offline" else self._online))
        ctx.theme.changed.connect(self.update)
        ctx.config.changed.connect(self._on_config)

    def _on_config(self, key: str, _value) -> None:
        if key == "ui/globe_size":
            self._refit()
            self.update()

    def _set_online(self, online: bool | None) -> None:
        self._online = online
        self.setToolTip({True: "Internet: online", False: "Internet: offline",
                         None: "Internet status unknown"}[online])
        self.update()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        a = self.ctx.assets
        self._earth = a.movie("earth/earth_rotation.gif")
        self._orbit = a.movie("earth/earth_orbit.gif") if self.ctx.anim.intensity != "Low" else None
        for h in (self._earth, self._orbit):
            if h is not None:
                h.acquire()
        self._earth_box = a.content_box("earth/earth_rotation.gif")
        self._orbit_box = a.content_box("earth/earth_orbit.gif")
        self._refit()

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        for h in (self._earth, self._orbit):
            if h is not None:
                h.release()
        self._earth = self._orbit = None

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._refit()

    def _globe(self) -> tuple[QPointF, float]:
        k = max(0.7, min(1.6, self.ctx.config.get_int("ui/globe_size") / 100.0))
        r = max(24.0, min(self.height() * 0.40, self.width() * 0.33)) * k
        return QPointF(self.width() / 2, self.height() * 0.45), r

    def _refit(self) -> None:
        _c, r = self._globe()
        dpr = self.ctx.assets.dpr
        if self._earth is not None:
            self._earth_size = self._earth.fit_zoom(QSize(int(2 * r), int(2 * r)), dpr, self._earth_box)
        if self._orbit is not None:
            self._orbit_size = self._orbit.fit_zoom(QSize(int(2 * r * 1.6), int(2 * r * 1.6)), dpr, self._orbit_box)

    @staticmethod
    def _canvas_rect(centre: QPointF, size: QSize, box) -> QRectF:
        """Canvas rectangle positioned so the artwork's centre sits on `centre`."""
        cx = (box[0] + box[2] / 2) * size.width()
        cy = (box[1] + box[3] / 2) * size.height()
        return QRectF(centre.x() - cx, centre.y() - cy, size.width(), size.height())

    def on_tick(self, dt: float, t: float) -> None:
        self._t = t
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        theme = self.ctx.theme
        c, r = self._globe()
        base = theme.c("accent") if self._online is not False else theme.c("amber")

        # orbital platform
        floor = QPointF(c.x(), c.y() + r * 1.18)
        radial_glow(p, floor, r * 1.5, base, 40)
        for scale, alpha, wide in ((1.55, 150, 1.6), (1.15, 200, 1.8), (0.75, 150, 1.4)):
            rect = QRectF(floor.x() - r * scale, floor.y() - r * scale * 0.18, 2 * r * scale, r * scale * 0.36)
            glow = QColor(base)
            glow.setAlpha(45)
            p.setPen(QPen(glow, 6))
            p.drawEllipse(rect)
            line = QColor(base)
            line.setAlpha(alpha)
            p.setPen(QPen(line, wide))
            p.drawEllipse(rect)
        # orbiting satellite on the outer ring
        ang = self._t * 0.9
        sat = QPointF(floor.x() + math.cos(ang) * r * 1.55, floor.y() + math.sin(ang) * r * 1.55 * 0.18)
        p.setPen(Qt.NoPen)
        p.setBrush(theme.c("light"))
        p.drawEllipse(sat, 3.2, 3.2)

        # glow behind the globe
        glow_pm = self.ctx.assets.pixmap("earth/earth_glow.png", QSize(int(2 * r * 1.5), int(2 * r * 1.5)))
        if glow_pm is not None:
            p.save()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
            p.setOpacity(0.7)
            lg = self.ctx.assets.logical_size(glow_pm)
            p.drawPixmap(QRectF(c.x() - lg.width() / 2, c.y() - lg.height() / 2, lg.width(), lg.height()),
                         glow_pm, QRectF(glow_pm.rect()))
            p.restore()
        else:
            radial_glow(p, c, r * 1.3, base, 50)

        # globe
        drawn = False
        if self._earth is not None and not self._earth_size.isEmpty():
            pm = self._earth.pixmap()
            if not pm.isNull():
                p.drawPixmap(self._canvas_rect(c, self._earth_size, self._earth_box), pm, QRectF(pm.rect()))
                drawn = True
        if not drawn:
            still = self.ctx.assets.pixmap("earth/earth_hologram.png", QSize(int(2 * r), int(2 * r)))
            if still is not None:
                lg = self.ctx.assets.logical_size(still)
                p.drawPixmap(QRectF(c.x() - lg.width() / 2, c.y() - lg.height() / 2, lg.width(), lg.height()),
                             still, QRectF(still.rect()))
            else:
                p.setPen(QPen(base, 1.6))
                p.setBrush(theme.c("accent2", 70))
                p.drawEllipse(c, r, r)
                p.setBrush(Qt.NoBrush)
                for k in (0.35, 0.7):
                    p.drawEllipse(c, r * k, r)
                p.drawLine(QPointF(c.x() - r, c.y()), QPointF(c.x() + r, c.y()))

        # orbit overlay
        if self._orbit is not None and not self._orbit_size.isEmpty():
            pm = self._orbit.pixmap()
            if not pm.isNull():
                p.save()
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
                p.setOpacity(0.8)
                p.drawPixmap(self._canvas_rect(c, self._orbit_size, self._orbit_box), pm, QRectF(pm.rect()))
                p.restore()
        p.end()
