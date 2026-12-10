"""Weather via Open-Meteo (free, no API key). Runs off the GUI thread; fails gracefully offline."""
from __future__ import annotations

import requests
from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal

from utils.logger import get_logger

log = get_logger("weather")
GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
REFRESH_MS = 15 * 60 * 1000
TIMEOUT = (5, 8)

_WMO = [
    ({0}, "Clear sky", "clear"), ({1}, "Mainly clear", "clear"), ({2}, "Partly cloudy", "partly"),
    ({3}, "Overcast", "cloudy"), ({45, 48}, "Fog", "fog"),
    ({51, 53, 55, 56, 57}, "Drizzle", "rain"), ({61, 63, 65, 66, 67}, "Rain", "rain"),
    ({71, 73, 75, 77, 85, 86}, "Snow", "snow"), ({80, 81, 82}, "Rain showers", "rain"),
    ({95, 96, 99}, "Thunderstorm", "storm"),
]


def describe(code: int) -> tuple[str, str]:
    for codes, text, kind in _WMO:
        if code in codes:
            return text, kind
    return "Unknown", "cloudy"


class _Signals(QObject):
    done = Signal(dict)
    failed = Signal(str)


class _Job(QRunnable):
    def __init__(self, city: str, geo_cache: dict) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self.signals = _Signals()
        self._city, self._geo = city, geo_cache

    def run(self) -> None:
        try:
            if self._city not in self._geo:
                r = requests.get(GEO_URL, params={"name": self._city, "count": 1, "format": "json"},
                                 timeout=TIMEOUT)
                r.raise_for_status()
                results = r.json().get("results") or []
                if not results:
                    self.signals.failed.emit(f"City not found: {self._city}")
                    return
                self._geo[self._city] = (results[0]["latitude"], results[0]["longitude"],
                                         results[0].get("name", self._city))
            lat, lon, name = self._geo[self._city]
            r = requests.get(FORECAST_URL, params={
                "latitude": lat, "longitude": lon, "timezone": "auto",
                "current": "temperature_2m,weather_code,is_day"}, timeout=TIMEOUT)
            r.raise_for_status()
            cur = r.json()["current"]
            text, kind = describe(int(cur["weather_code"]))
            self.signals.done.emit({"temp": round(cur["temperature_2m"]), "text": text,
                                    "kind": kind, "city": name, "is_day": bool(cur.get("is_day", 1))})
        except requests.exceptions.RequestException:
            self.signals.failed.emit("Offline")
        except (KeyError, ValueError, TypeError) as exc:
            log.warning("Unexpected weather reply: %s", exc)
            self.signals.failed.emit("Weather unavailable")


class WeatherService(QObject):
    updated = Signal(dict)
    unavailable = Signal(str)

    def __init__(self, config, pool: QThreadPool, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._pool = pool
        self._geo: dict = {}
        self._job: _Job | None = None
        self._timer = QTimer(self)
        self._timer.setInterval(REFRESH_MS)
        self._timer.timeout.connect(self.refresh)
        config.changed.connect(lambda key, _v: self.refresh() if key == "user/city" else None)

    def start(self) -> None:
        self._timer.start()
        self.refresh()

    def stop(self) -> None:
        self._timer.stop()

    def refresh(self) -> None:
        city = self._config.get_str("user/city").strip()
        if not city:
            self.unavailable.emit("Set city")
            return
        if self._job is not None:
            return
        job = _Job(city, self._geo)
        job.signals.done.connect(self._on_done)
        job.signals.failed.connect(self._on_failed)
        self._job = job
        self._pool.start(job)

    def _on_done(self, data: dict) -> None:
        self._job = None
        log.info("Weather updated: %s %s°C", data["city"], data["temp"])
        self.updated.emit(data)

    def _on_failed(self, reason: str) -> None:
        self._job = None
        log.info("Weather unavailable: %s", reason)
        self.unavailable.emit(reason)
