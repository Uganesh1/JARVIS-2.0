"""Live system telemetry from psutil (real values only)."""
from __future__ import annotations

import os
import sys
import time

import psutil
from PySide6.QtCore import QObject, QTimer, Signal

from utils.logger import get_logger

log = get_logger("monitor")


def format_rate(bytes_per_s: float) -> tuple[str, str]:
    """Return (value, unit) such as ('1.2', 'MB/s')."""
    if bytes_per_s < 1024:
        return f"{bytes_per_s:.0f}", "B/s"
    if bytes_per_s < 1024 ** 2:
        return f"{bytes_per_s / 1024:.0f}", "KB/s"
    return f"{bytes_per_s / 1024 ** 2:.1f}", "MB/s"


def system_drive() -> str:
    return (os.environ.get("SystemDrive", "C:") + "\\") if sys.platform == "win32" else "/"


class SystemMonitor(QObject):
    updated = Signal(dict)

    def __init__(self, interval_ms: int = 1000, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.latest: dict = {}
        self._disk_path = system_drive()
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._poll)
        self._last_net = psutil.net_io_counters()
        self._last_t = time.monotonic()
        self._link_bps = 12_500_000.0       # assume 100 Mbit/s until the real link speed is known
        self._polls = 0
        self._warned = False
        psutil.cpu_percent(interval=None)   # prime the CPU counter

    def start(self) -> None:
        if not self._timer.isActive():
            self._timer.start()
            self._poll()
            log.info("System monitor started")

    def stop(self) -> None:
        self._timer.stop()

    def _update_link_speed(self) -> None:
        try:
            speeds = [s.speed for s in psutil.net_if_stats().values() if s.isup and s.speed > 0]
            if speeds:
                self._link_bps = max(speeds) * 125_000.0   # Mbit/s -> bytes/s
        except Exception:  # noqa: BLE001
            pass

    def _poll(self) -> None:
        try:
            cpu = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory()
            disk = psutil.disk_usage(self._disk_path)
            now = time.monotonic()
            counters = psutil.net_io_counters()
            dt = max(0.2, now - self._last_t)
            down = max(0.0, (counters.bytes_recv - self._last_net.bytes_recv) / dt)
            up = max(0.0, (counters.bytes_sent - self._last_net.bytes_sent) / dt)
            self._last_net, self._last_t = counters, now
            if self._polls % 10 == 0:
                self._update_link_speed()
            self._polls += 1
            self.latest = {
                "cpu": cpu, "ram": mem.percent, "ram_used": mem.used, "ram_total": mem.total,
                "disk": disk.percent, "disk_used": disk.used, "disk_total": disk.total,
                "disk_path": self._disk_path, "down": down, "up": up,
                "net_frac": min(1.0, (down + up) / self._link_bps),
            }
            self.updated.emit(self.latest)
        except Exception:  # noqa: BLE001 - keep the dashboard alive
            if not self._warned:
                log.exception("System monitoring error (further errors suppressed)")
                self._warned = True
