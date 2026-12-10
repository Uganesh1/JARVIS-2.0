"""Top header: logo + full form, live greeting, date, digital clock, weather and shortcuts."""
from __future__ import annotations

import math
from datetime import datetime

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QLabel, QMenu, QSizePolicy, QVBoxLayout, QWidget

from core.assistant_state import STATE_INFO
from ui.widgets.hud import chamfer_path, draw_glow_path, draw_glyph, draw_pixmap_fit, radial_glow
from utils.constants import FULL_FORM
from utils.i18n import time_greeting


class HudIconButton(QAbstractButton):
    def __init__(self, ctx, icon: str | None, glyph: str, tooltip: str, danger: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.ctx, self._icon, self._glyph, self._danger = ctx, icon, glyph, danger
        self._hover = False
        self.setToolTip(tooltip)
        self.setAccessibleName(tooltip)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        ctx.theme.changed.connect(self.update)

    def sizeHint(self) -> QSize:  # noqa: N802
        side = round(48 * self.ctx.scale)
        return QSize(side, side)

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        theme = self.ctx.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        col = theme.c("red") if self._danger else theme.c("accent")
        c = QPointF(self.width() / 2, self.height() / 2)
        r = min(self.width(), self.height()) / 2 - 3
        radial_glow(p, c, r * (1.25 if self._hover else 1.05), col, 90 if self._hover else 45)
        p.setBrush(theme.c("bg", 220))
        p.setPen(QPen(col, 2.0 if self._hover else 1.6))
        p.drawEllipse(c, r * 0.86, r * 0.86)
        size = r * 1.05
        target = QRectF(c.x() - size / 2, c.y() - size / 2, size, size)
        pm = self.ctx.assets.pixmap(self._icon, QSize(int(size), int(size))) if self._icon else None
        if pm is not None:
            draw_pixmap_fit(p, pm, target)
        else:
            draw_glyph(p, self._glyph, target, col.lighter(130), 2.0)
        if self.isDown():
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 30))
            p.drawEllipse(c, r * 0.86, r * 0.86)
        if self.hasFocus():
            p.setPen(QPen(theme.c("light"), 1.2, Qt.DotLine))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, r, r)
        p.end()


