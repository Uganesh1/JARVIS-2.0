"""Centralised, cached, failure-tolerant asset loading (images, GIFs, fonts, sounds).

* Every lookup is pathlib based and independent of the working directory.
* A missing optional asset never raises: it is logged once (with its expected path) and the
  caller receives None so the UI can draw a procedural fallback.
* Pixmaps are cached raw and per-size (HiDPI aware, LRU-limited); GIFs are shared QMovie handles
  with reference counting so animations stop when no visible widget needs them.
"""
from __future__ import annotations

import re
from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, QUrl
from PySide6.QtGui import (QFont, QFontDatabase, QGuiApplication, QIcon, QImage, QImageReader, QMovie,
                           QPixmap)
from PySide6.QtMultimedia import QSoundEffect

from utils.constants import EXPECTED_ASSETS, EXPECTED_FONTS
from utils.content_bounds import FULL, Box, merge_boxes, union_box, zoom_layout
from utils.logger import get_logger
from utils.paths import ASSETS_DIR, FONTS_DIR, USER_FONTS_DIR, asset_path

log = get_logger("assets")
_SCALED_CACHE_LIMIT = 96
_ROLE_FAMILY = {"title": "orbitron", "ui": "rajdhani", "body": "exo"}
_FALLBACK_FAMILY = "Segoe UI"


def _argb(v: int) -> tuple[int, int, int, int]:
    return (v >> 24) & 255, (v >> 16) & 255, (v >> 8) & 255, v & 255


