"""Language detection (English / Tamil / Tanglish) and small reply templates."""
from __future__ import annotations

import re
from datetime import datetime

_TAMIL_RE = re.compile(r"[஀-௿]")
_WORD_RE = re.compile(r"[a-z']+")

# Common Tamil words written in English letters.
_TANGLISH = {
    "pannu", "panni", "pannunga", "panra", "panren", "pannuren", "pannidu", "pannitu",
    "enna", "thira", "thirandhu", "thiranga", "thirakka", "venum", "venam", "irukku", "iruku",
    "kudu", "kudunga", "kaattu", "kattu", "podu", "podunga", "paadu", "paattu", "paatu",
    "pattu", "sollu", "sollunga", "eppadi", "epdi", "inniku", "ippo", "ipo", "neram", "nee",
    "naan", "romba", "seri", "sari", "illa", "ille", "thedu", "thedunga", "mooduu", "moodu",
    "adhu", "idhu", "enakku", "unakku", "vaa", "va", "poga", "poidu", "kelu", "kelunga",
    "nalla", "oru", "konjam", "ethu", "eduthu", "edu", "maathu", "maathunga", "nikkuthu",
    "aachu", "aayiduchu", "enga", "inga", "anga", "eppo", "yaaru", "yaar",
}

_STRINGS: dict[str, dict[str, str]] = {
    "opened_app": {"en": "Opening {name}.", "ta": "{name} திறக்கிறேன்.",
                   "tl": "{name} open pannuren."},
    "opened_site": {"en": "Opening {name}.", "ta": "{name} தளத்தைத் திறக்கிறேன்.",
                    "tl": "{name} open pannuren."},
    "opened_folder": {"en": "Opening {name}.", "ta": "{name} கோப்புறையைத் திறக்கிறேன்.",
                      "tl": "{name} folder open pannuren."},
    "searching": {"en": "Searching the web for {q}.",
                  "ta": "{q} பற்றி இணையத்தில் தேடுகிறேன்.",
                  "tl": "{q} pathi web-la thedaren."},
    "playing_music": {"en": "Playing {name}.", "ta": "{name} இயக்குகிறேன்.",
                      "tl": "{name} play pannuren."},
    "playing_query": {"en": "Looking for {q} on YouTube.",
                      "ta": "{q} பாடலை யூடியூபில் தேடுகிறேன்.",
                      "tl": "{q} YouTube-la thedaren."},
    "music_empty": {"en": "No music found in {path}. Opening YouTube Music instead.",
                    "ta": "{path} இல் இசை கோப்புகள் இல்லை. யூடியூப் மியூசிக் திறக்கிறேன்.",
                    "tl": "{path}-la music illa. YouTube Music open pannuren."},
    "music_paused": {"en": "Music paused.", "ta": "இசை இடைநிறுத்தப்பட்டது.",
                     "tl": "Music pause pannitten."},
    "music_resumed": {"en": "Resuming music.", "ta": "இசையைத் தொடர்கிறேன்.",
                      "tl": "Music resume pannuren."},
    "music_stopped": {"en": "Music stopped.", "ta": "இசை நிறுத்தப்பட்டது.",
                      "tl": "Music stop pannitten."},
    "music_next": {"en": "Next track.", "ta": "அடுத்த பாடல்.", "tl": "Next song podaren."},
    "music_nothing": {"en": "Nothing is playing right now.", "ta": "இப்போது எதுவும் இயங்கவில்லை.",
                      "tl": "Ippo onnum play aagala."},
    "time_is": {"en": "It's {t}.", "ta": "இப்போது நேரம் {t}.", "tl": "Ippo neram {t}."},
    "date_is": {"en": "Today is {d}.", "ta": "இன்று {d}.", "tl": "Inniku {d}."},
    "volume_up": {"en": "Volume up.", "ta": "ஒலியை அதிகரித்தேன்.", "tl": "Volume ethitten."},
    "volume_down": {"en": "Volume down.", "ta": "ஒலியைக் குறைத்தேன்.",
                    "tl": "Volume kuraichitten."},
    "muted": {"en": "Toggled mute.", "ta": "ஒலி முடக்கத்தை மாற்றினேன்.",
              "tl": "Mute toggle pannitten."},
    "screenshot": {"en": "Screenshot saved to {path}.",
                   "ta": "ஸ்கிரீன்ஷாட் {path} இல் சேமிக்கப்பட்டது.",
                   "tl": "Screenshot {path}-la save aayiduchu."},
    "locked": {"en": "Locking the screen.", "ta": "திரையைப் பூட்டுகிறேன்.",
               "tl": "Screen lock pannuren."},
    "confirm": {"en": "Please confirm: {what}.", "ta": "உறுதிப்படுத்துங்கள்: {what}.",
                "tl": "Confirm pannunga: {what}."},
    "cancelled": {"en": "Okay, cancelled.", "ta": "சரி, ரத்து செய்யப்பட்டது.",
                  "tl": "Sari, cancel pannitten."},
    "not_found": {"en": "I couldn't find {name}.", "ta": "{name} கிடைக்கவில்லை.",
                  "tl": "{name} kidaikkala."},
    "feature_off": {"en": "{feature} is turned off.", "ta": "{feature} அணைக்கப்பட்டுள்ளது.",
                    "tl": "{feature} off-la irukku."},
    "failed": {"en": "That didn't work: {err}", "ta": "அது செயல்படவில்லை: {err}",
               "tl": "Adhu work aagala: {err}"},
    "shutdown_started": {
        "en": "Shutting down in 10 seconds. Say cancel shutdown to abort.",
        "ta": "10 வினாடிகளில் கணினி அணையும். நிறுத்த 'cancel shutdown' என்று சொல்லுங்கள்.",
        "tl": "10 seconds-la shutdown aagum. Cancel panna 'cancel shutdown' nu sollunga."},
    "restart_started": {
        "en": "Restarting in 10 seconds. Say cancel shutdown to abort.",
        "ta": "10 வினாடிகளில் கணினி மறுதொடக்கம் ஆகும். நிறுத்த 'cancel shutdown' என்று சொல்லுங்கள்.",
        "tl": "10 seconds-la restart aagum. Cancel panna 'cancel shutdown' nu sollunga."},
    "sleep_started": {"en": "Going to sleep.", "ta": "தூக்க நிலைக்குச் செல்கிறேன்.",
                      "tl": "Sleep mode-ku poren."},
    "shutdown_cancelled": {"en": "Shutdown cancelled.", "ta": "அணைப்பது ரத்து செய்யப்பட்டது.",
                           "tl": "Shutdown cancel pannitten."},
    "startup_greeting": {"en": "Hello {name}. Systems are online.",
                         "ta": "வணக்கம் {name}. அனைத்து அமைப்புகளும் தயார்.",
                         "tl": "Vanakkam {name}. Ellaa systems-um ready."},
    "unsupported": {"en": "That isn't supported on this system.",
                    "ta": "இந்த கணினியில் அது ஆதரிக்கப்படவில்லை.",
                    "tl": "Indha system-la adhu support aagala."},
}


def detect_language(text: str) -> str:
    """Return 'ta' (Tamil script), 'tl' (Tanglish) or 'en'."""
    if _TAMIL_RE.search(text or ""):
        return "ta"
    words = set(_WORD_RE.findall((text or "").lower()))
    return "tl" if words & _TANGLISH else "en"


def tr(key: str, lang: str = "en", **kwargs: object) -> str:
    entry = _STRINGS.get(key)
    if not entry:
        return key
    template = entry.get(lang) or entry["en"]
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError):
        return entry["en"]


def format_time(dt: datetime | None = None) -> str:
    dt = dt or datetime.now()
    return dt.strftime("%I:%M %p").lstrip("0")


def format_date(dt: datetime | None = None) -> str:
    dt = dt or datetime.now()
    return dt.strftime("%A, %B %d, %Y").replace(" 0", " ")


def time_greeting(dt: datetime | None = None) -> str:
    hour = (dt or datetime.now()).hour
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    if hour < 21:
        return "Good evening"
    return "Good night"
