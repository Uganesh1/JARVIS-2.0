"""Settings page: every control persists immediately through Config (QSettings)."""
from __future__ import annotations

import os

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QMessageBox, QPushButton, QScrollArea, QSlider, QVBoxLayout, QWidget)

from core.workers import FuncWorker
from integrations.application_launcher import BROWSER_CHOICES
from integrations.voice_recognition import list_input_devices
from ui.widgets.hud import HudPanel
from utils import startup
from utils.envfile import load_env, mask_key, remove_env_value, save_env_value
from utils.paths import ENV_FILE, USER_DATA_DIR

EN_VOICES = ["en-IN-NeerjaNeural", "en-IN-PrabhatNeural", "en-US-AriaNeural", "en-US-GuyNeural",
             "en-GB-SoniaNeural"]
TA_VOICES = ["ta-IN-PallaviNeural", "ta-IN-ValluvarNeural"]


class SettingsPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.cfg = ctx.config
        self._test_job = 0
        self._test_worker = None
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.viewport().setAutoFillBackground(False)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 10, 14, 10)
        outer.addWidget(scroll)
        inner = QWidget()
        inner.setAutoFillBackground(False)
        scroll.setWidget(inner)
        cols = QHBoxLayout(inner)
        cols.setSpacing(14)
        left, right = QVBoxLayout(), QVBoxLayout()
        cols.addLayout(left, 1)
        cols.addLayout(right, 1)

        left.addWidget(self._appearance())
        left.addWidget(self._sound())
        left.addWidget(self._startup())
        left.addWidget(self._personal())
        left.addStretch(1)
        right.addWidget(self._voice_input())
        right.addWidget(self._voice_output())
        right.addWidget(self._ai())
        right.addStretch(1)

    # -- building blocks -------------------------------------------------------------------------------------
    def _panel(self, title: str, glyph: str) -> tuple[HudPanel, QFormLayout]:
        panel = HudPanel(self.ctx, title, glyph=glyph, frame_asset="panels/left_panel.png")
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft)
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        panel.body.addLayout(form)
        return panel, form

    def _combo(self, key: str, items: list[tuple[str, str]], on_change=None) -> QComboBox:
        box = QComboBox()
        for label, value in items:
            box.addItem(label, value)
        current = self.cfg.get_str(key)
        index = max(0, box.findData(current))
        box.setCurrentIndex(index)

        def changed(_i: int) -> None:
            self.cfg.set(key, box.currentData())
            if on_change:
                on_change(box.currentData())
        box.currentIndexChanged.connect(changed)
        return box

    def _check(self, key: str, text: str, on_change=None) -> QCheckBox:
        check = QCheckBox(text)
        check.setChecked(self.cfg.get_bool(key))

        def toggled(state: bool) -> None:
            self.cfg.set(key, bool(state))
            if on_change:
                on_change(bool(state))
        check.toggled.connect(toggled)
        return check

    def _slider(self, key: str, lo: int, hi: int, suffix: str = "", scale: float = 1.0) -> QWidget:
        wrap = QWidget()
        lay = QHBoxLayout(wrap)
        lay.setContentsMargins(0, 0, 0, 0)
        slider = QSlider(Qt.Horizontal)
        slider.setRange(lo, hi)
        value = self.cfg.get(key)
        slider.setValue(round(float(value) / scale) if scale != 1.0 else int(value))
        label = QLabel()
        label.setMinimumWidth(52)
        label.setProperty("role", "caption")

        def update(v: int) -> None:
            real = v * scale if scale != 1.0 else v
            label.setText(f"{real:.1f}{suffix}" if scale != 1.0 else f"{v}{suffix}")
            self.cfg.set(key, real)
        slider.valueChanged.connect(update)
        update(slider.value())
        lay.addWidget(slider, 1)
        lay.addWidget(label)
        return wrap

    def _line(self, key: str, placeholder: str = "") -> QLineEdit:
        edit = QLineEdit(self.cfg.get_str(key))
        edit.setPlaceholderText(placeholder)
        edit.editingFinished.connect(lambda: self.cfg.set(key, edit.text().strip()))
        return edit

    def _folder(self, key: str) -> QWidget:
        wrap = QWidget()
        lay = QHBoxLayout(wrap)
        lay.setContentsMargins(0, 0, 0, 0)
        edit = QLineEdit(self.cfg.get_str(key))
        edit.setReadOnly(True)
        btn = QPushButton("Browse…")
        btn.setProperty("variant", "ghost")

        def browse() -> None:
            path = QFileDialog.getExistingDirectory(self, "Choose folder", edit.text() or os.path.expanduser("~"))
            if path:
                edit.setText(path)
                self.cfg.set(key, path)
        btn.clicked.connect(browse)
        lay.addWidget(edit, 1)
        lay.addWidget(btn)
        return wrap

    # -- sections --------------------------------------------------------------------------------------------------
    def _appearance(self) -> QWidget:
        panel, form = self._panel("APPEARANCE", "monitor")
        form.addRow("Theme", self._combo("ui/theme", [(n, n) for n in self.ctx.theme.names],
                                         self.ctx.theme.set_theme))
        form.addRow("Animation intensity", self._combo(
            "ui/animation", [("Low (20 FPS, fewest layers)", "Low"), ("Medium (30 FPS)", "Medium"),
                             ("High (60 FPS, all effects)", "High")]))
        form.addRow("Globe size", self._slider("ui/globe_size", 70, 160, "%"))
        form.addRow("Robot size", self._slider("ui/robot_size", 70, 160, "%"))
        form.addRow("", self._check("ui/frame_images", "Use panel frame artwork from assets/panels"))
        hint = QLabel("Tip: Low or Medium is recommended on integrated graphics.")
        hint.setProperty("role", "caption")
        form.addRow("", hint)
        return panel

    def _sound(self) -> QWidget:
        panel, form = self._panel("SOUND EFFECTS", "stats")
        form.addRow("", self._check("sound/enabled", "Enable sound effects"))
        form.addRow("Volume", self._slider("sound/volume", 0, 100, "%"))
        return panel

    def _startup(self) -> QWidget:
        panel, form = self._panel("STARTUP", "power")
        form.addRow("", self._check("startup/maximized", "Start maximised"))
        form.addRow("", self._check("startup/greeting", "Speak a greeting when JARVIS starts"))
        auto = QCheckBox("Start JARVIS when I sign in to Windows")
        auto.setChecked(startup.is_enabled())
        auto.setEnabled(startup.supported())
        auto.toggled.connect(self._toggle_autostart)
        form.addRow("", auto)
        return panel

    def _toggle_autostart(self, enabled: bool) -> None:
        if startup.set_enabled(enabled):
            self.cfg.set("startup/windows", enabled)
        else:
            self.ctx.events.toast("error", "Startup", "Could not change the Windows startup entry.")

    def _personal(self) -> QWidget:
        panel, form = self._panel("ASSISTANT PREFERENCES", "chat")
        form.addRow("Your name", self._line("user/name", "Name JARVIS greets you with"))
        form.addRow("City (weather)", self._line("user/city", "e.g. Sivakasi"))
        form.addRow("Default browser", self._combo("browser/default", [(b, b) for b in BROWSER_CHOICES]))
        form.addRow("Music folder", self._folder("paths/music"))
        form.addRow("Quick-action folder", self._folder("paths/folder"))
        return panel

    def _voice_input(self) -> QWidget:
        panel, form = self._panel("VOICE INPUT", "chat")
        form.addRow("Language", self._combo("voice/language", [
            ("English (India)", "en-IN"), ("Tamil (தமிழ்)", "ta-IN"), ("Auto: English + Tamil + Tanglish", "auto")]))
        form.addRow("Recogniser", self._combo("voice/engine", [
            ("Automatic", "auto"), ("Google speech only", "google"), ("Gemini only", "gemini")]))
        self.mic_combo = QComboBox()
        refresh = QPushButton("Refresh")
        refresh.setProperty("variant", "ghost")
        refresh.clicked.connect(self._load_mics)
        row = QHBoxLayout()
        row.addWidget(self.mic_combo, 1)
        row.addWidget(refresh)
        form.addRow("Microphone", row)
        self._load_mics()
        self.mic_combo.currentIndexChanged.connect(lambda _i: self.cfg.set("voice/device", self.mic_combo.currentData() or ""))
        form.addRow("Stop after silence", self._slider("voice/silence_s", 6, 30, " s", 0.1))
        form.addRow("Max listening time", self._slider("voice/max_s", 5, 30, " s"))
        return panel

    def _load_mics(self) -> None:
        self.mic_combo.blockSignals(True)
        self.mic_combo.clear()
        self.mic_combo.addItem("System default", "")
        for name in list_input_devices():
            self.mic_combo.addItem(name, name)
        index = max(0, self.mic_combo.findData(self.cfg.get_str("voice/device")))
        self.mic_combo.setCurrentIndex(index)
        self.mic_combo.blockSignals(False)

    def _voice_output(self) -> QWidget:
        panel, form = self._panel("VOICE OUTPUT", "chat")
        form.addRow("", self._check("tts/enabled", "Speak replies aloud"))
        form.addRow("Engine", self._combo("tts/provider", [
            ("Automatic", "auto"), ("Edge neural voices (online)", "edge"), ("Windows voices (offline)", "pyttsx3")]))
        form.addRow("English voice", self._combo("tts/voice_en", [(v, v) for v in EN_VOICES]))
        form.addRow("Tamil voice", self._combo("tts/voice_ta", [(v, v) for v in TA_VOICES]))
        form.addRow("Speech rate", self._slider("tts/rate", 60, 160, "%"))
        test = QPushButton("Test voice")
        test.clicked.connect(lambda: self.ctx.speech.speak("Hello! This is how I sound."))
        form.addRow("", test)
        return panel

    def _ai(self) -> QWidget:
        panel, form = self._panel("AI PROVIDERS", "tools")
        form.addRow("Preferred provider", self._combo("ai/provider", [
            ("Automatic (Gemini, then Grok)", "auto"), ("Gemini only", "gemini"), ("Grok only", "grok")],
            lambda _v: self.ctx.controller.refresh_features()))
        self._key_edits: dict[str, QLineEdit] = {}
        form.addRow("Gemini API key", self._key_row(
            "GEMINI_API_KEY", "https://aistudio.google.com/apikey"))
        form.addRow("Grok / Groq API key", self._key_row(
            "GROK_API_KEY", "https://console.x.ai"))
        key_buttons = QHBoxLayout()
        save_btn = QPushButton("Save keys")
        save_btn.setProperty("variant", "primary")
        save_btn.clicked.connect(self._save_keys)
        remove_btn = QPushButton("Remove saved keys")
        remove_btn.setProperty("variant", "ghost")
        remove_btn.clicked.connect(self._remove_keys)
        key_buttons.addWidget(save_btn)
        key_buttons.addWidget(remove_btn)
        key_buttons.addStretch(1)
        form.addRow("", key_buttons)
        form.addRow("Gemini model", self._line("ai/gemini_model", "blank = gemini-flash-latest"))
        form.addRow("Grok / Groq model", self._line("ai/grok_model", "blank = auto-detect"))
        self.ai_status = QLabel("")
        self.ai_status.setProperty("role", "caption")
        self.ai_status.setWordWrap(True)
        form.addRow("Status", self.ai_status)
        buttons = QHBoxLayout()
        self.test_btn = QPushButton("Test connection")
        self.test_btn.clicked.connect(self._test_ai)
        reload_btn = QPushButton("Reload keys file")
        reload_btn.setProperty("variant", "ghost")
        reload_btn.clicked.connect(self._reload_env)
        folder_btn = QPushButton("Open data folder")
        folder_btn.setProperty("variant", "ghost")
        folder_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(USER_DATA_DIR))))
        for b in (self.test_btn, reload_btn, folder_btn):
            buttons.addWidget(b)
        buttons.addStretch(1)
        form.addRow("", buttons)
        note = QLabel("Keys are stored only in a private file on this computer (never in the app files, "
                      "settings or logs). Paste a key, press Save keys, then Test connection.")
        note.setProperty("role", "caption")
        note.setWordWrap(True)
        form.addRow("", note)
        self._show_status()
        return panel

    # -- API keys ------------------------------------------------------------------------------------------
    def _key_hint(self, env_name: str) -> str:
        value = os.environ.get(env_name, "")
        return f"Key {mask_key(value)}. Paste a new key to replace it" if value else "Paste your free key here"

    def _key_row(self, env_name: str, url: str) -> QWidget:
        wrap = QWidget()
        lay = QHBoxLayout(wrap)
        lay.setContentsMargins(0, 0, 0, 0)
        edit = QLineEdit()
        edit.setEchoMode(QLineEdit.Password)
        edit.setPlaceholderText(self._key_hint(env_name))
        edit.setAccessibleName(env_name)
        edit.setClearButtonEnabled(True)
        edit.returnPressed.connect(self._save_keys)
        show = QPushButton("Show")
        show.setProperty("variant", "ghost")
        show.setCheckable(True)
        show.toggled.connect(lambda on, e=edit, b=show: (e.setEchoMode(
            QLineEdit.Normal if on else QLineEdit.Password), b.setText("Hide" if on else "Show")))
        get = QPushButton("Get free key")
        get.setProperty("variant", "ghost")
        get.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(url)))
        lay.addWidget(edit, 1)
        lay.addWidget(show)
        lay.addWidget(get)
        self._key_edits[env_name] = edit
        return wrap

    def _refresh_key_hints(self) -> None:
        for env_name, edit in self._key_edits.items():
            edit.clear()
            edit.setPlaceholderText(self._key_hint(env_name))

    def _save_keys(self) -> None:
        pending = {name: e.text().strip() for name, e in self._key_edits.items() if e.text().strip()}
        if not pending:
            self.ctx.events.toast("warning", "API keys", "Paste a key first, then press Save keys.")
            return
        saved = []
        for name, value in pending.items():
            if len(value) < 20 or any(ch.isspace() for ch in value):
                self.ctx.events.toast("error", "API keys", f"That {name.split('_')[0].title()} key doesn't look "
                                      "right (too short or contains spaces). Copy the whole key.")
                return
            try:
                save_env_value(name, value)
            except (ValueError, OSError) as exc:
                self.ctx.events.toast("error", "Could not save key", str(exc)[:120])
                return
            saved.append(name.split("_")[0].title())
            if name == "GEMINI_API_KEY" and not value.startswith("AIza"):
                self.ctx.events.toast("warning", "Gemini key", "Gemini keys usually start with “AIza”. "
                                      "Use Test connection to check it.")
        self.ctx.ai.reload_keys()
        self.ctx.controller.refresh_features()
        self._refresh_key_hints()
        self._show_status()
        self.ctx.events.log_activity("info", "API key saved: " + ", ".join(saved))
        self.ctx.events.toast("success", "API key saved", "Testing the connection…")
        self._test_ai()

    def _remove_keys(self) -> None:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle("Remove API keys")
        box.setText("Remove the saved Gemini and Grok keys from this computer?")
        box.setInformativeText("JARVIS will still open apps and control your PC, but it can't chat until you "
                               "add a key again.")
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        box.setDefaultButton(QMessageBox.No)
        if box.exec() != QMessageBox.Yes:
            return
        try:
            for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GROK_API_KEY", "XAI_API_KEY", "GROQ_API_KEY"):
                remove_env_value(name)
        except (ValueError, OSError) as exc:
            self.ctx.events.toast("error", "Could not remove keys", str(exc)[:120])
            return
        self.ctx.ai.reload_keys()
        self.ctx.controller.refresh_features()
        self._refresh_key_hints()
        self._show_status()
        self.ctx.events.log_activity("info", "API keys removed")
        self.ctx.events.toast("info", "API keys", "Saved keys removed.")

    def _show_status(self) -> None:
        lines = []
        for info in self.ctx.ai.provider_status().values():
            lines.append(f"{info['label']}: {'configured' if info['configured'] else 'not configured'}")
        self.ai_status.setText("   |   ".join(lines))

    def _reload_env(self) -> None:
        found = load_env(ENV_FILE, override=True)
        self.ctx.controller.refresh_features()
        self._refresh_key_hints()
        self._show_status()
        self.ctx.events.toast("success" if found else "warning", "Keys file",
                              "Reloaded saved keys" if found else f"No keys file found in {USER_DATA_DIR}")

    def _test_ai(self) -> None:
        if self._test_worker is not None:
            return
        self.test_btn.setEnabled(False)
        self.ai_status.setText("Testing…")
        self._test_job += 1
        worker = FuncWorker(self._test_job, self.ctx.ai.test_connection)
        worker.signals.finished.connect(self._test_done)
        self._test_worker = worker
        self.ctx.pool.start(worker)

    def _test_done(self, _job: int, ok: bool, result: object) -> None:
        self._test_worker = None
        self.test_btn.setEnabled(True)
        if not ok:
            self.ai_status.setText(f"Test failed: {result}")
            return
        self.ai_status.setText("   |   ".join(f"{name}: {'OK' if good else 'FAILED'} - {msg}"
                                              for name, good, msg in result))
