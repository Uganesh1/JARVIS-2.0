"""Start-up overlay: boot animation + progress, then fades out to reveal the dashboard."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import QGraphicsOpacityEffect, QWidget

from core.animation_manager import TickMixin
from ui.widgets.hud import draw_pixmap_fit, radial_glow
from utils.constants import APP_TITLE, FULL_FORM

STEPS = ["Loading assets", "Starting system monitor", "Calibrating voice interface",
         "Connecting AI core", "All systems online"]
DURATION = 2.6


class BootOverlay(TickMixin, QWidget):
    finished = Signal()

    def __init__(self, ctx, parent: QWidget) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.bind_anim(ctx.anim)
        self._t0: float | None = None
        self._progress = 0.0
        self._done = False
        self._movie = None
        self._movie_size = QSize()
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Click to skip")
        self.resize(parent.size())
        self.raise_()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if self.ctx.anim.intensity != "Low":
            self._movie = self.ctx.assets.movie("animations/system_boot.gif")
            if self._movie is not None:
                self._movie.acquire()
                self._fit()

    def _fit(self) -> None:
        if self._movie is not None:
            side = int(min(self.width(), self.height()) * 0.5)
            self._movie_size = self._movie.fit(QSize(side, side), self.ctx.assets.dpr)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit()

    def mousePressEvent(self, _event) -> None:  # noqa: N802
        self._finish()

    def on_tick(self, dt: float, t: float) -> None:
        if self._t0 is None:
            self._t0 = t
        self._progress = min(1.0, (t - self._t0) / DURATION)
        if self._progress >= 1.0:
            self._finish()
        self.update()

    def _finish(self) -> None:
        if self._done:
            return
        self._done = True
        if self._movie is not None:
            self._movie.release()
            self._movie = None
        effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", self)
        anim.setDuration(450)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.InOutCubic)
        anim.finished.connect(self._hide_done)
        anim.start(QPropertyAnimation.DeleteWhenStopped)

    def _hide_done(self) -> None:
        self.hide()
        self.finished.emit()
        self.deleteLater()

    def paintEvent(self, _event) -> None:  # noqa: N802
        ctx, theme = self.ctx, self.ctx.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), theme.c("bg"))
        cx, cy = self.width() / 2, self.height() * 0.42
        radial_glow(p, QPointF(cx, cy), min(self.width(), self.height()) * 0.4, theme.c("accent2"), 60)
        drawn = False
        if self._movie is not None and not self._movie_size.isEmpty():
            pm = self._movie.pixmap()
            if not pm.isNull():
                p.drawPixmap(QRectF(cx - self._movie_size.width() / 2, cy - self._movie_size.height() / 2,
                                    self._movie_size.width(), self._movie_size.height()), pm, QRectF(pm.rect()))
                drawn = True
        if not drawn:
            side = min(self.width(), self.height()) * 0.28
            logo = ctx.assets.pixmap("logo/jarvis_logo.png", QSize(int(side), int(side)))
            if logo is not None:
                draw_pixmap_fit(p, logo, QRectF(cx - side / 2, cy - side / 2, side, side))
            else:
                p.setPen(QPen(theme.c("accent"), 3))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QRectF(cx - side / 2, cy - side / 2, side, side))

        title_y = self.height() * 0.70
        p.setFont(ctx.assets.font("title", 34 * ctx.scale))
        p.setPen(theme.c("text"))
        p.drawText(QRectF(0, title_y, self.width(), 50 * ctx.scale), Qt.AlignCenter, APP_TITLE)
        p.setFont(ctx.assets.font("ui", 15 * ctx.scale, bold=True))
        p.setPen(theme.c("accent").lighter(120))
        p.drawText(QRectF(0, title_y + 46 * ctx.scale, self.width(), 24 * ctx.scale), Qt.AlignCenter, FULL_FORM)

        bar_w = min(460.0, self.width() * 0.5)
        bar = QRectF(cx - bar_w / 2, title_y + 88 * ctx.scale, bar_w, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(theme.c("accent", 40))
        p.drawRoundedRect(bar, 3, 3)
        fill = QRectF(bar.left(), bar.top(), bar.width() * self._progress, bar.height())
        p.setBrush(theme.c("accent"))
        p.drawRoundedRect(fill, 3, 3)
        step = STEPS[min(len(STEPS) - 1, int(self._progress * len(STEPS)))]
        p.setFont(ctx.assets.font("body", 13 * ctx.scale))
        p.setPen(theme.c("dim"))
        p.drawText(QRectF(0, bar.bottom() + 8, self.width(), 22), Qt.AlignCenter, step + "…")
        p.end()
