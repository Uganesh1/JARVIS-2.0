"""Developer credits. Compiled into the program: there is no external file, setting or .env entry for them.

Edit ONLY the four marked values below, then run:   python tools/update_credits_digest.py
(build_exe.bat does this automatically before every build).
If anyone changes these values in a distributed copy without updating the digest, the Developer page
shows a "modified build" warning.
"""
from __future__ import annotations

import hashlib
from urllib.parse import urlparse

AUTHOR_NAME = "Cosmic Author"
TAGLINE = "Designer & developer of J.A.R.V.I.S"
GITHUB_URL = "https://github.com/Uganesh1"          # the ONLY contact shown in the app

# Repository people are asked to star
REPO_URL = "https://github.com/Uganesh1/JARVIS-2.0"
# >>> PASTE HERE: your Instagram profile link, e.g. "https://www.instagram.com/yourname"
INSTAGRAM_URL = ""

# Written by tools/update_credits_digest.py. Do not edit by hand.
_DIGEST = "156b3505c5baa6911c83c542b1d6eaf6d60fd9fec4c6acd02de079ad22d32e42"

_ALLOWED_HOSTS = {"github.com", "www.github.com", "instagram.com", "www.instagram.com"}


def _compute(name: str, tagline: str, github: str, repo: str, insta: str) -> str:
    blob = "\x1f".join(("jarvis-credits-v1", name, tagline, github, repo, insta))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def current_digest() -> str:
    return _compute(AUTHOR_NAME, TAGLINE, GITHUB_URL, REPO_URL, INSTAGRAM_URL)


def is_intact() -> bool:
    """False when the credits were edited without regenerating the digest."""
    return bool(_DIGEST) and current_digest() == _DIGEST


def safe_url(url: str) -> str:
    """Return the URL only if it is https on github.com / instagram.com, otherwise ''."""
    try:
        parts = urlparse((url or "").strip())
    except ValueError:
        return ""
    if parts.scheme == "https" and (parts.hostname or "").lower() in _ALLOWED_HOSTS:
        return parts.geturl()
    return ""


def star_url() -> tuple[str, bool]:
    """(url, is_exact_repo). Falls back to the GitHub profile's repository list until REPO_URL is set."""
    repo = safe_url(REPO_URL)
    if repo:
        return repo, True
    return safe_url(GITHUB_URL).rstrip("/") + "?tab=repositories", False
