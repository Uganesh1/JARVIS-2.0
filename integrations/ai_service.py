"""AI providers: Google Gemini (primary) and Grok/xAI or Groq (OpenAI-compatible secondary).

Keys come from environment variables only (see .env.example) and are sent in HTTP headers, never
in URLs or logs. The model is asked for a small JSON object; the result is validated against the
ALLOWED_ACTIONS allow-list, so an AI response can never run an arbitrary command.
"""
from __future__ import annotations

import base64
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime

import requests

from integrations.command_router import ALLOWED_ACTIONS, ActionPlan
from utils.i18n import detect_language
from utils.logger import get_logger, register_secret

log = get_logger("ai")

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_GEMINI_MODEL = "gemini-flash-latest"      # Google's rolling alias for the newest Flash
XAI_BASE = "https://api.x.ai/v1"
GROQ_BASE = "https://api.groq.com/openai/v1"
TIMEOUT = (6, 30)                                 # connect, read (seconds)
MAX_HISTORY = 12                                  # messages sent as context

_PREFERRED_MODELS = {
    "xai": ["grok-4-fast", "grok-4", "grok-3", "grok-3-mini"],
    "groq": ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "openai/gpt-oss-20b"],
}
_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class AIError(Exception):
    """kind: unconfigured | auth | quota | network | other"""

    def __init__(self, kind: str, message: str, provider: str = "") -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.provider = provider


@dataclass
class AIResult:
    plan: ActionPlan
    provider: str
    sources: list[tuple[str, str]] = field(default_factory=list)


# ---------------------------------------------------------------------------------------------
# Pure helpers (unit-tested without network)
# ---------------------------------------------------------------------------------------------
def _clean(text: str) -> str:
    return _CTRL_RE.sub("", text).strip()


def parse_ai_json(raw: str) -> dict | None:
    """Leniently extract the first JSON object from a model reply (handles ``` fences)."""
    if not raw:
        return None
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I)
    for candidate in (text, text[text.find("{"): text.rfind("}") + 1] if "{" in text else ""):
        if not candidate:
            continue
        try:
            data = json.loads(candidate)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            continue
    return None


def plan_from_ai(data: dict | None, raw_text: str) -> ActionPlan:
    """Validate model output into an ActionPlan. Unknown actions degrade to plain conversation."""
    if not data:
        return ActionPlan(action="none", reply=_clean(raw_text)[:1200], source="ai")
    action = str(data.get("action", "none") or "none").strip().lower().replace("-", "_")
    action = action.replace(" ", "_")
    if action not in ALLOWED_ACTIONS:
        log.warning("AI proposed a non-allow-listed action (%r); treating as chat", action[:40])
        action = "none"
    target = _clean(str(data.get("target", "") or ""))[:200] if action != "none" else ""
    reply = _clean(str(data.get("reply", "") or ""))[:1200]
    needs_web = data.get("needs_web", False)
    if isinstance(needs_web, str):
        needs_web = needs_web.strip().lower() in ("true", "yes", "1")
    if action in ("open_app", "open_website", "web_search") and not target:
        action = "none"
    return ActionPlan(action=action, target=target, reply=reply, needs_web=bool(needs_web),
                      source="ai")


def build_system_prompt(user_name: str) -> str:
    now = datetime.now().strftime("%A, %d %B %Y, %I:%M %p")
    name = user_name or "the user"
    actions = ", ".join(sorted(a for a in ALLOWED_ACTIONS if a != "none"))
    return (
        f"You are J.A.R.V.I.S (Just A Rather Very Intelligent System), a polite, witty, concise "
        f"personal desktop assistant for {name} on Windows. Local time: {now} (India).\n"
        "The user may write or speak English, Tamil (தமிழ்) or Tanglish (Tamil in English "
        "letters). Reply in the SAME style the user used: Tamil script for Tamil, Tanglish for "
        "Tanglish, English for English. Replies are spoken aloud, so keep them to 1-3 short "
        "sentences, with no markdown, lists or emoji.\n"
        "Respond with ONLY a JSON object, no other text:\n"
        '{"action": "<action>", "target": "<string>", "reply": "<spoken reply>", '
        '"needs_web": <true|false>}\n'
        f"Allowed actions: none, {actions}.\n"
        "- Use action \"none\" for ordinary conversation and questions; put the answer in reply.\n"
        "- open_app: target = application name. open_website: target = site name or https URL. "
        "web_search: target = query (prefix \"youtube:\" for YouTube). open_folder: target = "
        "downloads/documents/desktop/pictures/music/videos. play_music: target = song/artist or "
        "empty for the local library.\n"
        "- Never invent actions, shell commands, file paths or code to run.\n"
        "- needs_web = true ONLY when the answer needs live or recent information (news, "
        "scores, prices, weather, 'latest', 'today'); otherwise false."
    )


