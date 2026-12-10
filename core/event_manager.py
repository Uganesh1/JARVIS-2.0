"""Application event hub: the Recent Activity feed and toast notifications."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime

from PySide6.QtCore import QObject, Signal

from utils.logger import get_logger

log = get_logger("events")


@dataclass
class ActivityEvent:
    kind: str                    # start | voice | command | executed | app | search | music | system | success | error | info
    text: str
    time: datetime = field(default_factory=datetime.now)


class EventManager(QObject):
    activity = Signal(object)            # ActivityEvent
    notify = Signal(str, str, str)       # level (info|success|warning|error), title, message

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.history: deque[ActivityEvent] = deque(maxlen=200)   # newest first

    def log_activity(self, kind: str, text: str) -> None:
        event = ActivityEvent(kind, text)
        self.history.appendleft(event)
        log.info("Activity [%s] %s", kind, text)
        self.activity.emit(event)

    def toast(self, level: str, title: str, message: str) -> None:
        self.notify.emit(level, title, message)
