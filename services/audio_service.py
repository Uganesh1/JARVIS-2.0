"""UI sound effects with enable/volume settings and anti-overlap logic."""
from __future__ import annotations

import time

from utils.logger import get_logger

log = get_logger("audio")

_MIN_GAP_SAME = 0.6       # seconds before the same sound may repeat
_MIN_GAP_ANY = 0.12       # seconds between different sounds (avoids machine-gun overlap)


class AudioService:
    def __init__(self, assets, config) -> None:
        self._assets = assets
        self._config = config
        self._last: dict[str, float] = {}
        self._last_any = 0.0
        self._current = None

    def play(self, name: str, *, force: bool = False) -> None:
        """Play sounds/<name>.wav if sound is enabled; silently skip when the file is missing."""
        if not self._config.get_bool("sound/enabled"):
            return
        now = time.monotonic()
        if not force and (now - self._last.get(name, 0.0) < _MIN_GAP_SAME
                          or now - self._last_any < _MIN_GAP_ANY):
            return
        effect = self._assets.sound(name)
        if effect is None:
            return
        if self._current is not None and self._current is not effect:
            self._current.stop()
        effect.setVolume(max(0.0, min(1.0, self._config.get_int("sound/volume") / 100.0)))
        effect.play()
        self._current = effect
        self._last[name] = self._last_any = now

    def stop(self) -> None:
        if self._current is not None:
            self._current.stop()
