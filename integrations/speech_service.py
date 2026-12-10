"""Text-to-speech. Synthesis runs on a worker thread; playback uses QMediaPlayer.

Providers: edge-tts (online, natural English + Tamil voices) and pyttsx3 (offline Windows SAPI).
'auto' tries edge-tts first and falls back to pyttsx3. For WAV output (pyttsx3) the speaking
waveform follows the real audio envelope; for edge-tts (MP3) a smooth level follows playback.
"""
from __future__ import annotations

import importlib.util
import math
import os
import re
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

from utils.logger import get_logger

log = get_logger("tts")
ENV_MS = 40
MAX_CHARS = 700
_TAMIL_RE = re.compile(r"[஀-௿]")
_CLEAN_RES = [(re.compile(r"https?://\S+"), " "), (re.compile(r"[*_`#>~|]+"), " "),
              (re.compile(r"\s+"), " ")]


def clean_for_speech(text: str) -> str:
    for pattern, repl in _CLEAN_RES:
        text = pattern.sub(repl, text)
    return text.strip()[:MAX_CHARS]


def _com_init() -> None:
    """pyttsx3 (SAPI5) needs COM initialised on non-main threads (Windows only)."""
    try:
        import pythoncom  # type: ignore[import-not-found]
        pythoncom.CoInitialize()
        return
    except Exception:  # noqa: BLE001
        pass
    try:
        import comtypes  # type: ignore[import-not-found]
        comtypes.CoInitialize()
    except Exception:  # noqa: BLE001
        pass


def _synth_edge(text: str, voice: str, rate_pct: int, out: Path) -> None:
    import asyncio
    import edge_tts
    rate = f"{rate_pct - 100:+d}%"

    async def go() -> None:
        await edge_tts.Communicate(text, voice, rate=rate).save(str(out))

    asyncio.run(go())


def _synth_pyttsx3(text: str, lang: str, rate_pct: int, out: Path) -> None:
    _com_init()
    import pyttsx3
    engine = pyttsx3.init()
    try:
        voices = engine.getProperty("voices") or []
        wanted = ("tamil", "valluvar") if lang == "ta" else ("india", "english", "zira", "david")
        for voice in voices:
            blob = f"{voice.name} {getattr(voice, 'id', '')}".lower()
            if any(w in blob for w in wanted):
                engine.setProperty("voice", voice.id)
                break
        engine.setProperty("rate", int(175 * rate_pct / 100))
        engine.save_to_file(text, str(out))
        engine.runAndWait()
    finally:
        try:
            engine.stop()
        except Exception:  # noqa: BLE001
            pass


