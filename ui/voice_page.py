"""Voice page: big mic, live waveform, recognised text, assistant reply, conversation history."""
from __future__ import annotations

import html
from datetime import datetime

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QTextBrowser, QWidget

from core.assistant_state import AssistantState as S, STATE_INFO
from integrations import voice_recognition as vr
from ui.widgets.hud import HudPanel
from ui.widgets.voice_panel import GlyphButton
from ui.widgets.voice_visualizer import MicButton, VoiceVisualizer
from integrations.application_launcher import normalize_url


class VoicePage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.controller = ctx.controller
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(14)

        # ---- left: controls ------------------------------------------------------------------------
        left = HudPanel(ctx, "VOICE ASSISTANT", icon="icons/mic.png", frame_asset="panels/left_panel.png")
        self.mic = MicButton(ctx)
        self.mic.set_side(130)
        self.mic.clicked.connect(self._mic)
        left.body.addStretch(1)
        left.body.addWidget(self.mic, 0, Qt.AlignHCenter)
        self.state_label = QLabel(STATE_INFO[S.IDLE][0])
        self.state_label.setProperty("role", "voice-status")
        self.state_label.setAlignment(Qt.AlignCenter)
        self.state_label.setWordWrap(True)
        left.body.addWidget(self.state_label)
        self.viz = VoiceVisualizer(ctx)
        self.viz.setMinimumHeight(70)
        left.body.addWidget(self.viz, 1)
        self.recognised = QLabel("")
        self.recognised.setProperty("role", "recognised")
        self.recognised.setWordWrap(True)
        self.recognised.setAlignment(Qt.AlignCenter)
        rec_title = QLabel("RECOGNISED")
        rec_title.setProperty("role", "caption")
        left.body.addWidget(rec_title, 0, Qt.AlignHCenter)
        left.body.addWidget(self.recognised)
        self.availability = QLabel("")
        self.availability.setProperty("role", "caption")
        self.availability.setWordWrap(True)
        self.availability.setAlignment(Qt.AlignCenter)
        left.body.addWidget(self.availability)
        left.body.addStretch(1)
        root.addWidget(left, 4)

        # ---- right: conversation ---------------------------------------------------------------------
        right = HudPanel(ctx, "CONVERSATION", glyph="chat", frame_asset="panels/right_panel.png")
        self.history = QTextBrowser()
        self.history.setOpenLinks(False)
        self.history.setOpenExternalLinks(False)
        self.history.anchorClicked.connect(self._open_link)
        right.body.addWidget(self.history, 1)
        self.sources = QLabel("")
        self.sources.setProperty("role", "caption")
        self.sources.setWordWrap(True)
        self.sources.setTextFormat(Qt.RichText)
        self.sources.setOpenExternalLinks(False)
        self.sources.linkActivated.connect(self._open_link_str)
        right.body.addWidget(self.sources)

        row = QHBoxLayout()
        self.field = QLineEdit()
        self.field.setPlaceholderText("Type a message to JARVIS…")
        self.field.setMaxLength(400)
        self.field.returnPressed.connect(self._send)
        self.send = GlyphButton(ctx, "send", "Send")
        self.send.setFixedSize(42, 42)
        self.send.clicked.connect(self._send)
        clear = QPushButton("Clear")
        clear.setProperty("variant", "ghost")
        clear.clicked.connect(self._clear)
        row.addWidget(self.field, 1)
        row.addWidget(self.send)
        row.addWidget(clear)
        right.body.addLayout(row)
        root.addWidget(right, 7)

        c = self.controller
        c.conversation.connect(self._on_message)
        c.transcript.connect(lambda t: self.recognised.setText(f"“{t}”"))
        c.state.changed.connect(self._on_state)
        c.sources.connect(self._on_sources)
        c.features_changed.connect(self._refresh_availability)
        self._refresh_availability()
        self._append("assistant", "Hello! Tap the microphone and speak, or type below. I understand "
                                  "English, தமிழ் and Tanglish.")

    # -- helpers ---------------------------------------------------------------------------------------------
    def _refresh_availability(self) -> None:
        ok, reason = vr.voice_available()
        self.availability.setText("" if ok else f"Microphone unavailable: {reason}")

    def _mic(self) -> None:
        if self.controller.state.state == S.SPEAKING:
            self.controller.stop_speaking()
        self.controller.toggle_listening()

    def _send(self) -> None:
        text = self.field.text().strip()
        if text:
            self.field.clear()
            self.controller.submit_text(text, source="text")

    def _clear(self) -> None:
        self.history.clear()
        self.sources.clear()
        self.recognised.clear()
        self.controller.clear_history()

    def _on_state(self, _old, new, detail: str) -> None:
        self.state_label.setText(detail or STATE_INFO[new][0])
        self.state_label.setProperty("tone", STATE_INFO[new][1])
        self.state_label.style().unpolish(self.state_label)
        self.state_label.style().polish(self.state_label)
        self.send.setEnabled(not self.controller.state.busy)

    def _on_message(self, role: str, text: str) -> None:
        self._append(role, text)
        if role == "user":
            self.sources.clear()

    def _append(self, role: str, text: str) -> None:
        theme = self.ctx.theme
        stamp = datetime.now().strftime("%H:%M")
        who, colour = {"user": ("You", theme.hex("light")), "assistant": ("JARVIS", theme.hex("accent")),
                       "error": ("JARVIS", theme.hex("red"))}.get(role, ("JARVIS", theme.hex("accent")))
        body = html.escape(text).replace("\n", "<br>")
        self.history.append(
            f'<p style="margin:6px 0;"><span style="color:{colour};font-weight:bold;">{who}</span> '
            f'<span style="color:{theme.hex("dim")};font-size:11px;">{stamp}</span><br>'
            f'<span style="color:{theme.hex("text") if role != "error" else theme.hex("red")};">{body}</span></p>')
        self.history.verticalScrollBar().setValue(self.history.verticalScrollBar().maximum())

    def _on_sources(self, items: list) -> None:
        parts = []
        for title, url in items:
            if normalize_url(url):
                parts.append(f'<a href="{html.escape(url, quote=True)}" style="color:{self.ctx.theme.hex("accent")}">'
                             f'{html.escape(title[:48])}</a>')
        self.sources.setText("Sources: " + "  ·  ".join(parts) if parts else "")

    def _open_link(self, url: QUrl) -> None:
        self._open_link_str(url.toString())

    def _open_link_str(self, url: str) -> None:
        safe = normalize_url(url)
        if safe:
            QDesktopServices.openUrl(QUrl(safe))
