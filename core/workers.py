"""Generic background job runner (QRunnable). Results come back via a queued Qt signal."""
from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, Signal

from utils.logger import get_logger

log = get_logger("workers")


class WorkerSignals(QObject):
    finished = Signal(int, bool, object)      # job id, success, result-or-exception


class FuncWorker(QRunnable):
    def __init__(self, job_id: int, fn, *args) -> None:
        super().__init__()
        self.setAutoDelete(False)             # Python owns it until the result is delivered
        self.job_id = job_id
        self.signals = WorkerSignals()
        self._fn, self._args = fn, args

    def run(self) -> None:
        try:
            result = self._fn(*self._args)
        except BaseException as exc:  # noqa: BLE001 - always report back to the GUI thread
            log.debug("Job %d raised %r", self.job_id, exc)
            self.signals.finished.emit(self.job_id, False, exc)
        else:
            self.signals.finished.emit(self.job_id, True, result)
