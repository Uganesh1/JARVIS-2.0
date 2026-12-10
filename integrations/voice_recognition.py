"""Microphone capture + speech-to-text on a dedicated QThread (never on the GUI thread).

Audio is captured with sounddevice, endpointed with a calibrated energy threshold, transcribed in
memory (never written to disk) via Google Web Speech and/or Gemini audio transcription.
"""
from __future__ import annotations

import importlib.util
import io
import queue
import threading
import time
import wave
from collections import deque
from typing import Callable

from PySide6.QtCore import QThread, Signal

from utils.logger import get_logger

log = get_logger("voice")

RATE = 16000
BLOCK = 1024                 # 64 ms
CALIBRATION_BLOCKS = 6
NO_SPEECH_TIMEOUT_S = 8.0
MIN_SPEECH_BLOCKS = 4

_PIP_NAMES = {"sounddevice": "sounddevice", "numpy": "numpy",
              "speech_recognition": "SpeechRecognition"}


def voice_available() -> tuple[bool, str]:
    missing = [pip for mod, pip in _PIP_NAMES.items() if importlib.util.find_spec(mod) is None]
    if missing:
        return False, "Missing packages: " + ", ".join(missing) + " (run pip install -r requirements.txt)"
    try:
        import sounddevice as sd
        if not any(d["max_input_channels"] > 0 for d in sd.query_devices()):
            return False, "No microphone detected"
    except Exception as exc:  # noqa: BLE001 - PortAudio can raise OSError / PortAudioError
        return False, f"Audio system error: {exc}"
    return True, ""


def _default_hostapi(sd) -> int | None:
    try:
        index = sd.default.device[0]
        if index is not None and index >= 0:
            return sd.query_devices(index)["hostapi"]
    except Exception:  # noqa: BLE001
        pass
    return None


def list_input_devices() -> list[str]:
    try:
        import sounddevice as sd
        host = _default_hostapi(sd)
        names: list[str] = []
        for dev in sd.query_devices():
            if dev["max_input_channels"] > 0 and (host is None or dev["hostapi"] == host):
                if dev["name"] not in names:
                    names.append(dev["name"])
        return names
    except Exception as exc:  # noqa: BLE001
        log.warning("Could not list microphones: %s", exc)
        return []


def _device_index(name: str) -> int | None:
    if not name:
        return None
    try:
        import sounddevice as sd
        host = _default_hostapi(sd)
        for index, dev in enumerate(sd.query_devices()):
            if (dev["name"] == name and dev["max_input_channels"] > 0
                    and (host is None or dev["hostapi"] == host)):
                return index
    except Exception:  # noqa: BLE001
        pass
    log.warning("Microphone %r not found; using the system default", name)
    return None


def pcm_to_wav(pcm: bytes) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(pcm)
    return buf.getvalue()


