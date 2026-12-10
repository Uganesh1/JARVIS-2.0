"""Animated circular gauge with normal / warning / critical colour states."""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QConicalGradient, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from core.animation_manager import TickMixin
from ui.widgets.hud import radial_glow


class CircularGauge(TickMixin, QWidget):
    def __init__(self, ctx, label: str, icon: str | None = None, base_colour: str = "accent",
                 thresholds: tuple[float, float] | None = (70.0, 90.0), parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.bind_anim(ctx.anim)
        self._label, self._icon, self._base = label, icon, base_colour
        self._thresholds = thresholds
        self._target = 0.0          # 0..1
        self._shown = 0.0
        self._percent = 0.0         # raw percentage used for state colour
        self._main = "--"
        self._unit = ""
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(58, 58)
        ctx.theme.changed.connect(self.update)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(120, 120)

    def set_value(self, fraction: float, main_text: str, unit: str = "",
                  percent: float | None = None) -> None:
        self._target = max(0.0, min(1.0, fraction))
        self._percent = self._target * 100.0 if percent is None else percent
        self._main, self._unit = main_text, unit
        if abs(self._shown - self._target) < 0.002:
            self.update()

    def state(self) -> str:
        if self._thresholds is None:
            return "normal"
        warn, crit = self._thresholds
        return "critical" if self._percent >= crit else "warning" if self._percent >= warn else "normal"

    def colour(self) -> QColor:
        theme = self.ctx.theme
        return {"critical": theme.c("red"), "warning": theme.c("amber")}.get(
            self.state(), theme.c(self._base))

    def on_tick(self, dt: float, t: float) -> None:
        diff = self._target - self._shown
        if abs(diff) > 0.001:
            self._shown += diff * min(1.0, dt * 7.0)
            self.update()
        elif self._shown != self._target:
            self._shown = self._target
            self.update()
        elif self.state() == "critical":
            self.update()           # pulse while critical

    def paintEvent(self, _event) -> None:  # noqa: N802
        ctx, theme, scale = self.ctx, self.ctx.theme, self.ctx.scale
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height()) - 6
        if side < 20:
            return
        rect = QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side)
        thick = max(5.0, side * 0.095)
        ring = rect.adjusted(thick / 2, thick / 2, -thick / 2, -thick / 2)
        colour = self.colour()

        radial_glow(p, rect.center(), side * 0.55, colour, 26)

        p.setPen(QPen(theme.c("accent", 45), thick, Qt.SolidLine, Qt.FlatCap))
        p.drawEllipse(ring)

        span = int(-self._shown * 360 * 16)
        if span != 0:
            glow = QColor(colour)
            glow.setAlpha(60)
            p.setPen(QPen(glow, thick + 5, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(ring, 90 * 16, span)
            grad = QConicalGradient(ring.center(), 90)
            light = QColor(colour).lighter(150)
            grad.setColorAt(0.0, colour)
            grad.setColorAt(max(0.01, self._shown), light)
            grad.setColorAt(1.0, colour)
            pen = QPen(colour, thick, Qt.SolidLine, Qt.RoundCap)
            p.setPen(pen)
            p.drawArc(ring, 90 * 16, span)

        # centre text
        inner_h = side - thick * 2
        label_font = ctx.assets.font("ui", max(9.0, inner_h * 0.17), bold=True)
        value_font = ctx.assets.font("ui", max(10.0, inner_h * (0.28 if len(self._main) < 5 else 0.22)),
                                     bold=True)
        unit_font = ctx.assets.font("ui", max(8.0, inner_h * 0.12))
        cx, cy = rect.center().x(), rect.center().y()

        icon_px = 0
        if self._icon and inner_h > 56:
            icon_px = round(inner_h * 0.20)
            pm = ctx.assets.pixmap(self._icon, QSize(icon_px, icon_px))
            if pm is not None:
                p.drawPixmap(round(cx - icon_px / 2), round(cy - inner_h * 0.40), pm)
            else:
                icon_px = 0

        p.setFont(label_font)
        p.setPen(colour.lighter(125))
        p.drawText(QRectF(rect.left(), cy - inner_h * 0.30 + icon_px * 0.55, rect.width(), inner_h * 0.22),
                   Qt.AlignCenter, self._label)
        p.setFont(value_font)
        p.setPen(theme.c("text"))
        p.drawText(QRectF(rect.left(), cy - inner_h * 0.08, rect.width(), inner_h * 0.34),
                   Qt.AlignCenter, self._main)
        if self._unit:
            p.setFont(unit_font)
            p.setPen(theme.c("dim"))
            p.drawText(QRectF(rect.left(), cy + inner_h * 0.24, rect.width(), inner_h * 0.18),
                       Qt.AlignCenter, self._unit)
        p.end()
