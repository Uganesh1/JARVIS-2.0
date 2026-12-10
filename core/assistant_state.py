"""Assistant state machine: the single source of truth for every visual state."""
from __future__ import annotations

from enum import Enum

from PySide6.QtCore import QObject, QTimer, Signal

from utils.logger import get_logger

log = get_logger("state")


class AssistantState(str, Enum):
    IDLE = "IDLE"
    LISTENING = "LISTENING"
    PROCESSING = "PROCESSING"
    THINKING = "THINKING"
    SPEAKING = "SPEAKING"
    EXECUTING = "EXECUTING"
    SUCCESS = "SUCCESS"
    ERROR = "ERROR"


S = AssistantState

# state -> (default status text, theme colour key)
STATE_INFO: dict[AssistantState, tuple[str, str]] = {
    S.IDLE: ("How can I help you today?", "accent"),
    S.LISTENING: ("Listening... Speak now", "light"),
    S.PROCESSING: ("Processing your request...", "accent2"),
    S.THINKING: ("Thinking...", "purple"),
    S.SPEAKING: ("Speaking...", "accent"),
    S.EXECUTING: ("Executing...", "amber"),
    S.SUCCESS: ("Done", "green"),
    S.ERROR: ("Something went wrong", "red"),
}

_ALL = set(AssistantState)
_ALLOWED: dict[AssistantState, set[AssistantState]] = {
    S.IDLE: {S.LISTENING, S.PROCESSING, S.THINKING, S.EXECUTING, S.SPEAKING, S.SUCCESS, S.ERROR},
    S.LISTENING: {S.IDLE, S.PROCESSING, S.ERROR},
    S.PROCESSING: {S.THINKING, S.EXECUTING, S.SPEAKING, S.SUCCESS, S.ERROR, S.IDLE},
    S.THINKING: {S.EXECUTING, S.SPEAKING, S.SUCCESS, S.ERROR, S.IDLE},
    S.EXECUTING: {S.SPEAKING, S.SUCCESS, S.ERROR, S.IDLE},
    S.SPEAKING: {S.SUCCESS, S.IDLE, S.ERROR, S.LISTENING, S.PROCESSING},
    S.SUCCESS: _ALL,
    S.ERROR: _ALL,
}
_REVERT_MS = {S.SUCCESS: 2200, S.ERROR: 4500}


class StateMachine(QObject):
    changed = Signal(object, object, str)       # old state, new state, detail

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.state = AssistantState.IDLE
        self.detail = ""
        self._revert = QTimer(self)
        self._revert.setSingleShot(True)
        self._revert.timeout.connect(self._auto_revert)

    @property
    def busy(self) -> bool:
        return self.state in (S.PROCESSING, S.THINKING, S.EXECUTING)

    def set(self, new: AssistantState, detail: str = "", *, force: bool = False) -> bool:
        old = self.state
        if new != old and not force and new not in _ALLOWED[old]:
            log.debug("Rejected transition %s -> %s", old.value, new.value)
            return False
        self._revert.stop()
        self.state, self.detail = new, detail or STATE_INFO[new][0]
        if new in _REVERT_MS:
            self._revert.start(_REVERT_MS[new])
        if new != old:
            log.info("State %s -> %s%s", old.value, new.value, f" ({detail[:60]})" if detail else "")
        self.changed.emit(old, new, self.detail)
        return True

    def _auto_revert(self) -> None:
        if self.state in _REVERT_MS:
            self.set(S.IDLE)