class VoiceListenThread(QThread):
    level = Signal(float)              # 0..1 live microphone level
    speech_started = Signal()
    recognized = Signal(str, str)      # text, language used
    failed = Signal(str, str)          # kind, message

    def __init__(self, device_name: str, language: str, engine: str, silence_s: float,
                 max_s: float, gemini_transcriber: Callable[[bytes], str | None] | None,
                 parent=None) -> None:
        super().__init__(parent)
        self._device_name = device_name
        self._language = language
        self._engine = engine
        self._silence_s = max(0.5, silence_s)
        self._max_s = max(3.0, max_s)
        self._gemini = gemini_transcriber
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    # ----------------------------------------------------------------------------------------
    def run(self) -> None:  # noqa: C901 - one linear capture loop
        try:
            import numpy as np
            import sounddevice as sd
        except Exception as exc:  # noqa: BLE001
            self.failed.emit("unavailable", f"Audio libraries unavailable: {exc}")
            return

        blocks: queue.Queue = queue.Queue()

        def callback(indata, _frames, _time, _status) -> None:
            blocks.put(indata.copy())

        try:
            stream = sd.InputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=BLOCK,
                                    device=_device_index(self._device_name), callback=callback)
            stream.start()
        except Exception as exc:  # noqa: BLE001
            log.error("Microphone could not be opened: %s", exc)
            self.failed.emit("mic", "I couldn't open the microphone. Check Windows privacy "
                                    "settings or pick another device in Settings.")
            return

        log.info("Listening (device=%r, language=%s, engine=%s)", self._device_name or "default",
                 self._language, self._engine)
        frames: list = []
        preroll: deque = deque(maxlen=5)
        calibration: list[float] = []
        threshold = 400.0
        started = False
        silent_blocks = 0
        silence_needed = int(self._silence_s * RATE / BLOCK)
        t_start = time.monotonic()
        speech_t0 = 0.0
        try:
            while not self._cancel.is_set():
                try:
                    block = blocks.get(timeout=0.25)
                except queue.Empty:
                    if not started and time.monotonic() - t_start > NO_SPEECH_TIMEOUT_S:
                        break
                    continue
                samples = block[:, 0].astype(np.float32)
                rms = float(np.sqrt(np.mean(samples * samples)))
                self.level.emit(min(1.0, (rms / 4000.0) ** 0.6))

                if len(calibration) < CALIBRATION_BLOCKS:
                    calibration.append(rms)
                    preroll.append(block)
                    if len(calibration) == CALIBRATION_BLOCKS:
                        threshold = max(float(np.mean(calibration)) * 2.5, 300.0)
                    continue

                now = time.monotonic()
                if not started:
                    preroll.append(block)
                    if rms > threshold:
                        started, speech_t0 = True, now
                        frames.extend(preroll)
                        self.speech_started.emit()
                    elif now - t_start > NO_SPEECH_TIMEOUT_S:
                        break
                else:
                    frames.append(block)
                    silent_blocks = silent_blocks + 1 if rms < threshold else 0
                    if silent_blocks >= silence_needed or now - speech_t0 > self._max_s:
                        break
        finally:
            try:
                stream.stop()
                stream.close()
            except Exception:  # noqa: BLE001
                pass

        if self._cancel.is_set():
            self.failed.emit("cancelled", "Listening cancelled.")
            return
        if not started or len(frames) < MIN_SPEECH_BLOCKS + len(preroll):
            self.failed.emit("no_speech", "I didn't hear anything.")
            return

        pcm = np.concatenate(frames).astype("int16").tobytes()
        self._transcribe(pcm)

    # ----------------------------------------------------------------------------------------
    def _transcribe(self, pcm: bytes) -> None:
        order = {"google": ["google"], "gemini": ["gemini"],
                 "gemini_first": ["gemini", "google"]}.get(self._engine, ["google", "gemini"])
        network_problem = False
        for engine in order:
            if self._cancel.is_set():
                self.failed.emit("cancelled", "Listening cancelled.")
                return
            try:
                if engine == "google":
                    text, lang = self._google(pcm)
                else:
                    if self._gemini is None:
                        continue
                    text, lang = self._gemini(pcm_to_wav(pcm)), "gemini"
                if text:
                    log.info("Recognised speech via %s (%d chars)", engine, len(text))
                    self.recognized.emit(text.strip(), lang)
                    return
            except _NetworkError:
                network_problem = True
                log.warning("Speech engine %s unreachable", engine)
            except Exception as exc:  # noqa: BLE001 - includes AIError from Gemini
                kind = getattr(exc, "kind", "")
                network_problem = network_problem or kind == "network"
                log.warning("Speech engine %s failed: %s", engine, exc)
        if network_problem:
            self.failed.emit("network", "The speech service is unreachable. Check your internet.")
        else:
            self.failed.emit("unintelligible", "Sorry, I couldn't understand that.")

    def _google(self, pcm: bytes) -> tuple[str, str]:
        import speech_recognition as sr
        recognizer = sr.Recognizer()
        audio = sr.AudioData(pcm, RATE, 2)
        languages = ["en-IN", "ta-IN"] if self._language == "auto" else [self._language]
        best: tuple[float, str, str] | None = None
        for index, lang in enumerate(languages):
            try:
                if len(languages) == 1:
                    return recognizer.recognize_google(audio, language=lang), lang
                result = recognizer.recognize_google(audio, language=lang, show_all=True)
            except sr.UnknownValueError:
                continue
            except sr.RequestError as exc:
                raise _NetworkError(str(exc)) from None
            alternatives = result.get("alternative") if isinstance(result, dict) else None
            if alternatives:
                top = alternatives[0]
                score = float(top.get("confidence", 0.6 - 0.1 * index))
                if top.get("transcript") and (best is None or score > best[0]):
                    best = (score, top["transcript"], lang)
        if best is None:
            return "", ""
        return best[1], best[2]


class _NetworkError(Exception):
    pass
