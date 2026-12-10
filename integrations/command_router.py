"""Fast, offline rule-based command understanding (English / Tamil / Tanglish).

Anything this router does not recognise is handed to the AI provider, which must answer with
one of ALLOWED_ACTIONS; both paths end in the same validated ActionPlan.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from integrations.application_launcher import (
    FOLDER_ALIASES, canonical_app, canonical_site, looks_like_url)
from utils.i18n import detect_language

ALLOWED_ACTIONS = {
    "none", "open_app", "open_website", "web_search", "open_folder", "play_music",
    "music_pause", "music_resume", "music_next", "music_stop", "system_info", "time", "date",
    "volume_up", "volume_down", "mute", "screenshot", "lock_screen", "shutdown", "restart",
    "sleep", "cancel_shutdown",
}

# Actions that must be confirmed by the user before they run.
CONFIRM_ACTIONS = {"shutdown", "restart", "sleep"}

# Which AI Feature toggle governs each action.
ACTION_FEATURE = {
    "open_app": "app_launcher", "open_folder": "app_launcher", "open_website": "app_launcher",
    "web_search": "app_launcher", "play_music": "app_launcher",
    "volume_up": "desktop_control", "volume_down": "desktop_control", "mute": "desktop_control",
    "screenshot": "desktop_control", "lock_screen": "desktop_control",
    "shutdown": "desktop_control", "restart": "desktop_control", "sleep": "desktop_control",
    "cancel_shutdown": "desktop_control",
}


@dataclass
class ActionPlan:
    action: str = "none"
    target: str = ""
    reply: str = ""
    needs_web: bool = False
    source: str = "rule"        # rule | ai | ui
    lang: str = "en"

    def describe(self) -> str:
        label = self.action.replace("_", " ")
        return f"{label}: {self.target}" if self.target else label


_WAKE = {"jarvis", "hey", "ok", "okay", "hi", "hello", "please", "pls", "plz", "ஜார்விஸ்"}
_FILLER = {
    "the", "a", "an", "my", "me", "for", "to", "please", "pls", "plz", "pannu", "pannunga",
    "panni", "pannidu", "panra", "pannuren", "pannitu", "app", "application", "software",
    "program", "now", "kindly", "can", "you", "could", "would", "will", "da", "di", "machi",
    "bro", "ji", "once", "இப்போது", "செய்", "பண்ணு", "பண்ணுங்க", "பண்ணி", "கொஞ்சம்", "உடனே",
}
_OPEN = {"open", "launch", "start", "run", "thira", "thirandhu", "thirakka", "thiranga",
         "thirandhudu", "thirapa", "திற", "திறக்க", "திறங்க", "திறந்து", "ஓபன்", "ஓப்பன்"}
_FOLDER_WORDS = {"folder", "folders", "directory", "ஃபோல்டர்", "ஃபோல்டரை", "கோப்புறை", "கோப்புறையை"}
_PLAY = {"play", "paadu", "podu", "poodu", "இயக்கு", "பாடு", "போடு"}
_MUSIC_NOUNS = {"music", "song", "songs", "track", "tracks", "paatu", "paattu", "pattu", "padal",
                "paadal", "பாட்டு", "பாடல்", "பாடலை", "பாட்டை", "இசை", "இசையை", "playlist",
                "melody", "mp3"}
_GENERIC = {"some", "something", "any", "one"}
_SEARCH = {"search", "google", "lookup", "thedu", "thedunga", "தேடு", "தேடுங்கள்", "தேடி"}
_SEARCH_NOISE = {"for", "about", "on", "in", "at", "web", "internet", "online", "google",
                 "youtube", "யூடியூப்", "la", "-la", "ல", "pathi", "பற்றி", "search", "look",
                 "up", "lookup", "thedu", "thedunga", "தேடு", "தேடுங்கள்", "தேடி", "find"}


def normalize(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s஀-௿.:\-]", " ", text)
    text = re.sub(r"\.+(?=\s|$)", " ", text)
    return " ".join(text.split())


def _is_tamil(s: str) -> bool:
    return bool(re.search(r"[஀-௿]", s))


def _has(text: str, *phrases: str) -> bool:
    padded = f" {text} "
    for phrase in phrases:
        if _is_tamil(phrase):
            if phrase in text:
                return True
        elif f" {phrase} " in padded:
            return True
    return False


def _strip_wake(tokens: list[str]) -> list[str]:
    while tokens and tokens[0] in _WAKE:
        tokens = tokens[1:]
    return tokens


def route(raw_text: str) -> ActionPlan | None:
    """Return an ActionPlan for commands we can handle locally, else None."""
    text = normalize(raw_text)
    tokens = _strip_wake(text.split())
    if not tokens:
        return None
    text = " ".join(tokens)
    lang = detect_language(raw_text)
    n = len(tokens)

    def plan(action: str, target: str = "") -> ActionPlan:
        return ActionPlan(action=action, target=target, source="rule", lang=lang)

    # --- power / session ------------------------------------------------------------------
    if _has(text, "cancel") and _has(text, "shutdown", "shut down", "restart", "reboot"):
        return plan("cancel_shutdown")
    if _has(text, "shutdown", "shut down", "power off", "switch off pc", "turn off pc",
            "turn off computer", "turn off the computer", "turn off the pc", "turn off laptop",
            "turn off the laptop", "கணினியை அணை", "கணினி அணை"):
        return plan("shutdown")
    if _has(text, "restart", "reboot", "restart pc", "கணினியை மறுதொடக்கு"):
        return plan("restart")
    if _has(text, "go to sleep", "sleep mode", "sleep the pc", "sleep my pc", "sleep computer",
            "put pc to sleep", "put the pc to sleep"):
        return plan("sleep")
    if _has(text, "lock screen", "lock the screen", "lock pc", "lock my pc", "lock computer",
            "lock the computer", "lock laptop", "lock my laptop", "திரையை பூட்டு",
            "திரையைப் பூட்டு"):
        return plan("lock_screen")

    # --- volume / screenshot ------------------------------------------------------------------
    if _has(text, "volume up", "increase volume", "raise volume", "louder", "turn up volume",
            "volume increase", "volume ethu", "volume athigam", "ஒலியை அதிகரி", "சத்தத்தை அதிகரி"):
        return plan("volume_up")
    if _has(text, "volume down", "decrease volume", "lower volume", "quieter", "reduce volume",
            "turn down volume", "volume kurai", "volume korai", "ஒலியைக் குறை", "ஒலியை குறை",
            "சத்தத்தை குறை"):
        return plan("volume_down")
    if n <= 5 and _has(text, "mute", "unmute", "ஒலியை நிறுத்து"):
        return plan("mute")
    if _has(text, "screenshot", "screen shot", "capture screen", "capture the screen",
            "ஸ்கிரீன்ஷாட்"):
        return plan("screenshot")

    # --- information ----------------------------------------------------------------------
    if _has(text, "system info", "system status", "system information", "cpu usage",
            "ram usage", "memory usage", "disk usage", "battery", "battery status",
            "battery level", "battery percentage", "pc status", "computer status",
            "how is my pc", "how is my computer", "pc health"):
        return plan("system_info")
    if n <= 6 and _has(text, "time", "neram", "நேரம்", "மணி") and not _has(
            text, "play", "open", "search", "timer", "sometime", "times"):
        return plan("time")
    if n <= 6 and _has(text, "date", "what day", "today's date", "தேதி", "கிழமை"):
        return plan("date")

    # --- music transport ------------------------------------------------------------------------
    has_music_noun = any(t in _MUSIC_NOUNS for t in tokens)
    if _has(text, "pause") and (has_music_noun or n <= 2):
        return plan("music_pause")
    if _has(text, "resume", "unpause", "continue music", "continue song"):
        return plan("music_resume")
    if _has(text, "stop") and has_music_noun or _has(
            text, "paatu nirutthu", "இசையை நிறுத்து", "பாடலை நிறுத்து"):
        return plan("music_stop")
    if (_has(text, "next song", "next track", "skip song", "skip this song", "next paatu",
             "next paattu", "அடுத்த பாடல்") or (n <= 2 and _has(text, "skip", "next"))):
        return plan("music_next")

    # --- open ----------------------------------------------------------------------------------------
    if any(t in _OPEN for t in tokens):
        rest = [t for t in tokens if t not in _OPEN and t not in _FILLER]
        if any(t in _FOLDER_WORDS for t in rest):
            names = [FOLDER_ALIASES[t] for t in rest if t in FOLDER_ALIASES]
            return plan("open_folder", names[0] if names else "")
        if len(rest) == 1 and rest[0] in FOLDER_ALIASES and rest[0] not in ("music", "songs"):
            return plan("open_folder", FOLDER_ALIASES[rest[0]])
        phrase = " ".join(rest)
        if not phrase:
            return None
        weak_only = not any(t in _OPEN - {"start", "run"} for t in tokens)
        app = canonical_app(phrase)
        if app:
            return plan("open_app", app)
        site = canonical_site(phrase)
        if site:
            return plan("open_website", site)
        if looks_like_url(phrase.replace(" ", "")):
            return plan("open_website", phrase.replace(" ", ""))
        if weak_only or len(rest) > 3:
            return None            # "start timer for 5 minutes" -> let the AI decide
        return plan("open_app", phrase)

    # --- play music ----------------------------------------------------------------------------------
    play_tokens = [t for t in tokens if t in _PLAY]
    if play_tokens and (has_music_noun or "play" in play_tokens):
        skip = _PLAY | _FILLER | _MUSIC_NOUNS | _GENERIC
        if _has(text, "youtube", "யூடியூப்"):
            skip = skip | {"on", "in", "youtube", "யூடியூப்", "la", "-la"}
        rest = [t for t in tokens if t not in skip]
        return plan("play_music", " ".join(rest))

    # --- search --------------------------------------------------------------------------------------------
    if any(t in _SEARCH for t in tokens):
        engine = "youtube" if _has(text, "youtube", "யூடியூப்", "youtube-la") else "google"
        rest = [t for t in tokens if t not in _SEARCH_NOISE and t not in _FILLER]
        query = " ".join(rest).strip()
        if not query:
            return plan("open_website", "youtube" if engine == "youtube" else "google")
        return plan("web_search", f"youtube:{query}" if engine == "youtube" else query)

    return None
