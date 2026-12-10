"""Installed-application catalogue (Start Menu scan) loaded on a worker thread."""
from __future__ import annotations

from PySide6.QtCore import QObject, QThreadPool, Signal

from core.workers import FuncWorker
from integrations.application_launcher import InstalledApp, discover_installed_apps
from utils.logger import get_logger

log = get_logger("catalog")


class AppCatalog(QObject):
    loaded = Signal(list)

    def __init__(self, pool: QThreadPool, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = pool
        self.apps: list[InstalledApp] = []
        self._worker: FuncWorker | None = None
        self._job = 0

    def get(self) -> list[InstalledApp]:
        return self.apps

    def refresh(self) -> None:
        if self._worker is not None:
            return
        self._job += 1
        worker = FuncWorker(self._job, discover_installed_apps)
        worker.signals.finished.connect(self._done)
        self._worker = worker
        self._pool.start(worker)

    def _done(self, _job: int, ok: bool, result: object) -> None:
        self._worker = None
        if ok and isinstance(result, list):
            self.apps = result
            self.loaded.emit(result)
        else:
            log.warning("App discovery failed: %r", result)
            self.loaded.emit([])
