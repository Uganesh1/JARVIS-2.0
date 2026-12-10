"""The assistant brain: voice/text -> understand -> validate -> confirm -> execute -> speak.

All blocking work (microphone, speech-to-text, AI requests, TTS synthesis) runs on worker
threads. This class lives on the GUI thread and only reacts to Qt signals, so the UI never
freezes. Every visual state change goes through StateMachine.
"""
from __future__ import annotations

import sys

from PySide6.QtCore import QObject, QTimer, Signal

from core.assistant_state import AssistantState as S, StateMachine
from core.workers import FuncWorker
from integrations import voice_recognition as vr
from integrations.ai_service import AIError, AIResult
from integrations.command_router import ACTION_FEATURE, CONFIRM_ACTIONS, ActionPlan, route
from integrations.desktop_control import ActionResult, DesktopControl
from integrations.speech_service import SpeechService
from utils.i18n import detect_language, time_greeting, tr
from utils.logger import get_logger

log = get_logger("controller")

FEATURES = {
    "voice_recognition": "Voice Recognition", "smart_search": "Smart Search",
    "desktop_control": "Desktop Control", "app_launcher": "Application Launcher",
    "voice_chat": "Voice Chat",
}
_ACTIVITY_KIND = {"app": "app", "search": "search", "music": "executed", "system": "executed",
                  "info": "executed"}
_STATE_SOUND = {S.LISTENING: "listening", S.PROCESSING: "processing", S.SUCCESS: "confirmation",
                S.ERROR: "error"}
_STATE_BUBBLE = {S.LISTENING: "I'm listening.", S.PROCESSING: "Processing your request.",
                 S.THINKING: "Thinking about that...", S.SPEAKING: "", S.SUCCESS:
                 "Task completed successfully.", S.IDLE: "Systems are online."}
_EXEC_DELAY_MS = 380


