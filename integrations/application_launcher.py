"""Allow-listed application / website / folder launching (pure Python, no Qt)."""
from __future__ import annotations

import difflib
import os
import re
import subprocess
import sys
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from utils.logger import get_logger

log = get_logger("launcher")
IS_WINDOWS = sys.platform == "win32"

# key -> (display name, launch target). Only these built-ins are launched by name.
BUILTIN_APPS: dict[str, tuple[str, str]] = {
    "calculator": ("Calculator", "calc.exe"),
    "notepad": ("Notepad", "notepad.exe"),
    "paint": ("Paint", "mspaint.exe"),
    "file explorer": ("File Explorer", "explorer.exe"),
    "task manager": ("Task Manager", "taskmgr.exe"),
    "snipping tool": ("Snipping Tool", "snippingtool.exe"),
    "control panel": ("Control Panel", "control.exe"),
    "windows settings": ("Windows Settings", "ms-settings:"),
    "chrome": ("Google Chrome", "chrome.exe"),
    "edge": ("Microsoft Edge", "msedge.exe"),
    "firefox": ("Firefox", "firefox.exe"),
    "word": ("Microsoft Word", "winword.exe"),
    "excel": ("Microsoft Excel", "excel.exe"),
    "powerpoint": ("Microsoft PowerPoint", "powerpnt.exe"),
}

_APP_ALIASES = {
    "calculator": ["calculator", "calc", "calculater", "கால்குலேட்டர்", "கணிப்பான்"],
    "notepad": ["notepad", "note pad", "notes", "நோட்பேட்", "நோட்பேடு"],
    "paint": ["paint", "ms paint", "mspaint"],
    "file explorer": ["file explorer", "explorer", "files", "file manager", "my computer",
                      "this pc"],
    "task manager": ["task manager", "taskmanager"],
    "snipping tool": ["snipping tool", "snip", "snipping"],
    "control panel": ["control panel"],
    "windows settings": ["windows settings", "pc settings", "system settings"],
    "chrome": ["chrome", "google chrome", "crome", "குரோம்", "கூகுள் குரோம்"],
    "edge": ["edge", "microsoft edge", "ms edge"],
    "firefox": ["firefox", "mozilla firefox", "mozilla"],
    "word": ["word", "ms word", "microsoft word"],
    "excel": ["excel", "ms excel", "microsoft excel"],
    "powerpoint": ["powerpoint", "power point", "ppt", "ms powerpoint"],
}
APP_ALIASES = {alias: key for key, names in _APP_ALIASES.items() for alias in names}

SITES: dict[str, tuple[str, str]] = {
    "youtube": ("YouTube", "https://www.youtube.com"),
    "google": ("Google", "https://www.google.com"),
    "gmail": ("Gmail", "https://mail.google.com"),
    "github": ("GitHub", "https://github.com"),
    "maps": ("Google Maps", "https://maps.google.com"),
    "whatsapp": ("WhatsApp Web", "https://web.whatsapp.com"),
    "wikipedia": ("Wikipedia", "https://www.wikipedia.org"),
    "stackoverflow": ("Stack Overflow", "https://stackoverflow.com"),
    "chatgpt": ("ChatGPT", "https://chatgpt.com"),
    "gemini": ("Gemini", "https://gemini.google.com"),
    "netflix": ("Netflix", "https://www.netflix.com"),
    "linkedin": ("LinkedIn", "https://www.linkedin.com"),
    "instagram": ("Instagram", "https://www.instagram.com"),
    "facebook": ("Facebook", "https://www.facebook.com"),
    "twitter": ("X (Twitter)", "https://x.com"),
    "amazon": ("Amazon", "https://www.amazon.in"),
    "flipkart": ("Flipkart", "https://www.flipkart.com"),
    "hotstar": ("JioHotstar", "https://www.hotstar.com"),
    "youtube music": ("YouTube Music", "https://music.youtube.com"),
}
_SITE_ALIASES = {
    "youtube": ["youtube", "you tube", "yt", "யூடியூப்", "யூட்யூப்"],
    "google": ["google", "கூகுள்", "google search"],
    "gmail": ["gmail", "google mail", "mail", "email", "ஜிமெயில்"],
    "github": ["github", "git hub"],
    "maps": ["maps", "google maps", "map"],
    "whatsapp": ["whatsapp", "whats app", "whatsapp web", "வாட்ஸ்அப்"],
    "wikipedia": ["wikipedia", "wiki"],
    "stackoverflow": ["stackoverflow", "stack overflow"],
    "chatgpt": ["chatgpt", "chat gpt"],
    "gemini": ["gemini"],
    "netflix": ["netflix"],
    "linkedin": ["linkedin", "linked in"],
    "instagram": ["instagram", "insta"],
    "facebook": ["facebook", "fb"],
    "twitter": ["twitter", "x"],
    "amazon": ["amazon"],
    "flipkart": ["flipkart"],
    "hotstar": ["hotstar", "jiohotstar", "disney hotstar"],
    "youtube music": ["youtube music", "yt music"],
}
SITE_ALIASES = {alias: key for key, names in _SITE_ALIASES.items() for alias in names}

_URL_RE = re.compile(r"^(https?://)?([a-z0-9-]+\.)+[a-z]{2,}(/\S*)?$", re.I)