GROUNDED_PROMPT = (
    "You are J.A.R.V.I.S, a concise personal assistant. Use web search to answer the user's "
    "question accurately. Answer in at most 3 short sentences, in the same language style the "
    "user used (English, Tamil script, or Tanglish). Plain text only: no markdown, lists or "
    "emoji, because the answer is spoken aloud."
)


# ---------------------------------------------------------------------------------------------
class AIService:
    def __init__(self, config) -> None:
        self._config = config
        self._model_cache: dict[str, str] = {}
        self._pref = self._gemini_override = self._grok_override = ""
        self._snapshot()
        config.changed.connect(self._on_config_changed)
        self.reload_keys()

    def _snapshot(self) -> None:
        """Copy settings on the GUI thread; worker threads only ever read these plain strings."""
        self._pref = self._config.get_str("ai/provider").lower()
        self._gemini_override = self._config.get_str("ai/gemini_model")
        self._grok_override = self._config.get_str("ai/grok_model")

    def _on_config_changed(self, key: str, _value: object) -> None:
        if key.startswith("ai/"):
            self._snapshot()
            self._model_cache.clear()

    # -- configuration ------------------------------------------------------------------------
    def reload_keys(self) -> None:
        for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GROK_API_KEY", "XAI_API_KEY",
                     "GROQ_API_KEY"):
            register_secret(os.environ.get(name))
        self._model_cache.clear()

    @staticmethod
    def _gemini_key() -> str:
        return (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()

    @staticmethod
    def _grok_settings() -> tuple[str, str, str]:
        """(key, base_url, flavour) where flavour is 'xai' or 'groq'."""
        key = (os.environ.get("GROK_API_KEY") or os.environ.get("XAI_API_KEY") or "").strip()
        groq_key = (os.environ.get("GROQ_API_KEY") or "").strip()
        if not key and groq_key:
            key = groq_key
        base = (os.environ.get("GROK_BASE_URL") or "").strip().rstrip("/")
        flavour = "groq" if (key.startswith("gsk_") or "groq" in base) else "xai"
        if not base:
            base = GROQ_BASE if flavour == "groq" else XAI_BASE
        return key, base, flavour

    def provider_status(self) -> dict[str, dict]:
        g_key = self._gemini_key()
        x_key, _, flavour = self._grok_settings()
        return {
            "gemini": {"configured": bool(g_key), "label": "Google Gemini",
                       "model": self._gemini_model()},
            "grok": {"configured": bool(x_key),
                     "label": "Groq" if flavour == "groq" else "Grok (xAI)",
                     "model": os.environ.get("GROK_MODEL") or self._grok_override
                     or "(auto-detect)"},
        }

    def any_configured(self) -> bool:
        return any(info["configured"] for info in self.provider_status().values())

    def gemini_configured(self) -> bool:
        return bool(self._gemini_key())

    def provider_order(self) -> list[str]:
        status = self.provider_status()
        order = {"gemini": ["gemini"], "grok": ["grok"]}.get(self._pref, ["gemini", "grok"])
        return [p for p in order if status[p]["configured"]]

    def _gemini_model(self) -> str:
        return (os.environ.get("GEMINI_MODEL") or self._gemini_override
                or DEFAULT_GEMINI_MODEL).strip()

    # -- HTTP -----------------------------------------------------------------------------------
    @staticmethod
    def _error_message(resp: requests.Response) -> str:
        try:
            body = resp.json()
            err = body.get("error", body) if isinstance(body, dict) else body
            if isinstance(err, dict):
                return str(err.get("message") or err)[:300]
            return str(err)[:300]
        except ValueError:
            return resp.text[:200]

    def _request(self, method: str, url: str, headers: dict, provider: str,
                 payload: dict | None = None) -> dict:
        try:
            resp = requests.request(method, url, headers=headers, json=payload, timeout=TIMEOUT)
        except requests.exceptions.Timeout:
            raise AIError("network", "The AI service took too long to answer.", provider) from None
        except requests.exceptions.RequestException:
            raise AIError("network", "I couldn't reach the AI service. Check your internet.",
                          provider) from None
        if resp.status_code == 200:
            try:
                return resp.json()
            except ValueError:
                raise AIError("other", "The AI service returned an unreadable reply.",
                              provider) from None
        message = self._error_message(resp)
        low = message.lower()
        if resp.status_code in (401, 403) or "api key" in low or "api_key" in low:
            kind = "auth"
        elif resp.status_code == 429 or "quota" in low or "rate" in low and "limit" in low:
            kind = "quota"
        else:
            kind = "other"
        log.warning("%s HTTP %s: %s", provider, resp.status_code, message[:160])
        raise AIError(kind, f"{provider} error {resp.status_code}: {message[:160]}", provider)

    # -- Gemini -------------------------------------------------------------------------------
    def _gemini(self, contents: list[dict], system: str | None = None, *, json_mode: bool = False,
                grounding: bool = False, max_tokens: int = 1024,
                temperature: float = 0.5) -> tuple[str, list[tuple[str, str]]]:
        key = self._gemini_key()
        if not key:
            raise AIError("unconfigured", "No Gemini key saved (add one in Settings).", "gemini")
        payload: dict = {"contents": contents,
                         "generationConfig": {"temperature": temperature,
                                              "maxOutputTokens": max_tokens}}
        if system:
            payload["system_instruction"] = {"parts": [{"text": system}]}
        if json_mode:
            payload["generationConfig"]["responseMimeType"] = "application/json"
        if grounding:
            payload["tools"] = [{"google_search": {}}]
        url = f"{GEMINI_BASE}/models/{self._gemini_model()}:generateContent"
        data = self._request("POST", url, {"x-goog-api-key": key,
                                           "Content-Type": "application/json"}, "gemini", payload)
        candidates = data.get("candidates") or []
        if not candidates:
            reason = (data.get("promptFeedback") or {}).get("blockReason", "empty response")
            raise AIError("other", f"Gemini gave no answer ({reason}).", "gemini")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts).strip()
        sources: list[tuple[str, str]] = []
        meta = candidates[0].get("groundingMetadata") or {}
        for chunk in meta.get("groundingChunks", []):
            web = chunk.get("web") or {}
            if web.get("uri") and web["uri"] not in [s[1] for s in sources]:
                sources.append((web.get("title") or web["uri"], web["uri"]))
        return text, sources[:4]

    @staticmethod
    def _gemini_contents(history: list[tuple[str, str]], text: str) -> list[dict]:
        contents = [{"role": "user" if role == "user" else "model",
                     "parts": [{"text": msg[:600]}]} for role, msg in history[-MAX_HISTORY:]]
        contents.append({"role": "user", "parts": [{"text": text}]})
        return contents

    # -- Grok / Groq (OpenAI-compatible) ------------------------------------------------------
    def _grok_model(self, base: str, key: str, flavour: str) -> str:
        explicit = os.environ.get("GROK_MODEL") or self._grok_override
        if explicit:
            return explicit.strip()
        if base in self._model_cache:
            return self._model_cache[base]
        data = self._request("GET", f"{base}/models", {"Authorization": f"Bearer {key}"}, "grok")
        ids = [m.get("id", "") for m in data.get("data", []) if m.get("id")]
        if not ids:
            raise AIError("other", "No models are available for this key.", "grok")
        chosen = next((m for m in _PREFERRED_MODELS[flavour] if m in ids), None)
        if not chosen:
            bad = ("image", "imagine", "video", "whisper", "guard", "tts", "playai", "embed",
                   "vision")
            pool = [m for m in ids if not any(b in m.lower() for b in bad)]
            if flavour == "xai":
                pool = [m for m in pool if "grok" in m.lower()] or pool
            chosen = (pool or ids)[0]
        log.info("Auto-selected %s model: %s", flavour, chosen)
        self._model_cache[base] = chosen
        return chosen

    def _grok(self, messages: list[dict], *, max_tokens: int = 700,
              temperature: float = 0.5) -> str:
        key, base, flavour = self._grok_settings()
        if not key:
            raise AIError("unconfigured", "No Grok key saved (add one in Settings).", "grok")
        model = self._grok_model(base, key, flavour)
        payload = {"model": model, "messages": messages, "temperature": temperature,
                   "max_tokens": max_tokens}
        data = self._request("POST", f"{base}/chat/completions",
                             {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                             "grok", payload)
        try:
            return str(data["choices"][0]["message"]["content"]).strip()
        except (KeyError, IndexError, TypeError):
            raise AIError("other", "Grok returned an unexpected reply.", "grok") from None

    @staticmethod
    def _grok_messages(system: str, history: list[tuple[str, str]], text: str) -> list[dict]:
        msgs = [{"role": "system", "content": system}]
        msgs += [{"role": "user" if r == "user" else "assistant", "content": m[:600]}
                 for r, m in history[-MAX_HISTORY:]]
        msgs.append({"role": "user", "content": text})
        return msgs

    # -- public API --------------------------------------------------------------------------------
    def interpret(self, text: str, history: list[tuple[str, str]], user_name: str = "",
                  smart_search: bool = True) -> AIResult:
        """Understand `text` (command or conversation). Runs on a worker thread."""
        order = self.provider_order()
        if not order:
            raise AIError("unconfigured", "No AI key yet. Open Settings → AI providers and paste a "
                          "free Gemini or Grok key.")
        system = build_system_prompt(user_name)
        last_error: AIError | None = None
        for provider in order:
            try:
                if provider == "gemini":
                    raw, _ = self._gemini(self._gemini_contents(history, text), system,
                                          json_mode=True, max_tokens=1024)
                else:
                    raw = self._grok(self._grok_messages(system, history, text))
                plan = plan_from_ai(parse_ai_json(raw), raw)
                plan.lang = detect_language(text)
                sources: list[tuple[str, str]] = []
                if plan.needs_web and smart_search:
                    answer, sources = self._grounded(text, history)
                    if answer:
                        plan.action, plan.target, plan.reply = "none", "", answer
                log.info("AI (%s) -> action=%s needs_web=%s", provider, plan.action, plan.needs_web)
                return AIResult(plan, provider, sources)
            except AIError as exc:
                log.warning("Provider %s failed (%s): %s", provider, exc.kind, exc.message)
                last_error = exc
        assert last_error is not None
        raise last_error

    def _grounded(self, text: str, history: list[tuple[str, str]]) -> tuple[str, list]:
        if not self.gemini_configured():
            return "", []
        try:
            return self._gemini(self._gemini_contents(history, text), GROUNDED_PROMPT,
                                grounding=True, max_tokens=700, temperature=0.3)
        except AIError as exc:
            log.warning("Web-grounded answer failed (%s); using the plain reply", exc.kind)
            return "", []

    def transcribe(self, wav_bytes: bytes) -> str | None:
        """Gemini speech-to-text; handles Tamil / Tanglish well. None if unavailable."""
        if not self.gemini_configured():
            return None
        prompt = ("Transcribe this audio exactly as spoken. The speaker may use English, Tamil "
                  "or Tanglish (Tamil in English letters, e.g. 'chrome open pannu'). Write Tamil "
                  "speech in Tamil script and English words in English. Output ONLY the "
                  "transcript. If there is no intelligible speech, output EMPTY.")
        contents = [{"role": "user", "parts": [
            {"text": prompt},
            {"inline_data": {"mime_type": "audio/wav",
                             "data": base64.b64encode(wav_bytes).decode("ascii")}}]}]
        text, _ = self._gemini(contents, None, max_tokens=300, temperature=0.0)
        text = text.strip().strip('"')
        return None if not text or text.upper() == "EMPTY" else text

    def test_connection(self) -> list[tuple[str, bool, str]]:
        """Ping every configured provider. Returns (provider label, ok, message)."""
        results = []
        status = self.provider_status()
        for provider in ("gemini", "grok"):
            info = status[provider]
            if not info["configured"]:
                results.append((info["label"], False, "Not configured"))
                continue
            try:
                if provider == "gemini":
                    text, _ = self._gemini([{"role": "user", "parts": [{"text": "Say: ready"}]}],
                                           None, max_tokens=20)
                else:
                    text = self._grok([{"role": "user", "content": "Say: ready"}], max_tokens=20)
                results.append((info["label"], True, f"OK ({text[:30] or 'reply received'})"))
            except AIError as exc:
                results.append((info["label"], False, exc.message))
        return results
