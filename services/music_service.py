"""Local music playback (QMediaPlayer) with simple transport controls."""
from __future__ import annotations

import os
import random
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

from utils.logger import get_logger

log = get_logger("music")
AUDIO_EXT = {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".aac", ".wma", ".opus"}
MAX_SCAN = 4000


class MusicService(QObject):
    track_changed = Signal(str)

    def __init__(self, config, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._player = QMediaPlayer(self)
        self._output = QAudioOutput(self)
        self._output.setVolume(0.7)
        self._player.setAudioOutput(self._output)
        self._player.mediaStatusChanged.connect(self._on_status)
        self._player.errorOccurred.connect(self._on_error)
        self._queue: list[Path] = []
        self._index = -1
        self._base_volume = 0.7

    @property
    def folder(self) -> str:
        return self._config.get_str("paths/music")

    @property
    def is_active(self) -> bool:
        return self._player.playbackState() != QMediaPlayer.PlaybackState.StoppedState

    # -- library --------------------------------------------------------------------------------------
    def _scan(self) -> list[Path]:
        root = Path(self.folder)
        if not root.is_dir():
            return []
        files: list[Path] = []
        for base, _dirs, names in os.walk(root):
            for name in names:
                if Path(name).suffix.lower() in AUDIO_EXT:
                    files.append(Path(base) / name)
                    if len(files) >= MAX_SCAN:
                        return files
        return files

    def play_library(self, query: str = "") -> str | None:
        """Play matching local tracks. Returns the first track title, or None if nothing found."""
        files = self._scan()
        if query:
            words = [w for w in query.lower().split() if w]
            files = [f for f in files if all(w in f.stem.lower() for w in words)]
        if not files:
            return None
        if not query:
            random.shuffle(files)
        self._queue, self._index = files, -1
        self._play_index(0)
        return self._queue[0].stem

    def _play_index(self, index: int) -> None:
        if not self._queue:
            return
        self._index = index % len(self._queue)
        track = self._queue[self._index]
        self._player.setSource(QUrl.fromLocalFile(str(track)))
        self._player.play()
        log.info("Playing %s", track.name)
        self.track_changed.emit(track.stem)

    # -- transport (return False when there is nothing to control) -------------------------------------
    def pause(self) -> bool:
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._player.pause()
            return True
        return False

    def resume(self) -> bool:
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PausedState:
            self._player.play()
            return True
        return False

    def next_track(self) -> bool:
        if not self._queue:
            return False
        self._play_index(self._index + 1)
        return True

    def stop(self) -> bool:
        was_active = self.is_active
        self._player.stop()
        return was_active

    def duck(self, ducked: bool) -> None:
        """Lower the volume while JARVIS listens / speaks."""
        self._output.setVolume(self._base_volume * (0.25 if ducked else 1.0))

    def shutdown(self) -> None:
        self._player.stop()
        self._player.setSource(QUrl())

    # -- signals ----------------------------------------------------------------------------------------
    def _on_status(self, status) -> None:
        if status == QMediaPlayer.MediaStatus.EndOfMedia and self._queue:
            self._play_index(self._index + 1)

    def _on_error(self, _error, message: str) -> None:
        log.warning("Music player error: %s", message)
        if self._queue and len(self._queue) > 1:
            self._play_index(self._index + 1)