def known_folders() -> dict[str, Path]:
    home = Path.home()
    folders = {
        "downloads": home / "Downloads", "documents": home / "Documents",
        "desktop": home / "Desktop", "pictures": home / "Pictures",
        "music": home / "Music", "videos": home / "Videos",
    }
    return folders


FOLDER_ALIASES = {
    "downloads": "downloads", "download": "downloads", "documents": "documents",
    "document": "documents", "docs": "documents", "desktop": "desktop",
    "pictures": "pictures", "photos": "pictures", "images": "pictures",
    "music": "music", "songs": "music", "videos": "videos", "movies": "videos",
}


def canonical_app(name: str) -> str | None:
    return APP_ALIASES.get(name.strip().lower())


def canonical_site(name: str) -> str | None:
    return SITE_ALIASES.get(name.strip().lower())


_FILE_EXTS = {"exe", "bat", "cmd", "ps1", "lnk", "dll", "msi", "vbs", "js", "py", "sh", "scr", "jar"}


def looks_like_url(text: str) -> bool:
    text = text.strip()
    if not _URL_RE.match(text):
        return False
    host = text.split("://", 1)[-1].split("/", 1)[0]
    return host.rsplit(".", 1)[-1].lower() not in _FILE_EXTS


def normalize_url(text: str) -> str | None:
    """Return a safe http(s) URL or None. Rejects every other scheme."""
    text = text.strip()
    if not text:
        return None
    if "://" not in text:
        if not looks_like_url(text):
            return None
        text = "https://" + text
    parsed = urlparse(text)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    return text


@dataclass(frozen=True)
class InstalledApp:
    name: str
    path: str


_SKIP_WORDS = ("uninstall", "readme", "release notes", "documentation", "help", "license",
               "manual", "website", "web site")


def _start_menu_roots() -> list[Path]:
    roots = []
    for env in ("ProgramData", "APPDATA"):
        base = os.environ.get(env)
        if base:
            roots.append(Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
    return [r for r in roots if r.is_dir()]


def discover_installed_apps() -> list[InstalledApp]:
    """Scan Start-Menu shortcuts (Windows). Safe to call from a worker thread."""
    if not IS_WINDOWS:
        return []
    found: dict[str, InstalledApp] = {}
    for root in _start_menu_roots():
        try:
            for lnk in root.rglob("*.lnk"):
                name = lnk.stem.strip()
                low = name.lower()
                if not name or any(word in low for word in _SKIP_WORDS):
                    continue
                found.setdefault(low, InstalledApp(name, str(lnk)))
        except OSError as exc:
            log.warning("Could not scan %s: %s", root, exc)
    apps = sorted(found.values(), key=lambda a: a.name.lower())
    log.info("Discovered %d installed applications", len(apps))
    return apps


def find_installed(name: str, apps: list[InstalledApp]) -> InstalledApp | None:
    query = name.strip().lower()
    if not query or not apps:
        return None
    by_name = {a.name.lower(): a for a in apps}
    if query in by_name:
        return by_name[query]
    contains = [n for n in by_name if query in n or (len(n) > 3 and n in query)]
    if contains:
        return by_name[min(contains, key=len)]
    close = difflib.get_close_matches(query, list(by_name), n=1, cutoff=0.62)
    return by_name[close[0]] if close else None


def _is_trusted_shortcut(path: str) -> bool:
    try:
        resolved = Path(path).resolve()
        return resolved.suffix.lower() == ".lnk" and any(
            resolved.is_relative_to(root.resolve()) for root in _start_menu_roots())
    except (OSError, ValueError):
        return False


def launch_target(target: str) -> None:
    """Launch an exe name / URI via the Windows shell. Raises OSError on failure."""
    if not IS_WINDOWS:
        raise OSError("Application launching is only supported on Windows")
    os.startfile(target)  # type: ignore[attr-defined]  # noqa: S606 - target is allow-listed


def launch_installed(app: InstalledApp) -> None:
    if not _is_trusted_shortcut(app.path):
        raise OSError("Shortcut is outside the Start Menu; refusing to launch")
    launch_target(app.path)


def open_path(path: Path) -> None:
    if not path.exists():
        raise FileNotFoundError(str(path))
    if IS_WINDOWS:
        os.startfile(str(path))  # type: ignore[attr-defined]  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


_BROWSER_EXES = {
    "Google Chrome": ["chrome.exe"], "Microsoft Edge": ["msedge.exe"], "Firefox": ["firefox.exe"],
}
BROWSER_CHOICES = ["System default", *_BROWSER_EXES]


def _find_browser_exe(choice: str) -> str | None:
    if not IS_WINDOWS or choice not in _BROWSER_EXES:
        return None
    roots = [os.environ.get(v) for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
    rel = {
        "Google Chrome": r"Google\Chrome\Application\chrome.exe",
        "Microsoft Edge": r"Microsoft\Edge\Application\msedge.exe",
        "Firefox": r"Mozilla Firefox\firefox.exe",
    }[choice]
    for root in filter(None, roots):
        candidate = Path(root) / rel
        if candidate.is_file():
            return str(candidate)
    return None


def open_url(url: str, browser_choice: str = "System default") -> None:
    safe = normalize_url(url)
    if not safe:
        raise ValueError(f"Refusing to open non-web URL: {url[:60]}")
    exe = _find_browser_exe(browser_choice)
    if exe:
        subprocess.Popen([exe, safe])  # list args, no shell
        return
    if not webbrowser.open(safe):
        raise OSError("No web browser could be opened")
