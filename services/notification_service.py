"""In-app toast notifications (slide + fade) shown at the top-right of the main window."""
from __future__ import annotations

from PySide6.QtCore import (QEasingCurve, QEvent, QObject, QPoint, QPropertyAnimation, QRectF, Qt,
                            QTimer)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsOpacityEffect, QWidget

from utils.logger import get_logger

log = get_logger("toast")
MAX_VISIBLE = 3
WIDTH = 360
HEIGHT = 74
MARGIN = 18
GAP = 10


class Toast(QWidget):
    def __init__(self, ctx, level: str, title: str, message: str, parent: QWidget) -> None:
        super().__init__(parent)
        self._ctx = ctx
        self.level, self.title, self.message = level, title, message
        self.setFixedSize(WIDTH, HEIGHT)
        self.setCursor(Qt.PointingHandCursor)
        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(0.0)
        self.setGraphicsEffect(self._effect)
        self.dismissed = None  # callback set by the manager

    def colour(self) -> QColor:
        theme = self._ctx.theme
        return {"success": theme.c("green"), "warning": theme.c("amber"),
                "error": theme.c("red")}.get(self.level, theme.c("accent"))

    def mousePressEvent(self, _event) -> None:
        if self.dismissed:
            self.dismissed(self)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        col = self.colour()
        rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)
        p.fillPath(path, QColor(3, 12, 30, 235))
        glow = QColor(col)
        glow.setAlpha(70)
        p.setPen(QPen(glow, 5))
        p.drawPath(path)
        p.setPen(QPen(col, 1.6))
        p.drawPath(path)
        p.fillRect(QRectF(rect.left() + 1, rect.top() + 10, 4, rect.height() - 20), col)

        title_font: QFont = self._ctx.assets.font("ui", 17, bold=True)
        body_font: QFont = self._ctx.assets.font("body", 13)
        p.setFont(title_font)
        p.setPen(col)
        p.drawText(QRectF(18, 8, WIDTH - 32, 24), Qt.AlignLeft | Qt.AlignVCenter, self.title)
        p.setFont(body_font)
        p.setPen(self._ctx.theme.c("text"))
        fm = QFontMetrics(body_font)
        text = fm.elidedText(self.message.replace("\n", " "), Qt.ElideRight, (WIDTH - 36) * 2)
        p.drawText(QRectF(18, 32, WIDTH - 32, HEIGHT - 38), int(Qt.AlignLeft.value) | int(Qt.TextWordWrap.value), text)


class ToastManager(QObject):
    def __init__(self, ctx, window: QWidget) -> None:
        super().__init__(window)
        self._ctx = ctx
        self._window = window
        self._toasts: list[Toast] = []
        self._anims: dict[Toast, QPropertyAnimation] = {}
        window.installEventFilter(self)
        ctx.events.notify.connect(self.show_toast)

    def eventFilter(self, obj, event) -> bool:
        if obj is self._window and event.type() == QEvent.Resize:
            self._layout(animate=False)
        return False

    def show_toast(self, level: str, title: str, message: str) -> None:
        if len(self._toasts) >= MAX_VISIBLE:
            self._remove(self._toasts[0])
        toast = Toast(self._ctx, level, title, message, self._window)
        toast.dismissed = self._remove
        self._toasts.append(toast)
        toast.move(self._target(len(self._toasts) - 1).x() + 40, self._target(len(self._toasts) - 1).y())
        toast.show()
        toast.raise_()
        self._animate_in(toast)
        self._layout()
        QTimer.singleShot(7000 if level == "error" else 4500, lambda t=toast: self._remove(t))
        if level == "error":
            self._ctx.audio.play("error")
        elif level in ("success", "info"):
            self._ctx.audio.play("notification")

    def _target(self, index: int) -> QPoint:
        x = self._window.width() - WIDTH - MARGIN
        return QPoint(x, 96 + index * (HEIGHT + GAP))

    def _layout(self, animate: bool = True) -> None:
        for i, toast in enumerate(self._toasts):
            target = self._target(i)
            if animate and toast.isVisible():
                anim = QPropertyAnimation(toast, b"pos", toast)
                anim.setDuration(220)
                anim.setEndValue(target)
                anim.setEasingCurve(QEasingCurve.OutCubic)
                anim.start(QPropertyAnimation.DeleteWhenStopped)
            else:
                toast.move(target)

    def _animate_in(self, toast: Toast) -> None:
        anim = QPropertyAnimation(toast._effect, b"opacity", toast)
        anim.setDuration(260)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.start(QPropertyAnimation.DeleteWhenStopped)

    def _remove(self, toast: Toast) -> None:
        if toast not in self._toasts:
            return
        self._toasts.remove(toast)
        anim = QPropertyAnimation(toast._effect, b"opacity", toast)
        anim.setDuration(220)
        anim.setStartValue(toast._effect.opacity())
        anim.setEndValue(0.0)
        anim.finished.connect(toast.deleteLater)
        anim.start(QPropertyAnimation.DeleteWhenStopped)
        self._layout()
