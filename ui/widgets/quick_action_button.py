"""Quick-action tile, animated toggle switch and the AI-feature row."""
from __future__ import annotations

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from ui.widgets.hud import chamfer_path, draw_glow_path, draw_glyph, draw_pixmap_fit, tflags


class QuickActionButton(QPushButton):
    def __init__(self, ctx, text: str, icon: str | None = None, glyph: str | None = None,
                 tooltip: str = "", parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._label, self._icon, self._glyph = text, icon, glyph
        self._hover = 0.0
        self._pressed = False
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(58, 52)
        self.setToolTip(tooltip or text)
        self.setAccessibleName(text)
        self.setFocusPolicy(Qt.StrongFocus)
        self._anim = QPropertyAnimation(self, b"hover", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        ctx.theme.changed.connect(self.update)

    def _get_hover(self) -> float:
        return self._hover

    def _set_hover(self, value: float) -> None:
        self._hover = value
        self.update()

    hover = Property(float, _get_hover, _set_hover)

    def _animate(self, target: float) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._hover)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._animate(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._animate(0.0)
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self._pressed = True
        self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._pressed = False
        self.update()
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        theme, scale = self.ctx.theme, self.ctx.scale
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        hv = self._hover
        rect = QRectF(self.rect()).adjusted(2.5, 2.5, -2.5, -2.5)
        if self._pressed:
            rect = rect.adjusted(1.5, 1.5, -1.5, -1.5)
        path = chamfer_path(rect, 8 * scale, "tl,br")
        fill = theme.c("accent2", int(40 + 70 * hv))
        p.fillPath(path, fill)
        if self.ctx.config.get_bool("ui/frame_images"):
            frame = self.ctx.assets.cover("panels/button_frame.png", self.size())
            if frame is not None:
                p.save()
                p.setClipPath(path)
                p.setOpacity(0.45 + 0.35 * hv)
                p.drawPixmap(0, 0, frame)
                p.restore()
        if not self.isEnabled():
            p.setOpacity(0.45)
        draw_glow_path(p, path, theme.c("accent", int(150 + 90 * hv)), 1.2 + 0.6 * hv, 0.5 + hv)

        font = self.ctx.assets.font("ui", 14 * scale, bold=True)
        p.setFont(font)
        fm = QFontMetrics(font)
        lines = max(1, min(2, fm.horizontalAdvance(self._label) // max(1, int(rect.width() - 8)) + 1))
        text_h = fm.height() * lines
        icon_side = max(16.0, min(rect.height() - text_h - 10, rect.width() * 0.55, 46 * scale))
        icon_rect = QRectF(rect.center().x() - icon_side / 2, rect.top() + 5, icon_side, icon_side)
        side = max(8, round(icon_side))
        pm = self.ctx.assets.pixmap(self._icon, QSize(side, side)) if self._icon else None
        if pm is not None:
            draw_pixmap_fit(p, pm, icon_rect)
        elif self._glyph:
            draw_glyph(p, self._glyph, icon_rect.adjusted(2, 2, -2, -2), theme.c("light"), 2.0)
        p.setPen(theme.c("text").lighter(100 + int(15 * hv)))
        p.drawText(QRectF(rect.left() + 3, icon_rect.bottom() + 1, rect.width() - 6,
                          rect.bottom() - icon_rect.bottom() - 2),
                   tflags(Qt.AlignHCenter, Qt.AlignTop, Qt.TextWordWrap), self._label)
        if self.hasFocus():
            p.setPen(QPen(theme.c("light"), 1.4, Qt.DotLine))
            p.drawPath(path)
        p.end()


class ToggleSwitch(QAbstractButton):
    """Animated pill toggle. Disabled look is used for unavailable features."""

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(46, 24)
        self._pos = 0.0
        self._anim = QPropertyAnimation(self, b"knob", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.InOutCubic)
        self.toggled.connect(self._on_toggled)
        ctx.theme.changed.connect(self.update)

    def _get_knob(self) -> float:
        return self._pos

    def _set_knob(self, value: float) -> None:
        self._pos = value
        self.update()

    knob = Property(float, _get_knob, _set_knob)

    def _on_toggled(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def set_checked_silent(self, checked: bool) -> None:
        self.blockSignals(True)
        self.setChecked(checked)
        self.blockSignals(False)
        self._anim.stop()
        self._pos = 1.0 if checked else 0.0
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(46, 24)

    def paintEvent(self, _event) -> None:  # noqa: N802
        theme = self.ctx.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        on = theme.c("accent")
        off = theme.c("dim", 120)
        t = self._pos
        track = QColor(
            round(off.red() + (on.red() - off.red()) * t), round(off.green() + (on.green() - off.green()) * t),
            round(off.blue() + (on.blue() - off.blue()) * t), round(70 + 90 * t))
        if not self.isEnabled():
            p.setOpacity(0.4)
        p.setPen(QPen(on if t > 0.5 else off, 1.5))
        p.setBrush(track)
        p.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
        d = rect.height() - 6
        x = rect.left() + 3 + t * (rect.width() - d - 6)
        glow = QColor(on)
        glow.setAlpha(int(70 * t))
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QRectF(x - 3, rect.top() + 0, d + 6, d + 6))
        p.setBrush(theme.c("text") if self.isEnabled() else theme.c("dim"))
        p.drawEllipse(QRectF(x, rect.top() + 3, d, d))
        p.end()


class _FeatureIcon(QWidget):
    def __init__(self, ctx, icon: str | None, glyph: str | None) -> None:
        super().__init__()
        self.ctx, self._icon, self._glyph = ctx, icon, glyph
        self.setFixedSize(28, 28)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pm = self.ctx.assets.pixmap(self._icon, QSize(26, 26)) if self._icon else None
        if pm is not None:
            draw_pixmap_fit(p, pm, QRectF(self.rect()))
        elif self._glyph:
            draw_glyph(p, self._glyph, QRectF(self.rect()).adjusted(2, 2, -2, -2), self.ctx.theme.c("accent"))
        p.end()


class FeatureRow(QWidget):
    """One AI feature: icon, name, honest status line and toggle bound to the real feature."""

    def __init__(self, ctx, key: str, title: str, icon: str | None = None,
                 glyph: str | None = None, parent=None) -> None:
        super().__init__(parent)
        self.ctx, self.key = ctx, key
        lay = QHBoxLayout(self)
        lay.setContentsMargins(2, 0, 2, 0)
        lay.setSpacing(10)
        lay.addWidget(_FeatureIcon(ctx, icon, glyph))
        col = QVBoxLayout()
        col.setSpacing(0)
        col.setContentsMargins(0, 0, 0, 0)
        self.name = QLabel(title)
        self.name.setProperty("role", "feature")
        self.detail = QLabel("")
        self.detail.setProperty("role", "caption")
        col.addStretch(1)
        col.addWidget(self.name)
        col.addWidget(self.detail)
        col.addStretch(1)
        lay.addLayout(col, 1)
        self.switch = ToggleSwitch(ctx)
        lay.addWidget(self.switch)
        self.switch.clicked.connect(lambda checked: ctx.controller.set_feature(key, checked))
        ctx.controller.features_changed.connect(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        status, detail = self.ctx.controller.feature_status(self.key)
        self.switch.set_checked_silent(status == "on")
        self.switch.setEnabled(status != "unavailable")
        colour = {"on": "ok", "off": "off", "unavailable": "warn"}[status]
        self.detail.setProperty("tone", colour)
        self.detail.style().unpolish(self.detail)
        self.detail.style().polish(self.detail)
        fm = QFontMetrics(self.detail.font())
        self.detail.setText(fm.elidedText(detail, Qt.ElideRight, 190))
        self.detail.setToolTip(detail)
        self.name.setToolTip(detail)