def _draw_weather_icon(p: QPainter, kind: str, rect: QRectF, theme, is_day: bool = True) -> None:
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    cx, cy, s = rect.center().x(), rect.center().y(), min(rect.width(), rect.height())
    sun, cloud = QColor("#ffc94d"), QColor("#cfe8ff")
    if not is_day and kind in ("clear", "partly"):
        sun = QColor("#b9c8ff")

    def draw_sun(x: float, y: float, rad: float) -> None:
        p.setPen(QPen(sun, 1.6, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(sun)
        p.drawEllipse(QPointF(x, y), rad, rad)
        for k in range(8):
            a = k * math.pi / 4
            p.drawLine(QPointF(x + math.cos(a) * rad * 1.35, y + math.sin(a) * rad * 1.35),
                       QPointF(x + math.cos(a) * rad * 1.8, y + math.sin(a) * rad * 1.8))

    def draw_cloud(x: float, y: float, w: float) -> None:
        p.setPen(Qt.NoPen)
        p.setBrush(cloud)
        h = w * 0.5
        p.drawEllipse(QRectF(x - w * 0.5, y - h * 0.15, w * 0.5, h * 0.7))
        p.drawEllipse(QRectF(x - w * 0.22, y - h * 0.55, w * 0.55, h * 0.95))
        p.drawEllipse(QRectF(x + w * 0.08, y - h * 0.15, w * 0.45, h * 0.7))
        p.drawRoundedRect(QRectF(x - w * 0.38, y + h * 0.15, w * 0.85, h * 0.4), h * 0.2, h * 0.2)

    if kind == "clear":
        draw_sun(cx, cy, s * 0.22)
    elif kind == "partly":
        draw_sun(cx - s * 0.12, cy - s * 0.12, s * 0.17)
        draw_cloud(cx + s * 0.06, cy + s * 0.12, s * 0.62)
    else:
        draw_cloud(cx, cy - s * 0.02, s * 0.66)
        p.setPen(QPen(QColor("#6ab7ff") if kind in ("rain", "storm") else QColor("#ffffff"), 1.8, Qt.SolidLine, Qt.RoundCap))
        if kind in ("rain", "storm"):
            for dx in (-0.18, 0.0, 0.18):
                p.drawLine(QPointF(cx + s * dx, cy + s * 0.26), QPointF(cx + s * dx - 3, cy + s * 0.40))
        elif kind == "snow":
            for dx in (-0.16, 0.04, 0.22):
                p.drawPoint(QPointF(cx + s * dx, cy + s * 0.34))
        elif kind == "fog":
            for dy in (0.30, 0.40):
                p.drawLine(QPointF(cx - s * 0.30, cy + s * dy), QPointF(cx + s * 0.30, cy + s * dy))
        if kind == "storm":
            p.setPen(QPen(sun, 2.0))
            p.drawLine(QPointF(cx + 2, cy + s * 0.18), QPointF(cx - 3, cy + s * 0.32))
            p.drawLine(QPointF(cx - 3, cy + s * 0.32), QPointF(cx + 3, cy + s * 0.32))
    p.restore()


class InfoPill(QWidget):
    """Chamfered HUD pill used for clock / weather."""

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        ctx.theme.changed.connect(self.update)

    def paintEvent(self, _event) -> None:  # noqa: N802
        theme = self.ctx.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = chamfer_path(QRectF(self.rect()).adjusted(2, 2, -2, -2), 10 * self.ctx.scale, "tl,br")
        p.fillPath(path, theme.c("panel", 190))
        draw_glow_path(p, path, theme.c("accent", 200), 1.4, 0.8)
        p.end()


class ClockPill(InfoPill):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(round(50 * ctx.scale), 4, 14, 4)
        lay.setSpacing(0)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.time = QLabel("--:--:--")
        self.time.setProperty("role", "clock")
        self.date = QLabel("")
        self.date.setProperty("role", "caption")
        col.addStretch(1)
        col.addWidget(self.time)
        col.addWidget(self.date)
        col.addStretch(1)
        lay.addLayout(col)
        ctx.anim.second_tick.connect(self.tick)
        self.tick()

    def tick(self) -> None:
        now = datetime.now()
        self.time.setText(now.strftime("%H:%M:%S"))
        self.date.setText(now.strftime("%a, %d %b %Y"))

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        theme = self.ctx.theme
        c = QPointF(26 * self.ctx.scale, self.height() / 2)
        r = 14 * self.ctx.scale
        p.setPen(QPen(theme.c("accent"), 1.8))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(c, r, r)
        now = datetime.now()
        ha = math.radians((now.hour % 12 + now.minute / 60) * 30 - 90)
        ma = math.radians(now.minute * 6 - 90)
        p.drawLine(c, QPointF(c.x() + math.cos(ha) * r * 0.5, c.y() + math.sin(ha) * r * 0.5))
        p.drawLine(c, QPointF(c.x() + math.cos(ma) * r * 0.8, c.y() + math.sin(ma) * r * 0.8))
        p.end()


class WeatherPill(InfoPill):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self._kind, self._day, self._known = "cloudy", True, False
        lay = QHBoxLayout(self)
        lay.setContentsMargins(round(56 * ctx.scale), 4, 14, 4)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.temp = QLabel("--")
        self.temp.setProperty("role", "clock")
        self.city = QLabel("Weather")
        self.city.setProperty("role", "caption")
        col.addStretch(1)
        col.addWidget(self.temp)
        col.addWidget(self.city)
        col.addStretch(1)
        lay.addLayout(col)
        self.setMinimumWidth(round(190 * ctx.scale))
        ctx.weather.updated.connect(self.on_weather)
        ctx.weather.unavailable.connect(self.on_unavailable)

    def on_weather(self, d: dict) -> None:
        self._kind, self._day, self._known = d["kind"], d["is_day"], True
        self.temp.setText(f"{d['temp']}°C")
        self.city.setText(f"{d['city']} · {d['text']}")
        self.setToolTip(f"{d['text']} in {d['city']}")
        self.update()

    def on_unavailable(self, reason: str) -> None:
        self._known = False
        self.temp.setText("--°C")
        self.city.setText(reason if reason in ("Offline", "Set city") else "Weather unavailable")
        self.setToolTip(reason)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        p = QPainter(self)
        side = 34 * self.ctx.scale
        rect = QRectF(14, (self.height() - side) / 2, side * 1.2, side)
        if self._known:
            _draw_weather_icon(p, self._kind, rect, self.ctx.theme, self._day)
        else:
            pm = self.ctx.assets.pixmap("icons/weather.png", QSize(int(side), int(side)))
            if pm is not None:
                p.setOpacity(0.55)
                draw_pixmap_fit(p, pm, rect)
        p.end()


class HeaderBar(QWidget):
    settings_clicked = Signal()
    stats_clicked = Signal()
    exit_requested = Signal()

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        sc = ctx.scale
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 6, 14, 6)
        lay.setSpacing(10)
        self._lay = lay
        self._title_w = 320
        self._spacer = QWidget()                    # reserves room for the painted logo + title
        self._spacer.setFixedWidth(self._title_w)
        lay.addWidget(self._spacer)
        lay.addStretch(1)
        self.greet = QLabel("")
        self.greet.setProperty("role", "greet")
        self.greet.setAlignment(Qt.AlignCenter)
        self.status = QLabel("")
        self.status.setProperty("role", "greet-sub")
        self.status.setAlignment(Qt.AlignCenter)
        mid = QVBoxLayout()
        mid.setSpacing(0)
        mid.addStretch(1)
        mid.addWidget(self.greet)
        mid.addWidget(self.status)
        mid.addStretch(1)
        lay.addLayout(mid, 4)
        lay.addStretch(1)
        self.clock = ClockPill(ctx)
        self.weather = WeatherPill(ctx)
        lay.addWidget(self.clock)
        lay.addWidget(self.weather)
        self.btn_settings = HudIconButton(ctx, "icons/settings.png", "tools", "Settings")
        self.btn_stats = HudIconButton(ctx, None, "stats", "System statistics")
        self.btn_power = HudIconButton(ctx, "icons/power.png", "power", "Power options", danger=True)
        for b in (self.btn_settings, self.btn_stats, self.btn_power):
            lay.addWidget(b)
        self.btn_settings.clicked.connect(self.settings_clicked)
        self.btn_stats.clicked.connect(self.stats_clicked)
        self.btn_power.clicked.connect(self._power_menu)
        ctx.controller.state.changed.connect(self._on_state)
        ctx.config.changed.connect(lambda k, _v: self.refresh_greeting() if k == "user/name" else None)
        ctx.theme.changed.connect(self.update)
        ctx.anim.second_tick.connect(self._minute_refresh)
        self._last_hour = -1
        self.refresh_greeting()

    def apply_scale(self) -> None:
        self._title_w = round(340 * self.ctx.scale)
        self._spacer.setFixedWidth(self._title_w)
        self.update()

    def _minute_refresh(self) -> None:
        hour = datetime.now().hour
        if hour != self._last_hour:
            self._last_hour = hour
            self.refresh_greeting()

    def refresh_greeting(self) -> None:
        name = self.ctx.config.get_str("user/name")
        self.greet.setText(f"“{time_greeting()}{', ' + name if name else ''}…”")
        self._on_state(None, self.ctx.controller.state.state, self.ctx.controller.state.detail)

    def _on_state(self, _old, new, detail: str) -> None:
        text = detail or STATE_INFO[new][0]
        self.status.setText(text if len(text) < 70 else text[:67] + "…")

    def _power_menu(self) -> None:
        menu = QMenu(self)
        menu.addAction("Exit JARVIS", self.exit_requested.emit)
        menu.addSeparator()
        menu.addAction("Restart computer…", lambda: self._run("restart"))
        menu.addAction("Shut down computer…", lambda: self._run("shutdown"))
        menu.exec(self.btn_power.mapToGlobal(self.btn_power.rect().bottomLeft()))

    def _run(self, action: str) -> None:
        from integrations.command_router import ActionPlan
        self.ctx.controller.run_plan(ActionPlan(action=action, source="ui"), speak=False)

    def paintEvent(self, _event) -> None:  # noqa: N802
        ctx, theme, sc = self.ctx, self.ctx.theme, self.ctx.scale
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        rect = QRectF(self.rect())
        frame = ctx.assets.cover("panels/header_frame.png", self.size()) if ctx.config.get_bool("ui/frame_images") else None
        if frame is not None:
            p.setOpacity(0.55)
            p.drawPixmap(0, 0, frame)
            p.setOpacity(1.0)
        line_y = rect.bottom() - 2
        glow = theme.c("accent", 60)
        p.setPen(QPen(glow, 5))
        p.drawLine(QPointF(10, line_y), QPointF(rect.right() - 10, line_y))
        p.setPen(QPen(theme.c("accent", 220), 1.4))
        p.drawLine(QPointF(10, line_y), QPointF(rect.right() - 10, line_y))

        # logo
        logo_side = rect.height() - 14
        logo_rect = QRectF(14, 7, logo_side, logo_side)
        glow_pm = ctx.assets.pixmap("logo/jarvis_logo_glow.png", QSize(int(logo_side * 1.7), int(logo_side * 1.7)))
        if glow_pm is not None:
            lg = ctx.assets.logical_size(glow_pm)
            p.save()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
            p.drawPixmap(QRectF(logo_rect.center().x() - lg.width() / 2, logo_rect.center().y() - lg.height() / 2,
                                lg.width(), lg.height()), glow_pm, QRectF(glow_pm.rect()))
            p.restore()
        else:
            radial_glow(p, logo_rect.center(), logo_side * 0.9, theme.c("accent"), 60)
        logo = ctx.assets.pixmap("logo/jarvis_logo.png", QSize(int(logo_side), int(logo_side)))
        if logo is not None:
            draw_pixmap_fit(p, logo, logo_rect)
        else:
            p.setPen(QPen(theme.c("accent"), 2.4))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(logo_rect.adjusted(4, 4, -4, -4))
            p.setFont(ctx.assets.font("title", logo_side * 0.4))
            p.setPen(theme.c("light"))
            p.drawText(logo_rect, Qt.AlignCenter, "J")

        # title block
        tx = logo_rect.right() + 14
        banner = ctx.assets.pixmap("logo/title_banner.png", QSize(int(self._title_w), int(rect.height() - 10)))
        if banner is not None:
            p.save()
            p.setOpacity(0.30)
            lg = ctx.assets.logical_size(banner)
            p.drawPixmap(QRectF(tx - 4, (rect.height() - lg.height()) / 2, lg.width(), lg.height()), banner,
                         QRectF(banner.rect()))
            p.restore()
        title_font: QFont = ctx.assets.font("title", 30 * sc)
        title_font.setLetterSpacing(QFont.AbsoluteSpacing, 2.0)
        p.setFont(title_font)
        p.setPen(theme.c("text"))
        p.drawText(QRectF(tx, 4, self._title_w, rect.height() * 0.58), Qt.AlignLeft | Qt.AlignVCenter, "J.A.R.V.I.S")
        sub_font = ctx.assets.font("ui", 12.5 * sc, bold=True)
        sub_font.setLetterSpacing(QFont.AbsoluteSpacing, 0.4)
        p.setFont(sub_font)
        p.setPen(theme.c("accent").lighter(125))
        p.drawText(QRectF(tx, rect.height() * 0.56, self._title_w, rect.height() * 0.34),
                   Qt.AlignLeft | Qt.AlignTop, FULL_FORM)
        p.end()