class AssistantController(QObject):
    transcript = Signal(str)                    # recognised / typed command text
    conversation = Signal(str, str)             # role ("user"|"assistant"|"error"), text
    bubble = Signal(str, str)                   # robot bubble text, mood ("" = follow state)
    mic_level = Signal(float)
    confirmation_requested = Signal(str)        # human description of the pending action
    features_changed = Signal()
    sources = Signal(list)                      # [(title, url)] from web-grounded answers

    def __init__(self, ctx, installed_provider) -> None:
        super().__init__()
        self.ctx = ctx
        self.state = StateMachine(self)
        self.desktop = DesktopControl(ctx.config, ctx.music, installed_provider,
                                      lambda: ctx.monitor.latest)
        self._thread: vr.VoiceListenThread | None = None
        self._job_id = 0
        self._jobs: dict[int, FuncWorker] = {}
        self._history: list[tuple[str, str]] = []
        self._pending: ActionPlan | None = None
        self._last_ok = True
        self._level = 0.0
        self._closing = False
        self._reply_ok = True

        self.state.changed.connect(self._on_state_changed)
        ctx.speech.started.connect(self._on_speech_started)
        ctx.speech.finished.connect(self._on_speech_finished)
        ctx.config.changed.connect(self._on_config_changed)

    # ======================================================================================
    # feature toggles
    # ======================================================================================
    def feature_status(self, name: str) -> tuple[str, str]:
        """('on' | 'off' | 'unavailable', detail). Never claims a feature is active when it isn't."""
        cfg = self.ctx.config
        if name == "voice_recognition":
            ok, reason = vr.voice_available()
            if not ok:
                return "unavailable", reason
        elif name == "smart_search":
            if not self.ctx.ai.gemini_configured():
                return "unavailable", "Needs a Gemini key (Settings)"
        elif name == "desktop_control":
            if sys.platform != "win32":
                return "unavailable", "Windows only"
        elif name == "app_launcher":
            if sys.platform != "win32":
                return "unavailable", "Windows only"
        elif name == "voice_chat":
            ok, reason = SpeechService.available()
            if not ok:
                return "unavailable", reason
        else:
            return "unavailable", "Unknown feature"
        return ("on", "Active") if cfg.get_bool(f"features/{name}") else ("off", "Turned off")

    def set_feature(self, name: str, enabled: bool) -> None:
        self.ctx.config.set(f"features/{name}", bool(enabled))
        log.info("Feature %s %s", name, "enabled" if enabled else "disabled")
        if name == "voice_chat" and not enabled:
            self.ctx.speech.stop()
        if name == "voice_recognition" and not enabled:
            self.stop_listening()
        self.ctx.events.log_activity("info", f"{FEATURES[name]} {'enabled' if enabled else 'disabled'}")
        self.features_changed.emit()

    def _feature_on(self, name: str) -> bool:
        return self.feature_status(name)[0] == "on"

    def _on_config_changed(self, key: str, _value: object) -> None:
        if key.startswith("features/"):
            self.features_changed.emit()

    def refresh_features(self) -> None:
        self.ctx.ai.reload_keys()
        self.features_changed.emit()

    # ======================================================================================
    # startup / shutdown
    # ======================================================================================
    def announce_start(self) -> None:
        ev = self.ctx.events
        ev.log_activity("start", "Assistant started")
        ai = self.ctx.ai
        if ai.any_configured():
            names = [i["label"] for i in ai.provider_status().values() if i["configured"]]
            ev.log_activity("info", "AI ready: " + ", ".join(names))
        else:
            ev.log_activity("error", "No AI key yet: add one in Settings")
            ev.toast("warning", "AI not configured",
                     "Open Settings → AI providers and paste a free Gemini or Grok key to enable chat.")

    def greet(self) -> None:
        name = self.ctx.config.get_str("user/name")
        text = f"{time_greeting()}{' ' + name if name else ''}. Systems are online."
        self.bubble.emit(f"Hello {name}! Welcome back." if name else "Hello! Welcome back.", "wave")
        self.conversation.emit("assistant", text)
        if self.ctx.config.get_bool("startup/greeting") and self._feature_on("voice_chat"):
            self._speak(text, success_after=False)

    def shutdown(self) -> None:
        self._closing = True
        self._pending = None
        self._job_id += 1
        if self._thread is not None:
            self._thread.cancel()
            self._thread.wait(1500)
            self._thread = None
        self.ctx.speech.shutdown()
        self.ctx.music.shutdown()
        self.ctx.pool.waitForDone(2500)
        log.info("Controller shut down")

    # ======================================================================================
    # state-driven side effects
    # ======================================================================================
    def _on_state_changed(self, old, new, detail: str) -> None:
        if self._closing:
            return
        if new != old and new in _STATE_SOUND and not (new == S.SUCCESS and old == S.SPEAKING):
            self.ctx.audio.play(_STATE_SOUND[new])
        duck = new in (S.LISTENING, S.SPEAKING)
        self.ctx.music.duck(duck)
        if new in _STATE_BUBBLE and _STATE_BUBBLE[new] and new != old:
            self.bubble.emit(_STATE_BUBBLE[new], "")
        elif new == S.ERROR:
            self.bubble.emit(detail[:70], "")

    def audio_level(self) -> float:
        """Live 0..1 level: real mic input while listening, TTS envelope while speaking."""
        state = self.state.state
        if state == S.LISTENING:
            return self._level
        if state == S.SPEAKING:
            return self.ctx.speech.current_level()
        return 0.0

    # ======================================================================================
    # voice
    # ======================================================================================
    @property
    def listening(self) -> bool:
        return self.state.state == S.LISTENING

    def toggle_listening(self) -> None:
        if self.listening:
            self.stop_listening()
        else:
            self.start_listening()

    def start_listening(self) -> None:
        if self._thread is not None and self._thread.isRunning():
            return                                       # no simultaneous listening sessions
        if self.state.busy:
            self.ctx.events.toast("info", "Busy", "Still working on your last request.")
            return
        status, reason = self.feature_status("voice_recognition")
        if status != "on":
            self.ctx.events.toast("warning", "Voice recognition", reason)
            self._fail("Voice recognition is unavailable: " + reason, speak=False)
            return
        self.ctx.speech.stop()
        cfg = self.ctx.config
        language = cfg.get_str("voice/language")
        engine = cfg.get_str("voice/engine")
        if engine == "auto" and language == "auto" and self.ctx.ai.gemini_configured():
            engine = "gemini_first"                      # Gemini handles Tanglish best
        thread = vr.VoiceListenThread(
            cfg.get_str("voice/device"), language, engine, cfg.get_float("voice/silence_s"),
            cfg.get_float("voice/max_s"),
            self.ctx.ai.transcribe if self.ctx.ai.gemini_configured() else None, self)
        thread.level.connect(self._on_mic_level)
        thread.recognized.connect(self._on_recognized)
        thread.failed.connect(self._on_voice_failed)
        thread.finished.connect(self._on_thread_finished)
        self._thread = thread
        self._level = 0.0
        self.state.set(S.LISTENING)
        self.ctx.events.log_activity("voice", "Voice recognition activated")
        thread.start()

    def stop_listening(self) -> None:
        if self._thread is not None and self._thread.isRunning():
            self._thread.cancel()

    def _on_mic_level(self, value: float) -> None:
        self._level = value
        self.mic_level.emit(value)

    def _on_thread_finished(self) -> None:
        thread = self._thread
        self._thread = None
        if thread is not None:
            thread.deleteLater()

    def _on_recognized(self, text: str, _lang: str) -> None:
        if self._closing:
            return
        self.state.set(S.PROCESSING, "Recognising speech...")
        self.submit_text(text, source="voice")

    def _on_voice_failed(self, kind: str, message: str) -> None:
        if self._closing:
            return
        if kind == "cancelled":
            self.state.set(S.IDLE)
        elif kind in ("no_speech", "unintelligible"):
            self.state.set(S.IDLE)
            self.ctx.events.toast("info", "Voice", message)
            self.bubble.emit(message, "")
        else:
            self.ctx.events.log_activity("error", message)
            self.ctx.events.toast("error", "Voice error", message)
            self.state.set(S.ERROR, message)

    # ======================================================================================
    # command pipeline
    # ======================================================================================
    def submit_text(self, text: str, source: str = "text") -> None:
        text = " ".join((text or "").split())[:500]
        if not text or self._closing:
            return
        if self.state.busy and source != "voice":
            self.ctx.events.toast("info", "Busy", "Still working on your last request.")
            return
        if self.listening and source != "voice":
            self.stop_listening()
        self.ctx.speech.stop()
        self._pending = None
        self.transcript.emit(text)
        self.conversation.emit("user", text)
        self._remember("user", text)
        self.ctx.events.log_activity("command", f"Command received: {text[:60]}")
        self.state.set(S.PROCESSING, "Understanding your command...", force=True)

        lang = detect_language(text)
        plan = route(text)
        if plan is not None:
            plan.lang = lang
            QTimer.singleShot(120, lambda: self._handle_plan(plan))
            return
        self._ask_ai(text)

    def run_plan(self, plan: ActionPlan, *, speak: bool = False) -> None:
        """Run a UI-originated action (quick-action buttons) with the same state/feedback."""
        if self.state.busy or self._closing:
            self.ctx.events.toast("info", "Busy", "Still working on your last request.")
            return
        plan.source = "ui"
        self.ctx.events.log_activity("command", f"Quick action: {plan.describe()[:60]}")
        self.state.set(S.PROCESSING, "Starting...", force=True)
        QTimer.singleShot(80, lambda: self._handle_plan(plan, speak=speak))

    # -- AI --------------------------------------------------------------------------------------------
    def _ask_ai(self, text: str) -> None:
        if not self.ctx.ai.any_configured():
            self._fail("I can open apps, search and control your PC without AI, but to chat I need "
                       "an API key. Open Settings and paste a free Gemini or Grok key.")
            return
        self.state.set(S.THINKING, "Thinking...")
        self._job_id += 1
        job_id = self._job_id
        history = list(self._history[:-1])
        worker = FuncWorker(job_id, self.ctx.ai.interpret, text, history,
                            self.ctx.config.get_str("user/name"),
                            self._feature_on("smart_search"))
        worker.signals.finished.connect(self._on_ai_done)
        self._jobs[job_id] = worker
        self.ctx.pool.start(worker)

    def _on_ai_done(self, job_id: int, ok: bool, result: object) -> None:
        self._jobs.pop(job_id, None)
        if self._closing or job_id != self._job_id:
            return
        if not ok:
            exc = result
            if isinstance(exc, AIError):
                msg = {"auth": "The AI key was rejected. Please check your API key in Settings.",
                       "quota": "The free AI quota is used up for now. Try again in a minute.",
                       "network": exc.message, "unconfigured": exc.message}.get(exc.kind, exc.message)
            else:
                log.error("AI worker crashed: %r", exc)
                msg = "Something went wrong while thinking about that."
            self._fail(msg)
            return
        assert isinstance(result, AIResult)
        if result.sources:
            self.sources.emit(result.sources)
        self.ctx.events.log_activity("search" if result.plan.needs_web else "executed",
                                     "Web-grounded answer ready" if result.sources
                                     else f"AI response ready ({result.provider})")
        self._handle_plan(result.plan)

    # -- plan handling ----------------------------------------------------------------------------------
    def _handle_plan(self, plan: ActionPlan, *, speak: bool = True) -> None:
        if self._closing:
            return
        if plan.action == "none":
            text = plan.reply or tr("unsupported", plan.lang)
            self._reply(text, True, speak)
            return
        feature = ACTION_FEATURE.get(plan.action)
        if feature and not self._feature_on(feature):
            status, detail = self.feature_status(feature)
            label = FEATURES[feature]
            msg = tr("feature_off", plan.lang, feature=label) if status == "off" else f"{label}: {detail}"
            self.ctx.events.toast("warning", label, msg)
            self._reply(msg, False, speak, activity=f"{label} unavailable")
            return
        if plan.action in CONFIRM_ACTIONS:
            self._pending = plan
            what = {"shutdown": "shut down the computer", "restart": "restart the computer",
                    "sleep": "put the computer to sleep"}[plan.action]
            self.state.set(S.IDLE, "Waiting for confirmation")
            self.ctx.events.log_activity("system", f"Awaiting confirmation: {what}")
            self.conversation.emit("assistant", tr("confirm", plan.lang, what=what))
            if speak:
                self._speak(tr("confirm", plan.lang, what=what), success_after=False)
            self.confirmation_requested.emit(what)
            return
        self.state.set(S.EXECUTING, plan.describe())
        QTimer.singleShot(_EXEC_DELAY_MS, lambda: self._execute(plan, speak))

    def confirm(self, accepted: bool) -> None:
        plan, self._pending = self._pending, None
        if plan is None:
            return
        if not accepted:
            self.ctx.events.log_activity("info", "Action cancelled")
            self._reply(tr("cancelled", plan.lang), True, False)
            return
        self.state.set(S.EXECUTING, plan.describe(), force=True)
        QTimer.singleShot(_EXEC_DELAY_MS, lambda: self._execute(plan, True))

    def _execute(self, plan: ActionPlan, speak: bool) -> None:
        if self._closing:
            return
        result: ActionResult = self.desktop.execute(plan)
        kind = "error" if not result.ok else _ACTIVITY_KIND.get(result.kind, "executed")
        self.ctx.events.log_activity(kind, result.activity or result.message)
        message = result.message
        if result.ok and plan.source == "ai" and plan.reply and plan.action in (
                "open_app", "open_website", "web_search", "open_folder", "play_music"):
            message = plan.reply                      # keep the AI's natural phrasing
        if not result.ok:
            self.ctx.events.toast("error", "Action failed", result.message)
        self._reply(message, result.ok, speak, activity=None)

    # -- replies / speech -----------------------------------------------------------------------------
    def _reply(self, text: str, ok: bool, speak: bool, *, activity: str | None = "") -> None:
        if activity:
            self.ctx.events.log_activity("error" if not ok else "executed", activity)
        self.conversation.emit("assistant" if ok else "error", text)
        self._remember("assistant", text)
        self._last_ok = self._reply_ok = ok
        if speak and self._feature_on("voice_chat") and self.ctx.config.get_bool("tts/enabled"):
            if self._speak(text, success_after=True):
                return
        self._finish(ok, text)

    def _speak(self, text: str, *, success_after: bool) -> bool:
        self._speak_success = success_after
        if not self.ctx.speech.speak(text):
            return False
        self.state.set(S.SPEAKING, "Speaking...", force=True)
        return True

    def _on_speech_started(self) -> None:
        if self.state.state != S.SPEAKING:
            self.state.set(S.SPEAKING, "Speaking...", force=True)

    def _on_speech_finished(self, ok: bool, message: str) -> None:
        if self._closing or self.state.state != S.SPEAKING:
            return
        if message == "stopped":
            self.state.set(S.IDLE)
            return
        if not ok and message:
            self.ctx.events.log_activity("error", message)
            self.ctx.events.toast("warning", "Speech", message)
        if getattr(self, "_speak_success", True):
            self.state.set(S.SUCCESS if self._last_ok else S.ERROR,
                           "" if self._last_ok else "Something went wrong")
        else:
            self.state.set(S.IDLE)

    def _finish(self, ok: bool, text: str) -> None:
        if ok:
            self.state.set(S.SUCCESS, "Done")
        else:
            self.state.set(S.ERROR, text[:80])

    def _fail(self, message: str, *, speak: bool = True) -> None:
        self.ctx.events.log_activity("error", message[:80])
        self.conversation.emit("error", message)
        self._last_ok = False
        if speak and self._feature_on("voice_chat") and self.ctx.config.get_bool("tts/enabled"):
            if self._speak(message, success_after=True):
                self.state.set(S.SPEAKING, "Speaking...", force=True)
                return
        self.state.set(S.ERROR, message[:80])

    def stop_speaking(self) -> None:
        self.ctx.speech.stop()

    def _remember(self, role: str, text: str) -> None:
        self._history.append((role, text))
        del self._history[:-24]

    def clear_history(self) -> None:
        self._history.clear()