class MovieHandle:
    """Shared QMovie with start/stop reference counting."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.movie = QMovie(str(path))
        self.movie.setCacheMode(QMovie.CacheNone)       # CacheAll can eat hundreds of MB
        reader = QImageReader(str(path))
        self.native = reader.size()
        if not self.native.isValid() or self.native.isEmpty():
            self.movie.jumpToFrame(0)
            self.native = self.movie.currentImage().size()
        self.valid = self.movie.isValid() and self.native.isValid() and not self.native.isEmpty()
        self._physical = QSize()
        self._users = 0

    def fit(self, bounds: QSize, dpr: float = 1.0) -> QSize:
        """Scale the movie to fit inside `bounds` (aspect preserved). Returns the logical size."""
        if not self.valid or bounds.isEmpty():
            return QSize()
        logical = self.native.scaled(bounds, Qt.KeepAspectRatio)
        physical = QSize(max(1, round(logical.width() * dpr)), max(1, round(logical.height() * dpr)))
        if physical != self._physical:
            self._physical = physical
            self.movie.setScaledSize(physical)
        return logical

    def fit_zoom(self, bounds: QSize, dpr: float, box: Box) -> QSize:
        """Like fit(), but sizes the canvas so that the content `box` (normalised) fills `bounds`.
        Returns the logical canvas size; the caller positions it using `box`."""
        if not self.valid or bounds.isEmpty():
            return QSize()
        w, h = zoom_layout((self.native.width(), self.native.height()), box,
                           (bounds.width(), bounds.height()))
        logical = QSize(max(1, round(w)), max(1, round(h)))
        physical = QSize(max(1, round(logical.width() * dpr)), max(1, round(logical.height() * dpr)))
        if physical != self._physical:
            self._physical = physical
            self.movie.setScaledSize(physical)
        return logical

    def pixmap(self) -> QPixmap:
        return self.movie.currentPixmap()

    def acquire(self) -> None:
        self._users += 1
        if self.valid:
            if self.movie.state() == QMovie.Paused:
                self.movie.setPaused(False)
            elif self.movie.state() == QMovie.NotRunning:
                self.movie.start()

    def release(self) -> None:
        self._users = max(0, self._users - 1)
        if self._users == 0 and self.valid:
            self.movie.setPaused(True)

    def stop(self) -> None:
        self._users = 0
        if self.valid:
            self.movie.stop()


class AssetManager(QObject):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        screen = QGuiApplication.primaryScreen()
        self.dpr = float(screen.devicePixelRatio()) if screen else 1.0
        self._raw: dict[str, QPixmap | None] = {}
        self._scaled: OrderedDict[tuple, QPixmap] = OrderedDict()
        self._movies: dict[str, MovieHandle | None] = {}
        self._sounds: dict[str, QSoundEffect | None] = {}
        self._missing: set[str] = set()
        self._boxes: dict[tuple, Box | None] = {}
        self.families: dict[str, str] = {}

    # -- paths / auditing -----------------------------------------------------------------------
    def path(self, rel: str) -> Path:
        return asset_path(rel)

    def exists(self, rel: str) -> bool:
        return self.path(rel).is_file()

    def _note_missing(self, rel: str) -> None:
        if rel not in self._missing:
            self._missing.add(rel)
            log.debug("Optional asset not provided: %s (expected at %s)", rel, self.path(rel))

    def audit(self) -> tuple[int, list[str]]:
        missing = [rel for rel in EXPECTED_ASSETS if not self.exists(rel)]
        for rel in missing:
            self._note_missing(rel)
        found = len(EXPECTED_ASSETS) - len(missing)
        log.info("Asset audit: %d/%d present in %s", found, len(EXPECTED_ASSETS), ASSETS_DIR)
        return found, missing

    # -- images ----------------------------------------------------------------------------------
    def _load_raw(self, rel: str) -> QPixmap | None:
        if rel in self._raw:
            return self._raw[rel]
        path = self.path(rel)
        pixmap: QPixmap | None = None
        if not path.is_file():
            self._note_missing(rel)
        else:
            if path.suffix.lower() == ".svg":
                pm = QIcon(str(path)).pixmap(QSize(512, 512))
            else:
                pm = QPixmap(str(path))
            if pm.isNull():
                log.warning("Could not decode image: %s", path)
            else:
                pixmap = pm
        self._raw[rel] = pixmap
        return pixmap

    def pixmap(self, rel: str, size: QSize | None = None,
               aspect: Qt.AspectRatioMode = Qt.KeepAspectRatio) -> QPixmap | None:
        """Cached image, optionally fitted to `size` (logical px). None if missing."""
        raw = self._load_raw(rel)
        if raw is None or size is None:
            return raw
        if size.isEmpty():
            return None
        key = (rel, size.width(), size.height(), int(aspect.value if hasattr(aspect, "value") else aspect))
        cached = self._scaled.get(key)
        if cached is not None:
            self._scaled.move_to_end(key)
            return cached
        target = QSize(round(size.width() * self.dpr), round(size.height() * self.dpr))
        scaled = raw.scaled(target, aspect, Qt.SmoothTransformation)
        scaled.setDevicePixelRatio(self.dpr)
        self._scaled[key] = scaled
        if len(self._scaled) > _SCALED_CACHE_LIMIT:
            self._scaled.popitem(last=False)
        return scaled

    def cover(self, rel: str, size: QSize) -> QPixmap | None:
        """Image scaled to fill `size` completely (aspect kept, centre-cropped). Cached."""
        raw = self._load_raw(rel)
        if raw is None or size.isEmpty():
            return None
        key = (rel, size.width(), size.height(), "cover")
        cached = self._scaled.get(key)
        if cached is not None:
            self._scaled.move_to_end(key)
            return cached
        target = QSize(round(size.width() * self.dpr), round(size.height() * self.dpr))
        scaled = raw.scaled(target, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        x, y = (scaled.width() - target.width()) // 2, (scaled.height() - target.height()) // 2
        result = scaled.copy(x, y, target.width(), target.height())
        result.setDevicePixelRatio(self.dpr)
        self._scaled[key] = result
        if len(self._scaled) > _SCALED_CACHE_LIMIT:
            self._scaled.popitem(last=False)
        return result

    def set_suspended(self, suspended: bool) -> None:
        """Pause every GIF (window minimised) / resume the ones still in use."""
        for handle in self._movies.values():
            if handle is not None and handle.valid:
                if suspended:
                    handle.movie.setPaused(True)
                elif handle._users > 0:
                    handle.movie.setPaused(False)

    @staticmethod
    def logical_size(pm: QPixmap) -> QSize:
        ratio = pm.devicePixelRatio() or 1.0
        return QSize(round(pm.width() / ratio), round(pm.height() / ratio))

    # -- GIF animations --------------------------------------------------------------------------
    def movie(self, rel: str) -> MovieHandle | None:
        if rel in self._movies:
            return self._movies[rel]
        handle: MovieHandle | None = None
        path = self.path(rel)
        if not path.is_file():
            self._note_missing(rel)
        else:
            candidate = MovieHandle(path)
            if candidate.valid:
                handle = candidate
            else:
                log.warning("Could not decode animation: %s", path)
        self._movies[rel] = handle
        return handle

    # -- artwork bounds -----------------------------------------------------------------------------
    def content_box(self, *rels: str) -> Box:
        """Normalised box (x, y, w, h) of the real artwork inside the canvas of one or more GIF/PNG
        files (union over all of them, sampled frames). FULL when a file is missing or has no padding."""
        key = tuple(rels)
        cached = self._boxes.get(key)
        if cached is not None:
            return cached
        boxes = []
        for rel in rels:
            single = self._boxes.get((rel,))
            if single is None:
                single = self._detect_box(rel)
                self._boxes[(rel,)] = single
            if single is not None:
                boxes.append(single)
        result = merge_boxes(boxes) if boxes else FULL
        self._boxes[key] = result
        return result

    def _detect_box(self, rel: str) -> Box | None:
        path = self.path(rel)
        if not path.is_file():
            return None
        try:
            reader = QImageReader(str(path))
            count = reader.imageCount()
            if count <= 0:
                count = 1
            step = max(1, count // 12)
            frames = []
            for i in range(0, count, step):
                if count > 1 and not reader.jumpToImage(i):
                    break
                img = reader.read()
                if img.isNull():
                    continue
                img = img.convertToFormat(QImage.Format_ARGB32)
                longest = max(img.width(), img.height())
                if longest > 128:
                    img = img.scaled(max(1, img.width() * 128 // longest), max(1, img.height() * 128 // longest),
                                     Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                frames.append((img.width(), img.height(),
                               lambda x, y, im=img: _argb(im.pixel(x, y))))
            box = union_box(frames) if frames else None
            log.info("Artwork box %s: %s (from %d frame(s))", rel, tuple(round(v, 3) for v in box) if box else None,
                     len(frames))
            return box
        except Exception:  # noqa: BLE001 - never let artwork analysis break the UI
            log.exception("Could not analyse artwork bounds of %s", rel)
            return None

    def stop_all_movies(self) -> None:
        for handle in self._movies.values():
            if handle is not None:
                handle.stop()

    # -- fonts -------------------------------------------------------------------------------------
    def load_fonts(self) -> dict[str, str]:
        """Register fonts. A file's role comes from its file name (Orbitron = titles, Rajdhani = UI,
        Exo = body text), so a replacement font keeps working whatever family name it carries."""
        self.families = {}
        seen: set[str] = set()
        files: list[Path] = []
        for folder in dict.fromkeys((USER_FONTS_DIR, FONTS_DIR)):           # user's fonts first
            for path in sorted(folder.glob("*.ttf")) + sorted(folder.glob("*.otf")):
                if path.name not in seen:
                    seen.add(path.name)
                    files.append(path)
        for name in EXPECTED_FONTS:
            if name not in seen:
                log.debug("Optional font not provided: %s - using %s", name, _FALLBACK_FAMILY)
        for path in files:
            font_id = QFontDatabase.addApplicationFont(str(path))
            if font_id < 0:
                log.warning("Could not register font %s", path.name)
                continue
            families = QFontDatabase.applicationFontFamilies(font_id)
            if not families:
                continue
            base = re.sub(r"\s+(Medium|Bold|Regular|SemiBold|Light|Black)$", "", families[0])
            for role, prefix in _ROLE_FAMILY.items():
                if path.name.lower().startswith(prefix) or base.lower().startswith(prefix):
                    self.families.setdefault(role, base)
        log.info("Fonts loaded: %s", self.families or "none (using system fonts)")
        return self.families

    def invalidate(self, rel: str) -> None:
        """Forget everything cached for one asset after the user replaced or removed it."""
        self._raw.pop(rel, None)
        for key in [k for k in self._scaled if k[0] == rel]:
            self._scaled.pop(key, None)
        self._missing.discard(rel)
        for key in [k for k in self._boxes if rel in k]:
            self._boxes.pop(key, None)
        handle = self._movies.pop(rel, None)          # widgets showing it keep the old one until they re-show
        if handle is not None and handle._users == 0:
            handle.stop()
        if rel.startswith("sounds/"):
            effect = self._sounds.pop(rel[len("sounds/"):].rsplit(".", 1)[0], None)
            if effect is not None:
                effect.stop()

    def font(self, role: str, px: float, bold: bool = False) -> QFont:
        font = QFont(self.families.get(role, _FALLBACK_FAMILY))
        font.setPixelSize(max(6, round(px)))
        if role == "title":
            font.setWeight(QFont.Bold)
        else:
            font.setWeight(QFont.Bold if bold else QFont.Medium)
        font.setStyleStrategy(QFont.PreferAntialias)
        return font

    # -- sounds ------------------------------------------------------------------------------------
    def sound(self, name: str) -> QSoundEffect | None:
        if name in self._sounds:
            return self._sounds[name]
        rel = f"sounds/{name}.wav"
        effect: QSoundEffect | None = None
        if not self.exists(rel):
            self._note_missing(rel)
        else:
            effect = QSoundEffect(self)
            effect.setSource(QUrl.fromLocalFile(str(self.path(rel))))
        self._sounds[name] = effect
        return effect

    # -- lifecycle ---------------------------------------------------------------------------------
    def shutdown(self) -> None:
        self.stop_all_movies()
        for effect in self._sounds.values():
            if effect is not None:
                effect.stop()
        self._scaled.clear()
