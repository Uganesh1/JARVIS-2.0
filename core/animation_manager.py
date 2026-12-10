"""One shared animation clock for every animated widget (no per-widget timers).

Widgets mix in TickMixin; they receive on_tick(dt, t) only while visible, so hidden pages and
minimised windows cost nothing. FPS follows the 'Animation intensity' setting.
"""
from __future__ import annotations

from PySide6.QtCore import QElapsedTimer, QObject, Qt, QTimer, Signal

from utils.logger import get_logger

log = get_logger("anim")
FPS_BY_INTENSITY = {"Low": 20, "Medium": 30, "High": 60}


class AnimationManager(QObject):
    tick = Signal(float, float)       # dt seconds, total seconds
    second_tick = Signal()            # once per second (clock, uptime labels, ...)

    def __init__(self, config, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._subscribers = 0
        self._paused = False
        self._clock = QElapsedTimer()
        self._clock.start()
        self._last_ms = 0

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.timeout.connect(self._on_timeout)

        self._seconds = QTimer(self)
        self._seconds.setInterval(1000)
        self._seconds.timeout.connect(self.second_tick)
        self._seconds.start()

        config.changed.connect(self._on_config_changed)
        self.apply_intensity()

    # -- configuration --------------------------------------------------------------------------
    @property
    def intensity(self) -> str:
        value = self._config.get_str("ui/animation")
        return value if value in FPS_BY_INTENSITY else "Medium"

    @property
    def fps(self) -> int:
        return FPS_BY_INTENSITY[self.intensity]

    def apply_intensity(self) -> None:
        self._timer.setInterval(round(1000 / self.fps))
        log.info("Animation intensity: %s (%d FPS)", self.intensity, self.fps)

    def _on_config_changed(self, key: str, _value: object) -> None:
        if key == "ui/animation":
            self.apply_intensity()

    # -- subscription -----------------------------------------------------------------------------
    def subscribe(self) -> None:
        self._subscribers += 1
        self._refresh()

    def unsubscribe(self) -> None:
        self._subscribers = max(0, self._subscribers - 1)
        self._refresh()

    def set_paused(self, paused: bool) -> None:
        """Pause everything (window minimised / app inactive)."""
        self._paused = paused
        self._refresh()

    def _refresh(self) -> None:
        should_run = self._subscribers > 0 and not self._paused
        if should_run and not self._timer.isActive():
            self._last_ms = self._clock.elapsed()
            self._timer.start()
        elif not should_run and self._timer.isActive():
            self._timer.stop()

    def _on_timeout(self) -> None:
        now = self._clock.elapsed()
        dt = min(0.1, max(0.0, (now - self._last_ms) / 1000.0))
        self._last_ms = now
        self.tick.emit(dt, now / 1000.0)

    def shutdown(self) -> None:
        self._timer.stop()
        self._seconds.stop()


class TickMixin:
    """Put BEFORE QWidget in the bases:  class Foo(TickMixin, QWidget).

    Call self.bind_anim(ctx.anim) in __init__ and override on_tick(dt, t).
    """

    _tick_manager: AnimationManager | None = None
    _tick_active = False

    def bind_anim(self, manager: AnimationManager) -> None:
        self._tick_manager = manager

    def showEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        super().showEvent(event)          # type: ignore[misc]
        self._tick_start()

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)          # type: ignore[misc]
        self._tick_stop()

    def _tick_start(self) -> None:
        if self._tick_manager is not None and not self._tick_active:
            self._tick_manager.tick.connect(self.on_tick)
            self._tick_manager.subscribe()
            self._tick_active = True

    def _tick_stop(self) -> None:
        if self._tick_manager is not None and self._tick_active:
            try:
                self._tick_manager.tick.disconnect(self.on_tick)
            except (RuntimeError, TypeError):
                pass
            self._tick_manager.unsubscribe()
            self._tick_active = False

    def on_tick(self, dt: float, t: float) -> None:
        self.update()                     # type: ignore[attr-defined]
