"""Futuristic navigation bar with a glowing, smoothly-moving active indicator."""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from core.animation_manager import TickMixin
from ui.widgets.hud import chamfer_path, draw_glow_path, draw_glyph, draw_pixmap_fit

ITEMS = [  # label, icon asset, glyph fallback
    ("Home", "icons/home.svg", "monitor"), ("Voice", "icons/mic.png", "chat"),
    ("Tools", None, "tools"), ("Apps", None, "grid"),
    ("Settings", "icons/settings.png", "tools"), ("About", None, "info"),
    ("Assets", None, "grid"), ("Developer", None, "star"),
]


class NavBar(TickMixin, QWidget):
    selected = Signal(int)

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.bind_anim(ctx.anim)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self._current = 0
        self._hover_idx = -1
        self._hover = [0.0] * len(ITEMS)
        self._ind_x = 0.0
        self._ind_w = 0.0
        self._first = True
        ctx.theme.changed.connect(self.update)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(600, round(46 * self.ctx.scale))

    def set_current(self, index: int, emit: bool = False) -> None:
        if 0 <= index < len(ITEMS) and index != self._current:
            self._current = index
            self.update()
            if emit:
                self.selected.emit(index)

    def _layout(self) -> list[QRectF]:
        sc = self.ctx.scale
        font = self.ctx.assets.font("ui", 17 * sc, bold=True)
        fm = QFontMetrics(font)
        rects, x = [], 22.0
        h = self.height()
        for label, _i, _g in ITEMS:
            w = fm.horizontalAdvance(label) + 66 * sc
            rects.append(QRectF(x, 3, w, h - 7))
            x += w + 8
        return rects

    def _index_at(self, x: float, y: float) -> int:
        for i, r in enumerate(self._layout()):
            if r.contains(x, y):
                return i
        return -1

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        pos = event.position()
        self._hover_idx = self._index_at(pos.x(), pos.y())
        self.setCursor(Qt.PointingHandCursor if self._hover_idx >= 0 else Qt.ArrowCursor)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover_idx = -1
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        pos = event.position()
        idx = self._index_at(pos.x(), pos.y())
        if idx >= 0:
            self.set_current(idx, emit=True)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key_Right:
            self.set_current(min(len(ITEMS) - 1, self._current + 1), emit=True)
        elif event.key() == Qt.Key_Left:
            self.set_current(max(0, self._current - 1), emit=True)
        else:
            super().keyPressEvent(event)

    def on_tick(self, dt: float, t: float) -> None:
        changed = False
        for i in range(len(ITEMS)):
            target = 1.0 if i == self._hover_idx else 0.0
            diff = target - self._hover[i]
            if abs(diff) > 0.01:
                self._hover[i] += diff * min(1.0, dt * 12)
                changed = True
        rects = self._layout()
        cur = rects[self._current]
        if self._first:
            self._ind_x, self._ind_w, self._first = cur.left(), cur.width(), False
        k = min(1.0, dt * 11)
        dx, dw = cur.left() - self._ind_x, cur.width() - self._ind_w
        if abs(dx) > 0.3 or abs(dw) > 0.3:
            self._ind_x += dx * k
            self._ind_w += dw * k
            changed = True
        if changed:
            self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        ctx, theme, sc = self.ctx, self.ctx.theme, self.ctx.scale
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        h = self.height()
        if ctx.config.get_bool("ui/frame_images"):
            frame = ctx.assets.cover("panels/navigation_frame.png", self.size())
            if frame is not None:
                p.setOpacity(0.4)
                p.drawPixmap(0, 0, frame)
                p.setOpacity(1.0)
        p.setPen(QPen(theme.c("accent", 90), 1))
        p.drawLine(8, h - 1, self.width() - 8, h - 1)

        rects = self._layout()
        if self._first:
            self._ind_x, self._ind_w, self._first = rects[self._current].left(), rects[self._current].width(), False
        ind = QRectF(self._ind_x, 3, self._ind_w, h - 7)
        path = chamfer_path(ind, 10 * sc, "tl,br")
        p.fillPath(path, theme.c("accent2", 105))
        draw_glow_path(p, path, theme.c("accent", 240), 1.8, 1.2)
        p.setPen(QPen(theme.c("light"), 2.4, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(ind.left() + 14, ind.bottom() - 1, ind.right() - 14, ind.bottom() - 1)

        font = ctx.assets.font("ui", 17 * sc, bold=True)
        p.setFont(font)
        icon_side = 22 * sc
        for i, (label, icon, glyph) in enumerate(ITEMS):
            r = rects[i]
            active = i == self._current
            hv = self._hover[i]
            if hv > 0.02 and not active:
                hp = chamfer_path(r, 10 * sc, "tl,br")
                p.fillPath(hp, theme.c("accent", int(34 * hv)))
                p.setPen(QPen(theme.c("accent", int(140 * hv)), 1.2))
                p.drawPath(hp)
            colour = theme.c("light") if active else theme.c("text").darker(int(100 + 25 * (1 - hv)))
            icon_rect = QRectF(r.left() + 18 * sc, r.center().y() - icon_side / 2, icon_side, icon_side)
            pm = ctx.assets.pixmap(icon, QSize(int(icon_side), int(icon_side))) if icon else None
            if pm is not None:
                if not active:
                    p.setOpacity(0.75 + 0.25 * hv)
                draw_pixmap_fit(p, pm, icon_rect)
                p.setOpacity(1.0)
            else:
                draw_glyph(p, glyph, icon_rect, colour, 1.9)
            p.setPen(colour)
            p.drawText(QRectF(icon_rect.right() + 9 * sc, r.top(), r.width(), r.height()),
                       Qt.AlignVCenter | Qt.AlignLeft, label)
        if self.hasFocus():
            p.setPen(QPen(theme.c("light"), 1.2, Qt.DotLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(self.rect().adjusted(1, 1, -2, -2))
        p.end()
