"""Window background: cached composite of space art + grid + starfield + scanlines + vignette."""
from __future__ import annotations

import random

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPixmap, QRadialGradient
from PySide6.QtWidgets import QWidget

from core.animation_manager import TickMixin


class BackgroundWidget(TickMixin, QWidget):
    """Static composite (cached once per resize). Only the optional particle GIF animates."""

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.bind_anim(ctx.anim)
        self._cache: QPixmap | None = None
        self._cache_key: tuple | None = None
        self._particles = None
        self._particles_size = QSize()
        self._stars = [(random.random(), random.random(), random.random()) for _ in range(180)]
        ctx.theme.changed.connect(self._invalidate)
        ctx.config.changed.connect(self._on_config)

    def _on_config(self, key: str, _v: object) -> None:
        if key == "ui/animation":
            self._sync_particles()
        elif key == "ui/frame_images":
            self.update()

    def _invalidate(self) -> None:
        self._cache = None
        self.update()

    # -- optional animated particle layer (High intensity only: it repaints the whole window) ----------
    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._sync_particles()

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self._drop_particles()

    def _drop_particles(self) -> None:
        if self._particles is not None:
            self._particles.release()
            self._particles = None

    def _sync_particles(self) -> None:
        self._drop_particles()
        if self.ctx.anim.intensity == "High" and self.isVisible():
            handle = self.ctx.assets.movie("backgrounds/particle_background.gif")
            if handle is not None:
                self._particles = handle
                handle.acquire()
                self._particles_size = handle.fit(self.size(), self.ctx.assets.dpr)

    def on_tick(self, dt: float, t: float) -> None:
        if self._particles is not None:
            self.update()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._cache = None
        if self._particles is not None:
            self._particles_size = self._particles.fit(self.size(), self.ctx.assets.dpr)

    # -- compositing ---------------------------------------------------------------------------------------
    def _build_cache(self) -> QPixmap:
        a, theme = self.ctx.assets, self.ctx.theme
        dpr = a.dpr
        size = self.size()
        pm = QPixmap(round(size.width() * dpr), round(size.height() * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(theme.c("bg"))
        p = QPainter(pm)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        rect = QRectF(0, 0, size.width(), size.height())

        art = a.cover("backgrounds/main_background.jpg", size) or a.cover("backgrounds/space_background.jpg", size)
        if art is not None:
            p.drawPixmap(0, 0, art)
        else:                                   # procedural deep-space fallback
            grad = QLinearGradient(0, 0, 0, size.height())
            grad.setColorAt(0.0, theme.c("bg").lighter(120))
            grad.setColorAt(1.0, theme.c("bg"))
            p.fillRect(rect, grad)
            glow = QRadialGradient(size.width() / 2, size.height() * 0.45, size.width() * 0.6)
            c0 = theme.c("accent2")
            c0.setAlpha(60)
            c1 = theme.c("bg")
            c1.setAlpha(0)
            glow.setColorAt(0.0, c0)
            glow.setColorAt(1.0, c1)
            p.fillRect(rect, glow)
            p.setPen(Qt.NoPen)
            for sx, sy, sb in self._stars:
                col = QColor(210, 235, 255, int(40 + 160 * sb))
                p.setBrush(col)
                d = 0.8 + sb * 1.6
                p.drawEllipse(QRectF(sx * size.width(), sy * size.height(), d, d))

        for rel, opacity, mode in (
            ("backgrounds/starfield_overlay.png", 0.55, QPainter.CompositionMode.CompositionMode_Screen),
            ("backgrounds/grid_overlay.png", 0.35, QPainter.CompositionMode.CompositionMode_Screen),
            ("effects/scanline_overlay.png", 0.12, QPainter.CompositionMode.CompositionMode_SourceOver),
        ):
            layer = a.cover(rel, size)
            if layer is not None:
                p.save()
                p.setCompositionMode(mode)
                p.setOpacity(opacity)
                p.drawPixmap(0, 0, layer)
                p.restore()

        # vignette keeps the HUD readable against any artwork
        vig = QRadialGradient(size.width() / 2, size.height() / 2, max(size.width(), size.height()) * 0.72)
        clear, dark = QColor(0, 0, 0, 0), QColor(0, 0, 0, 170)
        vig.setColorAt(0.55, clear)
        vig.setColorAt(1.0, dark)
        p.fillRect(rect, vig)
        p.end()
        return pm

    def paintEvent(self, _event) -> None:  # noqa: N802
        if self.width() < 2 or self.height() < 2:
            return
        if self._cache is None:
            self._cache = self._build_cache()
        p = QPainter(self)
        p.drawPixmap(0, 0, self._cache)
        if self._particles is not None and not self._particles_size.isEmpty():
            pm = self._particles.pixmap()
            if not pm.isNull():
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
                p.setOpacity(0.35)
                ps = self._particles_size
                p.drawPixmap(QRectF((self.width() - ps.width()) / 2, (self.height() - ps.height()) / 2,
                                    ps.width(), ps.height()), pm, QRectF(pm.rect()))
        p.end()
