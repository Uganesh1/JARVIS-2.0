"""Main application window: header + navigation + animated page stack + toasts + boot overlay."""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QEasingCurve, QEvent, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QGraphicsOpacityEffect, QMainWindow, QMessageBox, QStackedWidget,
                               QVBoxLayout, QWidget)

from services.notification_service import ToastManager
from ui.about_page import AboutPage
from ui.apps_page import AppsPage
from ui.assets_page import AssetsPage
from ui.boot_overlay import BootOverlay
from ui.developer_page import DeveloperPage
from ui.dashboard import Dashboard
from ui.settings_page import SettingsPage
from ui.tools_page import ToolsPage
from ui.voice_page import VoicePage
from ui.widgets.background import BackgroundWidget
from ui.widgets.header_bar import HeaderBar
from ui.widgets.hud import HudPanel
from ui.widgets.nav_bar import ITEMS, NavBar
from utils.constants import APP_TITLE
from utils.logger import get_logger
from utils.paths import asset_path

log = get_logger("window")
MIN_W, MIN_H = 1100, 640


class FadeStack(QStackedWidget):
    """QStackedWidget with a short cross-fade when the page changes."""

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._anim: QPropertyAnimation | None = None
        self._fade_target: QWidget | None = None

    def _finish_fade(self) -> None:
        """Always safe to call: tolerates objects Qt has already deleted."""
        anim, target = self._anim, self._fade_target
        self._anim = self._fade_target = None
        if anim is not None:
            try:
                anim.stop()
                anim.deleteLater()
            except RuntimeError:
                pass
        if target is not None:
            try:
                target.setGraphicsEffect(None)
            except RuntimeError:
                pass

    def fade_to(self, index: int) -> None:
        if index == self.currentIndex():
            return
        self._finish_fade()
        target = self.widget(index)
        if self.ctx.anim.intensity == "Low" or not self.isVisible():
            self.setCurrentIndex(index)
            return
        effect = QGraphicsOpacityEffect(target)
        effect.setOpacity(0.0)
        target.setGraphicsEffect(effect)
        self.setCurrentIndex(index)
        anim = QPropertyAnimation(effect, b"opacity", self)
        anim.setDuration(240)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.finished.connect(self._finish_fade)
        self._anim, self._fade_target = anim, target
        anim.start()


