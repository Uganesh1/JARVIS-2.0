"""J.A.R.V.I.S V2.0 - Just A Rather Very Intelligent System.

Run:  python main.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

# Make imports independent of the current working directory.
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from utils.paths import ensure_dirs  # noqa: E402

ensure_dirs()
from utils.logger import setup_logging  # noqa: E402

log = setup_logging()


def _set_windows_app_id() -> None:
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("CosmicAuthor.JARVIS.V2")
        except Exception:  # noqa: BLE001 - cosmetic only (taskbar icon grouping)
            pass


def main() -> int:
    from PySide6.QtCore import QLockFile, Qt, QThreadPool
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QApplication, QMessageBox

    log.info("Starting J.A.R.V.I.S V2.0 (Python %s)", sys.version.split()[0])
    _set_windows_app_id()
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("JARVIS")
    app.setOrganizationName("JARVIS")
    app.setApplicationDisplayName("J.A.R.V.I.S V2.0")

    lock = QLockFile(str(Path(tempfile.gettempdir()) / "jarvis_v2.lock"))
    # a restart requested from the Assets page starts the new copy while the old one is still closing
    if not lock.tryLock(10000 if "--restarted" in sys.argv else 100):
        QMessageBox.information(None, "J.A.R.V.I.S", "J.A.R.V.I.S is already running.")
        return 0

    from core.animation_manager import AnimationManager
    from core.app_context import AppContext
    from core.asset_manager import AssetManager
    from core.assistant_controller import AssistantController
    from core.event_manager import EventManager
    from integrations.ai_service import AIService
    from integrations.speech_service import SpeechService
    from services.app_catalog import AppCatalog
    from services.audio_service import AudioService
    from services.music_service import MusicService
    from services.system_monitor import SystemMonitor
    from services.weather_service import WeatherService
    from ui.main_window import MainWindow
    from utils.config import Config, load_env
    from utils.theme import Theme

    load_env()
    config = Config()
    theme = Theme(config.get_str("ui/theme"))
    config.changed.connect(lambda key, value: theme.set_theme(str(value)) if key == "ui/theme" else None)

    assets = AssetManager()
    assets.load_fonts()
    found, missing = assets.audit()
    if missing:
        log.info("%d optional asset files not provided; built-in graphics will be used", len(missing))

    pool = QThreadPool(app)
    pool.setMaxThreadCount(6)
    ctx = AppContext(config=config, theme=theme, assets=assets, pool=pool)
    ctx.events = EventManager(app)
    ctx.anim = AnimationManager(config, app)
    ctx.audio = AudioService(assets, config)
    ctx.monitor = SystemMonitor(1000, app)
    ctx.weather = WeatherService(config, pool, app)
    ctx.music = MusicService(config, app)
    ctx.speech = SpeechService(config, pool, app)
    ctx.ai = AIService(config)
    ctx.catalog = AppCatalog(pool, app)
    ctx.controller = AssistantController(ctx, ctx.catalog.get)

    window = MainWindow(ctx)
    ctx.monitor.start()
    ctx.weather.start()
    ctx.catalog.refresh()
    window.begin()
    code = app.exec()
    lock.unlock()
    log.info("Exited with code %s", code)
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # noqa: BLE001
        log.critical("Fatal error during startup", exc_info=True)
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox
            if QApplication.instance() is None:
                QApplication(sys.argv)
            QMessageBox.critical(None, "J.A.R.V.I.S", "J.A.R.V.I.S could not start.\n\nDetails were written to "
                                                        "logs/jarvis.log")
        except Exception:  # noqa: BLE001
            pass
        sys.exit(1)
