"""Web-search URL builders (the actual opening goes through application_launcher.open_url)."""
from __future__ import annotations

from urllib.parse import quote_plus

ENGINES = {
    "google": "https://www.google.com/search?q={q}",
    "youtube": "https://www.youtube.com/results?search_query={q}",
    "maps": "https://www.google.com/maps/search/{q}",
    "wikipedia": "https://en.wikipedia.org/w/index.php?search={q}",
}


def search_url(query: str, engine: str = "google") -> str:
    template = ENGINES.get(engine, ENGINES["google"])
    return template.format(q=quote_plus(query.strip()[:200]))


def parse_target(target: str) -> tuple[str, str]:
    """'youtube:lofi beats' -> ('youtube', 'lofi beats'); plain text -> ('google', text)."""
    head, sep, tail = target.partition(":")
    if sep and head.strip().lower() in ENGINES:
        return head.strip().lower(), tail.strip()
    return "google", target.strip()