class MainWindow(QMainWindow):
    def __init__(self, ctx) -> None:
        super().__init__()
        self.ctx = ctx
        self._closing = False
        self._style_scale = 0.0
        self.setWindowTitle(APP_TITLE)
        self.setMinimumSize(MIN_W, MIN_H)
        icon_path = asset_path("logo/jarvis_icon.png")
        if not icon_path.is_file():
            icon_path = asset_path("logo/jarvis_logo.png")
        if icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.bg = BackgroundWidget(ctx)
        self.setCentralWidget(self.bg)
        lay = QVBoxLayout(self.bg)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self.header = HeaderBar(ctx)
        self.nav = NavBar(ctx)
        self.stack = FadeStack(ctx)
        lay.addWidget(self.header)
        lay.addWidget(self.nav)
        lay.addWidget(self.stack, 1)

        self.dashboard = Dashboard(ctx)
        self.voice_page = VoicePage(ctx)
        self.tools_page = ToolsPage(ctx)
        self.apps_page = AppsPage(ctx)
        self.settings_page = SettingsPage(ctx)
        self.about_page = AboutPage(ctx)
        self.assets_page = AssetsPage(ctx)
        self.developer_page = DeveloperPage(ctx)
        for page in (self.dashboard, self.voice_page, self.tools_page, self.apps_page, self.settings_page,
                     self.about_page, self.assets_page, self.developer_page):
            self.stack.addWidget(page)

        self.nav.selected.connect(self.go_to)
        self.dashboard.open_tools.connect(lambda: self.go_to(2))
        self.header.settings_clicked.connect(lambda: self.go_to(4))
        self.header.stats_clicked.connect(lambda: self.go_to(2))
        self.header.exit_requested.connect(self.close)

        self.toasts = ToastManager(ctx, self.bg)
        ctx.controller.confirmation_requested.connect(self._confirm_dialog)
        ctx.theme.changed.connect(self._restyle)

        for i in range(len(ITEMS)):
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self, activated=lambda i=i: self.go_to(i))
        QShortcut(QKeySequence("Ctrl+Space"), self, activated=ctx.controller.toggle_listening)
        QShortcut(QKeySequence("F11"), self, activated=self._toggle_fullscreen)
        QShortcut(QKeySequence("Esc"), self, activated=self._exit_fullscreen)

        self._style_timer = QTimer(self)
        self._style_timer.setSingleShot(True)
        self._style_timer.setInterval(120)
        self._style_timer.timeout.connect(self._restyle)
        self._update_scale(1280, 720)
        self._restyle()

        geo = ctx.config.get("window/geometry")
        if isinstance(geo, (QByteArray, bytes)) and len(geo) > 0 and not ctx.config.get_bool("startup/maximized"):
            self.restoreGeometry(geo)
        else:
            self._default_size()

    # -- geometry / scale -------------------------------------------------------------------------------------------
    def _default_size(self) -> None:
        screen = QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else None
        w = min(1600, avail.width() - 60) if avail else 1280
        h = min(900, avail.height() - 60) if avail else 760
        self.resize(max(MIN_W, w), max(MIN_H, h))

    def _update_scale(self, w: int, h: int) -> None:
        s = min(w / 1920.0, h / 1080.0)
        scale = max(0.8, min(1.25, 0.55 + 0.45 * s))
        if abs(scale - self.ctx.scale) < 0.015 and self._style_scale:
            return
        self.ctx.scale = scale
        self.header.setFixedHeight(round(80 * scale))
        self.nav.setFixedHeight(round(46 * scale))
        self.header.apply_scale()
        for panel in self.findChildren(HudPanel):
            panel._apply_margins()
        self._style_timer.start()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._update_scale(event.size().width(), event.size().height())

    def _restyle(self) -> None:
        app = QApplication.instance()
        sheet = self.ctx.theme.stylesheet(self.ctx.scale, self.ctx.assets.families)
        if sheet:
            app.setStyleSheet(sheet)
        self._style_scale = self.ctx.scale
        self.bg.update()

    def _toggle_fullscreen(self) -> None:
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def _exit_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()

    def changeEvent(self, event) -> None:  # noqa: N802
        super().changeEvent(event)
        if event.type() == QEvent.WindowStateChange and not self._closing:
            minimised = self.isMinimized()
            self.ctx.anim.set_paused(minimised)
            self.ctx.assets.set_suspended(minimised)

    # -- navigation ---------------------------------------------------------------------------------------------------
    def go_to(self, index: int) -> None:
        self.nav.set_current(index)
        self.stack.fade_to(index)

    # -- start-up ------------------------------------------------------------------------------------------------------
    def begin(self) -> None:
        """Show the window, play the boot sequence, then greet the user."""
        if self.ctx.config.get_bool("startup/maximized"):
            self.showMaximized()
        else:
            self.show()
        self.ctx.audio.play("startup", force=True)
        overlay = BootOverlay(self.ctx, self.bg)
        overlay.show()
        overlay.raise_()
        overlay.finished.connect(self._after_boot)
        self._overlay = overlay
        self.bg.installEventFilter(self)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if obj is self.bg and event.type() == QEvent.Resize:
            overlay = getattr(self, "_overlay", None)
            if overlay is not None:
                try:
                    overlay.resize(self.bg.size())
                except RuntimeError:           # overlay already deleted
                    self._overlay = None
        return False

    def _after_boot(self) -> None:
        self._overlay = None
        self.ctx.controller.announce_start()
        self.ctx.controller.greet()
        if not self.ctx.ai.any_configured():
            self.go_to(4)                       # Settings: paste your free API key under AI providers

    # -- confirmations ----------------------------------------------------------------------------------------------------
    def _confirm_dialog(self, what: str) -> None:
        def ask() -> None:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Warning)
            box.setWindowTitle("Please confirm")
            box.setText(f"Do you really want to {what}?")
            box.setInformativeText("The action starts in 10 seconds. Say or type “cancel shutdown” to abort.")
            box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            box.setDefaultButton(QMessageBox.No)
            accepted = box.exec() == QMessageBox.Yes
            self.ctx.controller.confirm(accepted)
        QTimer.singleShot(0, ask)

    # -- shutdown -------------------------------------------------------------------------------------------------------------
    def closeEvent(self, event) -> None:  # noqa: N802
        if self._closing:
            event.accept()
            return
        self._closing = True
        log.info("Shutting down")
        try:
            self.ctx.config.set("window/geometry", self.saveGeometry())
        except Exception:  # noqa: BLE001
            log.exception("Could not save window geometry")
        event.ignore()
        self.hide()
        self.ctx.audio.play("shutdown", force=True)
        QTimer.singleShot(900 if self.ctx.config.get_bool("sound/enabled") else 50, self._finalize)

    def _finalize(self) -> None:
        for step in (self.ctx.controller.shutdown, self.ctx.monitor.stop, self.ctx.weather.stop,
                     self.ctx.anim.shutdown, self.ctx.assets.shutdown, self.ctx.config.sync):
            try:
                step()
            except Exception:  # noqa: BLE001 - keep shutting down whatever happens
                log.exception("Error during shutdown step %s", getattr(step, "__qualname__", step))
        log.info("Goodbye")
        QApplication.instance().quit()
