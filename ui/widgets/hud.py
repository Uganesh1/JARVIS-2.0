"""HUD drawing helpers and the base HudPanel used by every dashboard panel."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient)
from PySide6.QtWidgets import QVBoxLayout, QWidget


def tflags(*items) -> int:
    """Combine Qt flag enums of different types into a plain int (safe for drawText)."""
    total = 0
    for item in items:
        total |= int(getattr(item, "value", item))
    return total


def chamfer_path(rect: QRectF, cut: float, corners: str = "tl,br") -> QPainterPath:
    """Rectangle with chamfered corners (tl, tr, br, bl) for the sci-fi panel look."""
    x1, y1, x2, y2 = rect.left(), rect.top(), rect.right(), rect.bottom()
    c = {k: (cut if k in corners else 0.0) for k in ("tl", "tr", "br", "bl")}
    path = QPainterPath()
    path.moveTo(x1 + c["tl"], y1)
    path.lineTo(x2 - c["tr"], y1)
    path.lineTo(x2, y1 + c["tr"])
    path.lineTo(x2, y2 - c["br"])
    path.lineTo(x2 - c["br"], y2)
    path.lineTo(x1 + c["bl"], y2)
    path.lineTo(x1, y2 - c["bl"])
    path.lineTo(x1, y1 + c["tl"])
    path.closeSubpath()
    return path


def draw_glow_path(p: QPainter, path: QPainterPath, colour: QColor, width: float = 1.6,
                   glow: float = 1.0) -> None:
    """Two-pass neon stroke: soft wide halo + crisp core line."""
    if glow > 0:
        for w, a in ((width * 5.0, 22), (width * 2.8, 48)):
            halo = QColor(colour)
            halo.setAlpha(int(a * glow))
            p.setPen(QPen(halo, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
    p.setPen(QPen(colour, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)


def draw_corner_brackets(p: QPainter, rect: QRectF, colour: QColor, size: float = 12,
                         width: float = 2.0) -> None:
    p.setPen(QPen(colour, width, Qt.SolidLine, Qt.SquareCap))
    x1, y1, x2, y2 = rect.left(), rect.top(), rect.right(), rect.bottom()
    for (cx, cy, dx, dy) in ((x1, y1, 1, 1), (x2, y1, -1, 1), (x2, y2, -1, -1), (x1, y2, 1, -1)):
        p.drawLine(QPointF(cx, cy), QPointF(cx + dx * size, cy))
        p.drawLine(QPointF(cx, cy), QPointF(cx, cy + dy * size))


def radial_glow(p: QPainter, centre: QPointF, radius: float, colour: QColor, alpha: int) -> None:
    grad = QRadialGradient(centre, radius)
    c0, c1 = QColor(colour), QColor(colour)
    c0.setAlpha(alpha)
    c1.setAlpha(0)
    grad.setColorAt(0.0, c0)
    grad.setColorAt(1.0, c1)
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(grad))
    p.drawEllipse(centre, radius, radius)


def draw_pixmap_fit(p: QPainter, pm: QPixmap, target: QRectF, opacity: float = 1.0) -> None:
    """Draw a (device-pixel-ratio aware) pixmap centred in `target`, aspect preserved."""
    if pm is None or pm.isNull():
        return
    ratio = pm.devicePixelRatio() or 1.0
    w, h = pm.width() / ratio, pm.height() / ratio
    if w <= 0 or h <= 0:
        return
    scale = min(target.width() / w, target.height() / h)
    if scale < 0.98 or scale > 1.02:          # not pre-fitted: let Qt scale smoothly
        w, h = w * scale, h * scale
    rect = QRectF(target.center().x() - w / 2, target.center().y() - h / 2, w, h)
    p.save()
    p.setOpacity(p.opacity() * opacity)
    p.drawPixmap(rect, pm, QRectF(pm.rect()))
    p.restore()


# ---------------------------------------------------------------------------------------------
# Vector glyphs for navigation / features that have no supplied icon asset
# ---------------------------------------------------------------------------------------------
def draw_glyph(p: QPainter, name: str, rect: QRectF, colour: QColor, width: float = 1.8) -> None:
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(colour, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    r = rect.adjusted(width, width, -width, -width)
    cx, cy = r.center().x(), r.center().y()
    w, h = r.width(), r.height()
    if name == "monitor":
        p.drawRoundedRect(QRectF(r.left(), r.top(), w, h * 0.68), 2, 2)
        p.drawLine(QPointF(cx, r.top() + h * 0.68), QPointF(cx, r.bottom() - h * 0.06))
        p.drawLine(QPointF(cx - w * 0.22, r.bottom() - h * 0.06),
                   QPointF(cx + w * 0.22, r.bottom() - h * 0.06))
    elif name == "grid":
        s = w * 0.42
        for gx in (r.left(), r.right() - s):
            for gy in (r.top(), r.bottom() - s):
                p.drawRoundedRect(QRectF(gx, gy, s, s), 2, 2)
    elif name == "chat":
        body = QRectF(r.left(), r.top(), w, h * 0.74)
        path = QPainterPath()
        path.addRoundedRect(body, 4, 4)
        path.moveTo(cx - w * 0.15, body.bottom())
        path.lineTo(cx - w * 0.30, r.bottom())
        path.lineTo(cx + w * 0.05, body.bottom())
        p.drawPath(path)
        for dx in (-0.2, 0.0, 0.2):
            p.drawPoint(QPointF(cx + w * dx, body.center().y()))
    elif name == "star":
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            rad = 0.5 if i % 2 == 0 else 0.22
            pts.append(QPointF(cx + math.cos(ang) * w * rad, cy + math.sin(ang) * h * rad))
        p.drawPolygon(QPolygonF(pts))
    elif name == "info":
        p.drawEllipse(r)
        p.drawLine(QPointF(cx, cy - h * 0.02), QPointF(cx, cy + h * 0.24))
        p.drawPoint(QPointF(cx, cy - h * 0.22))
    elif name == "tools":
        p.drawLine(QPointF(r.left() + w * 0.12, r.bottom() - h * 0.12),
                   QPointF(r.right() - w * 0.30, r.top() + h * 0.30))
        p.drawEllipse(QPointF(r.right() - w * 0.28, r.top() + h * 0.28), w * 0.20, h * 0.20)
        p.drawLine(QPointF(r.right() - w * 0.1, r.bottom() - h * 0.1),
                   QPointF(r.left() + w * 0.48, r.top() + h * 0.52))
    elif name == "stats":
        for i, hh in enumerate((0.40, 0.75, 0.55, 1.0)):
            x = r.left() + w * (0.08 + i * 0.26)
            p.drawLine(QPointF(x, r.bottom()), QPointF(x, r.bottom() - h * hh))
    elif name == "power":
        p.drawArc(r, 120 * 16, -300 * 16)
        p.drawLine(QPointF(cx, r.top() - h * 0.04), QPointF(cx, cy - h * 0.05))
    elif name == "send":
        path = QPainterPath()
        path.moveTo(r.left(), r.top())
        path.lineTo(r.right(), cy)
        path.lineTo(r.left(), r.bottom())
        path.lineTo(r.left() + w * 0.22, cy)
        path.closeSubpath()
        p.setBrush(colour)
        p.drawPath(path)
    elif name == "refresh":
        p.drawArc(r, 40 * 16, 280 * 16)
        p.drawLine(QPointF(r.right() - w * 0.02, r.top() + h * 0.12),
                   QPointF(r.right() - w * 0.02, r.top() + h * 0.38))
        p.drawLine(QPointF(r.right() - w * 0.02, r.top() + h * 0.12),
                   QPointF(r.right() - w * 0.30, r.top() + h * 0.12))
    elif name == "history":
        p.drawArc(r, 90 * 16, 270 * 16)
        p.drawLine(QPointF(cx, cy), QPointF(cx, r.top() + h * 0.22))
        p.drawLine(QPointF(cx, cy), QPointF(cx + w * 0.22, cy + h * 0.1))
    elif name == "stop":
        p.setBrush(colour)
        p.drawRoundedRect(r.adjusted(w * 0.18, h * 0.18, -w * 0.18, -h * 0.18), 2, 2)
    p.restore()


class HudPanel(QWidget):
    """Translucent chamfered HUD panel with a glowing border and an optional titled header."""

    def __init__(self, ctx, title: str = "", icon: str | None = None,
                 glyph: str | None = None, frame_asset: str | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._title = title
        self._icon = icon
        self._glyph = glyph
        self._frame_asset = frame_asset
        self.body = QVBoxLayout(self)
        self.body.setSpacing(6)
        ctx.theme.changed.connect(self.update)
        ctx.config.changed.connect(lambda k, _v: self.update() if k == "ui/frame_images" else None)
        self._apply_margins()

    def set_title(self, title: str) -> None:
        self._title = title
        self.update()

    def _title_height(self) -> int:
        return round(34 * self.ctx.scale) if self._title else 0

    def _apply_margins(self) -> None:
        pad = round(12 * self.ctx.scale)
        self.body.setContentsMargins(pad + 2, self._title_height() + pad - 2, pad + 2, pad)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._apply_margins()

    def paintEvent(self, _event) -> None:  # noqa: N802
        ctx, theme = self.ctx, self.ctx.theme
        scale = ctx.scale
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        cut = 14 * scale
        path = chamfer_path(rect, cut)

        fill = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        fill.setColorAt(0.0, theme.c("panel", 175))
        fill.setColorAt(1.0, theme.c("bg", 205))
        p.fillPath(path, QBrush(fill))

        if self._frame_asset and ctx.config.get_bool("ui/frame_images"):
            pm = ctx.assets.cover(self._frame_asset, self.size())
            if pm is None:
                pm = ctx.assets.cover("panels/panel_frame.png", self.size())
            if pm is not None:
                p.save()
                p.setClipPath(path)
                p.setOpacity(0.55)
                p.drawPixmap(0, 0, pm)
                p.restore()

        accent = theme.c("accent")
        draw_glow_path(p, path, theme.c("accent", 215), 1.5, 0.9)
        draw_corner_brackets(p, rect.adjusted(-1, -1, 1, 1), theme.c("light", 230), 11 * scale, 2.0)

        if self._title:
            th = self._title_height()
            line = QPainterPath()
            line.moveTo(rect.left() + 12, rect.top() + th)
            line.lineTo(rect.right() - 12, rect.top() + th)
            p.setPen(QPen(theme.c("accent", 70), 1))
            p.drawPath(line)
            x = rect.left() + 14 * scale
            icon_size = 20 * scale
            icon_rect = QRectF(x, rect.top() + (th - icon_size) / 2 + 1, icon_size, icon_size)
            if self._icon:
                pm = ctx.assets.pixmap(self._icon, QSize(round(icon_size), round(icon_size)))
                if pm is not None:
                    p.drawPixmap(icon_rect.topLeft(), pm)
                    x += icon_size + 8 * scale
                elif self._glyph:
                    draw_glyph(p, self._glyph, icon_rect, accent)
                    x += icon_size + 8 * scale
            elif self._glyph:
                draw_glyph(p, self._glyph, icon_rect, accent)
                x += icon_size + 8 * scale
            font: QFont = ctx.assets.font("ui", 18 * scale, bold=True)
            font.setLetterSpacing(QFont.AbsoluteSpacing, 0.8)
            p.setFont(font)
            p.setPen(theme.c("light"))
            p.drawText(QRectF(x, rect.top(), rect.width() - x, th), Qt.AlignVCenter | Qt.AlignLeft,
                       self._title)
        p.end()


def text_width(font: QFont, text: str) -> int:
    return QFontMetrics(font).horizontalAdvance(text)