def _wav_envelope(path: Path) -> list[float]:
    try:
        import wave
        import numpy as np
        with wave.open(str(path), "rb") as w:
            rate, channels, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
            raw = w.readframes(w.getnframes())
        if width != 2 or not raw:
            return []
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
        if channels > 1:
            data = data[: len(data) // channels * channels].reshape(-1, channels).mean(axis=1)
        win = max(1, int(rate * ENV_MS / 1000))
        count = len(data) // win
        if count == 0:
            return []
        rms = np.sqrt((data[: count * win].reshape(count, win) ** 2).mean(axis=1))
        peak = max(float(rms.max()), 1.0)
        return [min(1.0, (float(v) / peak) ** 0.7) for v in rms]
    except Exception as exc:  # noqa: BLE001
        log.debug("Envelope extraction skipped: %s", exc)
        return []


class _Signals(QObject):
    done = Signal(int, str, object)       # job id, file path, envelope (list|None)
    failed = Signal(int, str)


class _SynthJob(QRunnable):
    def __init__(self, job_id: int, text: str, lang: str, provider: str, voice: str,
                 rate_pct: int) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self.signals = _Signals()
        self._args = (job_id, text, lang, provider, voice, rate_pct)

    def run(self) -> None:
        job_id, text, lang, provider, voice, rate_pct = self._args
        chain = {"edge": ["edge"], "pyttsx3": ["pyttsx3"]}.get(provider, ["edge", "pyttsx3"])
        errors: list[str] = []
        for name in chain:
            suffix = ".mp3" if name == "edge" else ".wav"
            fd, tmp = tempfile.mkstemp(suffix=suffix, prefix="jarvis_tts_")
            os.close(fd)
            path = Path(tmp)
            try:
                if name == "edge":
                    _synth_edge(text, voice, rate_pct, path)
                else:
                    _synth_pyttsx3(text, lang, rate_pct, path)
                if path.stat().st_size < 512:
                    raise RuntimeError("synthesis produced an empty file")
                env = _wav_envelope(path) if suffix == ".wav" else None
                log.info("TTS synthesised with %s (%d chars)", name, len(text))
                self.signals.done.emit(job_id, str(path), env)
                return
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{name}: {exc}")
                log.warning("TTS provider %s failed: %s", name, exc)
                path.unlink(missing_ok=True)
        self.signals.failed.emit(job_id, "; ".join(errors) or "no TTS provider available")


class SpeechService(QObject):
    started = Signal()
    finished = Signal(bool, str)          # ok, message

    def __init__(self, config, pool: QThreadPool, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._pool = pool
        self._player = QMediaPlayer(self)
        self._output = QAudioOutput(self)
        self._output.setVolume(1.0)
        self._player.setAudioOutput(self._output)
        self._player.mediaStatusChanged.connect(self._on_status)
        self._player.errorOccurred.connect(self._on_error)
        self._job_id = 0
        self._jobs: dict[int, _SynthJob] = {}
        self._active = False
        self._file: Path | None = None
        self._envelope: list[float] | None = None
        self._t0 = 0.0

    @staticmethod
    def available() -> tuple[bool, str]:
        have = [m for m in ("edge_tts", "pyttsx3") if importlib.util.find_spec(m)]
        if have:
            return True, ""
        return False, "Install edge-tts or pyttsx3 for spoken replies"

    @property
    def is_speaking(self) -> bool:
        return self._active

    def speak(self, text: str) -> bool:
        text = clean_for_speech(text)
        ok, reason = self.available()
        if not text or not ok:
            if not ok:
                log.warning("TTS unavailable: %s", reason)
            return False
        self.stop()
        self._job_id += 1
        job_id = self._job_id
        lang = "ta" if _TAMIL_RE.search(text) else "en"
        voice = self._config.get_str("tts/voice_ta" if lang == "ta" else "tts/voice_en")
        job = _SynthJob(job_id, text, lang, self._config.get_str("tts/provider"), voice,
                        max(50, min(200, self._config.get_int("tts/rate"))))
        job.signals.done.connect(self._on_synth_done)
        job.signals.failed.connect(self._on_synth_failed)
        self._jobs[job_id] = job
        self._active = True
        self._pool.start(job)
        return True

    def stop(self) -> None:
        was_active = self._active
        self._job_id += 1                     # invalidates any in-flight synthesis
        self._active = False
        self._player.stop()
        self._player.setSource(QUrl())
        self._cleanup_file()
        if was_active:
            self.finished.emit(False, "stopped")

    def current_level(self) -> float:
        if not self._active or self._player.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
            return 0.0
        if self._envelope:
            index = int(self._player.position() / ENV_MS)
            return self._envelope[index] if 0 <= index < len(self._envelope) else 0.0
        t = time.monotonic() - self._t0
        return max(0.0, 0.45 + 0.30 * math.sin(t * 9.0) * math.sin(t * 2.3 + 1.0)
                   + 0.15 * math.sin(t * 21.0))

    def shutdown(self) -> None:
        self._job_id += 1
        self._active = False
        self._player.stop()
        self._player.setSource(QUrl())
        self._cleanup_file()

    # -- internals ----------------------------------------------------------------------------------
    def _on_synth_done(self, job_id: int, path: str, envelope: object) -> None:
        self._jobs.pop(job_id, None)
        if job_id != self._job_id or not self._active:
            Path(path).unlink(missing_ok=True)
            return
        self._cleanup_file()
        self._file = Path(path)
        self._envelope = envelope if isinstance(envelope, list) else None
        self._t0 = time.monotonic()
        self._player.setSource(QUrl.fromLocalFile(path))
        self._player.play()
        self.started.emit()

    def _on_synth_failed(self, job_id: int, message: str) -> None:
        self._jobs.pop(job_id, None)
        if job_id == self._job_id and self._active:
            self._finish(False, f"Speech synthesis failed: {message[:120]}")

    def _on_status(self, status) -> None:
        if not self._active:
            return
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self._finish(True, "")
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            self._finish(False, "Could not play the synthesised speech")

    def _on_error(self, _error, message: str) -> None:
        if self._active:
            log.warning("Speech playback error: %s", message)
            self._finish(False, message or "Playback error")

    def _finish(self, ok: bool, message: str) -> None:
        self._active = False
        self._player.stop()
        self._player.setSource(QUrl())
        self._cleanup_file()
        self.finished.emit(ok, message)

    def _cleanup_file(self) -> None:
        if self._file is not None:
            try:
                self._file.unlink(missing_ok=True)
            except OSError:
                log.debug("Temp speech file still locked: %s", self._file)
            self._file = None
        self._envelope = None
