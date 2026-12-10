"""Assets page: every artwork, sound and font JARVIS can use, section by section, with Replace / Remove."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QProcess, QRectF, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QFontDatabase, QIcon, QImage, QImageReader, QMovie, QPainter, \
    QPen, QPixmap
from PySide6.QtMultimedia import QSoundEffect
from PySide6.QtWidgets import (QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget)

from ui.widgets.hud import HudPanel, draw_glyph, tflags
from utils import asset_catalog as cat
from utils.logger import get_logger
from utils.paths import ASSETS_DIR, BACKUP_DIR, USER_ASSETS_DIR, USER_FONTS_DIR, font_path, user_asset_path

log = get_logger("assets-page")
THUMB = QSize(84, 58)


def _is_font(rel: str) -> bool:
    return rel.startswith("fonts/")


class AssetRow(QFrame):
    def __init__(self, page: "AssetsPage", rel: str) -> None:
        super().__init__()
        self.page, self.rel = page, rel
        self.setProperty("role", "asset-row")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(12)
        self.thumb = QLabel()
        self.thumb.setFixedSize(THUMB)
        lay.addWidget(self.thumb)
        text = QVBoxLayout()
        text.setSpacing(1)
        self.title = QLabel(cat.title_of(rel))
        self.title.setProperty("role", "asset-title")
        self.name = QLabel(rel)
        self.name.setProperty("role", "caption")
        self.status = QLabel()
        self.status.setProperty("role", "caption")
        for w in (self.title, self.name, self.status):
            text.addWidget(w)
        lay.addLayout(text, 1)
        self.play_btn = QPushButton("▶ Play")
        self.play_btn.setProperty("variant", "ghost")
        self.play_btn.clicked.connect(lambda: page.play(rel))
        self.replace_btn = QPushButton()
        self.replace_btn.clicked.connect(lambda: page.replace(rel))
        self.remove_btn = QPushButton("Remove")
        self.remove_btn.setProperty("variant", "ghost")
        self.remove_btn.clicked.connect(lambda: page.remove(rel))
        for b in (self.play_btn, self.replace_btn, self.remove_btn):
            lay.addWidget(b)
        self.refresh()

    @property
    def present(self) -> bool:
        return self.page.file_for(self.rel).is_file()

    def refresh(self) -> None:
        page, rel = self.page, self.rel
        present, custom = self.present, page.is_custom(rel)
        if present:
            self.status.setText("Custom file in use" if custom and page.split_dirs else "File provided")
            tone = "ok"
        else:
            self.status.setText("Not provided: built-in graphics in use" if not _is_font(rel)
                                else "Not provided: system font in use")
            tone = "warn"
        self.status.setProperty("tone", tone)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.replace_btn.setText("Replace…" if present else "Add file…")
        self.replace_btn.setProperty("variant", "ghost" if present else "primary")
        self.replace_btn.style().unpolish(self.replace_btn)
        self.replace_btn.style().polish(self.replace_btn)
        self.remove_btn.setVisible(custom)
        self.remove_btn.setText("Reset" if page.split_dirs else "Remove")
        self.play_btn.setVisible(cat.kind_of(rel) == "sound" and present)
        self.thumb.setPixmap(page.thumbnail(rel))


class AssetsPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.split_dirs = USER_ASSETS_DIR != ASSETS_DIR          # installed app: bundled vs user folder
        self.rows: dict[str, AssetRow] = {}
        self.sections: dict[str, tuple[QLabel, list[AssetRow]]] = {}
        self._built = False
        self._fx: QSoundEffect | None = None
        self._font_cache: dict[str, str] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        panel = HudPanel(ctx, "ASSETS  ·  ARTWORK, SOUNDS & FONTS", glyph="grid", frame_asset="panels/left_panel.png")
        root.addWidget(panel)

        top = QHBoxLayout()
        self.summary = QLabel()
        self.summary.setProperty("role", "feature")
        top.addWidget(self.summary, 1)
        self.filter = QComboBox()
        for label, value in (("Show all", "all"), ("Provided only", "have"), ("Not provided only", "missing")):
            self.filter.addItem(label, value)
        self.filter.currentIndexChanged.connect(self._apply_filter)
        top.addWidget(self.filter)
        open_btn = QPushButton("Open assets folder")
        open_btn.setProperty("variant", "ghost")
        open_btn.clicked.connect(lambda: self._open_folder(USER_ASSETS_DIR))
        top.addWidget(open_btn)
        self.reset_btn = QPushButton("Reset all to default")
        self.reset_btn.clicked.connect(self.reset_all)
        top.addWidget(self.reset_btn)
        self.undo_btn = QPushButton("Undo last reset")
        self.undo_btn.setProperty("variant", "ghost")
        self.undo_btn.clicked.connect(self.undo_reset)
        top.addWidget(self.undo_btn)
        back_btn = QPushButton("Open backups")
        back_btn.setProperty("variant", "ghost")
        back_btn.clicked.connect(lambda: self._open_folder(BACKUP_DIR))
        top.addWidget(back_btn)
        panel.body.addLayout(top)

        hint = QLabel("Replace any file any time. The old file is kept in the backups folder. Images and sounds "
                      "update at once; animations, fonts and the background fully update after a restart.")
        hint.setProperty("role", "caption")
        hint.setWordWrap(True)
        panel.body.addWidget(hint)

        self.banner = QFrame()
        self.banner.setProperty("role", "asset-row")
        bl = QHBoxLayout(self.banner)
        bl.setContentsMargins(10, 6, 10, 6)
        msg = QLabel("Changes saved. Restart JARVIS to apply animations, fonts and backgrounds everywhere.")
        msg.setProperty("role", "caption")
        msg.setProperty("tone", "warn")
        msg.setWordWrap(True)
        bl.addWidget(msg, 1)
        restart = QPushButton("Restart now")
        restart.setProperty("variant", "primary")
        restart.clicked.connect(self._restart)
        bl.addWidget(restart)
        self.banner.hide()
        panel.body.addWidget(self.banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.viewport().setAutoFillBackground(False)
        inner = QWidget()
        inner.setAttribute(Qt.WA_TranslucentBackground)
        self.list_lay = QVBoxLayout(inner)
        self.list_lay.setSpacing(6)
        scroll.setWidget(inner)
        panel.body.addWidget(scroll, 1)

    # -- file helpers ---------------------------------------------------------------------------------
    def file_for(self, rel: str) -> Path:
        return font_path(Path(rel).name) if _is_font(rel) else self.ctx.assets.path(rel)

    def user_file_for(self, rel: str) -> Path:
        return USER_FONTS_DIR / Path(rel).name if _is_font(rel) else user_asset_path(rel)

    def is_custom(self, rel: str) -> bool:
        return self.user_file_for(rel).is_file()

    # -- build / refresh ----------------------------------------------------------------------------------
    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if not self._built:
            self._built = True
            self._build()
        else:
            for row in self.rows.values():
                row.refresh()
        self._update_summary()

    def _build(self) -> None:
        for section, rels in cat.catalog().items():
            head = QLabel(cat.SECTION_TITLES.get(section, section.title()).upper())
            head.setProperty("role", "asset-section")
            self.list_lay.addWidget(head)
            rows = []
            for rel in rels:
                row = AssetRow(self, rel)
                self.rows[rel] = row
                self.list_lay.addWidget(row)
                rows.append(row)
            self.sections[section] = (head, rows)
        self.list_lay.addStretch(1)

    def _update_summary(self) -> None:
        self.undo_btn.setVisible(cat.latest_reset(BACKUP_DIR) is not None)
        self.reset_btn.setEnabled(any(self.is_custom(r) for r in self.rows))
        have = sum(1 for r in self.rows.values() if r.present)
        self.summary.setText(f"{have} of {len(self.rows)} files provided · the rest use built-in graphics")
        self._apply_filter()

    def _apply_filter(self) -> None:
        mode = self.filter.currentData()
        for head, rows in self.sections.values():
            shown = 0
            for row in rows:
                ok = mode == "all" or (mode == "have") == row.present
                row.setVisible(ok)
                shown += ok
            head.setVisible(shown > 0)

    def _open_folder(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    # -- thumbnails ------------------------------------------------------------------------------------------------
    def thumbnail(self, rel: str) -> QPixmap:
        theme = self.ctx.theme
        dpr = self.ctx.assets.dpr
        canvas = QPixmap(round(THUMB.width() * dpr), round(THUMB.height() * dpr))
        canvas.setDevicePixelRatio(dpr)
        canvas.fill(Qt.transparent)
        p = QPainter(canvas)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        rect = QRectF(0.5, 0.5, THUMB.width() - 1, THUMB.height() - 1)
        p.setBrush(QColor(4, 12, 28, 235))
        p.setPen(QPen(theme.c("accent", 120), 1))
        p.drawRoundedRect(rect, 5, 5)
        path = self.file_for(rel)
        kind = cat.kind_of(rel)
        drawn = False
        try:
            if path.is_file():
                if kind == "font":
                    family = self._font_family(path)
                    if family:
                        f = QFont(family)
                        f.setPixelSize(30)
                        p.setFont(f)
                        p.setPen(theme.c("text"))
                        p.drawText(rect, tflags(Qt.AlignCenter), "Aa")
                        drawn = True
                elif kind == "sound":
                    draw_glyph(p, "stats", QRectF(24, 12, 36, 34), theme.c("accent"), 2.0)
                    drawn = True
                else:
                    pm = self._load_preview(path, kind)
                    if pm is not None and not pm.isNull():
                        pm = pm.scaled(QSize(THUMB.width() - 8, THUMB.height() - 8), Qt.KeepAspectRatio,
                                       Qt.SmoothTransformation)
                        p.drawPixmap(QPointF((THUMB.width() - pm.width() / pm.devicePixelRatio()) / 2,
                                             (THUMB.height() - pm.height() / pm.devicePixelRatio()) / 2), pm)
                        drawn = True
        except Exception:  # noqa: BLE001 - a bad file must never break the page
            log.exception("Could not draw preview for %s", path)
        if not drawn:
            pen = QPen(theme.c("dim"), 1, Qt.DashLine)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(rect.adjusted(4, 4, -4, -4), 4, 4)
            p.setPen(theme.c("dim"))
            p.drawText(rect, tflags(Qt.AlignCenter), "no file" if path.is_file() is False else "?")
        p.end()
        return canvas

    @staticmethod
    def _load_preview(path: Path, kind: str) -> QPixmap | None:
        if kind == "svg":
            return QIcon(str(path)).pixmap(QSize(128, 128))
        reader = QImageReader(str(path))
        size = reader.size()
        if size.isValid() and max(size.width(), size.height()) > 256:
            reader.setScaledSize(size.scaled(256, 256, Qt.KeepAspectRatio))
        image = reader.read()                                     # first frame for GIFs
        return QPixmap.fromImage(image) if not image.isNull() else None

    def _font_family(self, path: Path) -> str:
        key = str(path)
        if key not in self._font_cache:
            font_id = QFontDatabase.addApplicationFont(key)
            families = QFontDatabase.applicationFontFamilies(font_id) if font_id >= 0 else []
            self._font_cache[key] = families[0] if families else ""
        return self._font_cache[key]

    # -- sound preview ---------------------------------------------------------------------------------------
    def play(self, rel: str) -> None:
        path = self.file_for(rel)
        if not path.is_file():
            return
        fx = QSoundEffect(self)
        fx.setSource(QUrl.fromLocalFile(str(path)))
        fx.setVolume(max(0.0, min(1.0, self.ctx.config.get_int("sound/volume") / 100.0)))
        fx.play()
        self._fx = fx                                             # keep alive while it plays

    # -- replace / remove ---------------------------------------------------------------------------------------
    def replace(self, rel: str) -> None:
        start = str(Path.home())
        src, _ = QFileDialog.getOpenFileName(self, f"Choose a file for {rel}", start, cat.dialog_filter(rel))
        if not src:
            return
        try:
            error = self._install(rel, Path(src))
        except Exception as exc:  # noqa: BLE001
            log.exception("Replacing %s failed", rel)
            error = f"Unexpected problem: {exc}"
        if error:
            QMessageBox.warning(self, "Could not use that file", error)
            return
        self._after_change(rel)
        if cat.kind_of(rel) == "sound":
            self.play(rel)

    def _install(self, rel: str, src: Path) -> str | None:
        kind = cat.kind_of(rel)
        if not src.is_file():
            return "That file does not exist."
        if src.suffix.lower() not in cat.accepted_extensions(rel):
            return f"This slot needs a {' / '.join(cat.accepted_extensions(rel))} file."
        if src.stat().st_size > cat.MAX_BYTES:
            return "The file is larger than 60 MB."
        dest = self.user_file_for(rel)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".part")
        try:
            if kind == "image":
                image = QImage(str(src))
                if image.isNull():
                    return "That image could not be read."
                fmt = "JPG" if dest.suffix.lower() in (".jpg", ".jpeg") else "PNG"
                if not image.save(str(tmp), fmt, 92):
                    return "That image could not be converted."
            elif kind == "gif":
                movie = QMovie(str(src))
                if not movie.isValid() or movie.frameCount() < 1:
                    return "That is not a valid GIF."
                shutil.copyfile(src, tmp)
            elif kind == "svg":
                if QIcon(str(src)).pixmap(QSize(64, 64)).isNull():
                    return "That SVG could not be read."
                shutil.copyfile(src, tmp)
            elif kind == "sound":
                problem = cat.check_wav(src)
                if problem:
                    return problem
                shutil.copyfile(src, tmp)
            else:                                                       # font
                font_id = QFontDatabase.addApplicationFont(str(src))
                if font_id < 0:
                    return "That font could not be loaded."
                QFontDatabase.removeApplicationFont(font_id)
                shutil.copyfile(src, tmp)
            cat.move_to_backup(dest, BACKUP_DIR, rel)                    # keep the old file
            os.replace(tmp, dest)
        finally:
            if tmp.exists():
                tmp.unlink(missing_ok=True)
        log.info("Asset replaced: %s <- %s", rel, src.name)
        return None

    def remove(self, rel: str) -> None:
        dest = self.user_file_for(rel)
        if not dest.is_file():
            return
        extra = " The built-in version will be used again." if self.split_dirs else \
            " JARVIS falls back to its built-in graphics."
        if QMessageBox.question(self, "Remove file", f"Remove your file for {rel}?{extra}\n"
                                "A copy is kept in the backups folder.") != QMessageBox.Yes:
            return
        cat.move_to_backup(dest, BACKUP_DIR, rel)
        self._after_change(rel)

    def reset_all(self) -> None:
        count = sum(1 for r in self.rows if self.is_custom(r))
        if not count:
            return
        where = "Your files are replaced by the built-in default graphics, sounds and fonts."
        box = QMessageBox.question(self, "Reset all to default",
                                   f"Reset {count} file(s) to the built-in defaults?\n{where}\n"
                                   "Nothing is deleted: your files are saved in the backups folder and "
                                   "'Undo last reset' brings them back.")
        if box != QMessageBox.Yes:
            return
        folder, moved = cat.reset_all(USER_ASSETS_DIR, USER_FONTS_DIR, BACKUP_DIR)
        log.info("Reset to defaults: %d file(s) moved to %s", moved, folder)
        self._refresh_everything()

    def undo_reset(self) -> None:
        folder = cat.latest_reset(BACKUP_DIR)
        if folder is None:
            return
        restored = cat.restore_reset(folder, USER_ASSETS_DIR, USER_FONTS_DIR)
        if not any(f.is_file() for f in folder.rglob("*")):      # keep it if some files were skipped
            shutil.rmtree(folder, ignore_errors=True)
        log.info("Restored %d file(s) from %s", restored, folder)
        self._refresh_everything()

    def _refresh_everything(self) -> None:
        for rel in self.rows:
            if not _is_font(rel):
                self.ctx.assets.invalidate(rel)
        self._font_cache.clear()
        for row in self.rows.values():
            row.refresh()
        self._update_summary()
        self.banner.show()
        self.ctx.theme.changed.emit()

    def _after_change(self, rel: str) -> None:
        if not _is_font(rel):
            self.ctx.assets.invalidate(rel)
        self._font_cache.pop(str(self.file_for(rel)), None)
        row = self.rows.get(rel)
        if row is not None:
            row.refresh()
        self._update_summary()
        if cat.kind_of(rel) in ("gif", "font") or rel.startswith("backgrounds/"):
            self.banner.show()
        self.ctx.theme.changed.emit()                      # repaint widgets that show stills

    # -- restart ---------------------------------------------------------------------------------------------------
    def _restart(self) -> None:
        args = sys.argv[1:] if getattr(sys, "frozen", False) else list(sys.argv)
        args = [a for a in args if a != "--restarted"] + ["--restarted"]
        if QProcess.startDetached(sys.executable, args):
            QTimer.singleShot(100, self.window().close)
        else:
            QMessageBox.information(self, "Restart", "Please close and reopen JARVIS to apply the changes.")
