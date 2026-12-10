"""Reading and writing the user's .env file (API keys). Pure Python, no Qt.

Keys are stored per user: next to main.py when running from source, and in
%APPDATA%\\JARVIS when running as an installed app (the program folder is read-only there).
Values are never logged.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from utils.logger import get_logger, register_secret
from utils.paths import ENV_FILE

log = get_logger("env")

SECRET_ENV_KEYS = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GROK_API_KEY", "XAI_API_KEY",
                   "GROQ_API_KEY")
_KEY_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
_HEADER = ("# J.A.R.V.I.S settings: API keys.\n"
           "# Keep this file private. Never share it or upload it anywhere.\n")


def _register_secrets() -> None:
    for key in SECRET_ENV_KEYS:
        register_secret(os.environ.get(key))


def _parse_line(raw: str) -> tuple[str, str] | None:
    line = raw.strip()
    if not line or line.startswith("#") or "=" not in line:
        return None
    key, _, value = line.partition("=")
    key = key.strip().removeprefix("export ").strip()
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1]
    elif " #" in value:
        value = value.split(" #", 1)[0].strip()
    return (key, value) if key else None


def load_env(path: Path = ENV_FILE, override: bool = False) -> bool:
    """Tiny .env parser (KEY=VALUE, # comments, optional quotes). Returns True if a file was read."""
    if not path.is_file():
        log.info("No .env file at %s yet (keys can be added in Settings)", path)
        _register_secrets()
        return False
    try:
        for raw in path.read_text(encoding="utf-8-sig").splitlines():
            parsed = _parse_line(raw)
            if parsed is None:
                continue
            key, value = parsed
            if override or key not in os.environ or not os.environ[key]:
                os.environ[key] = value
    except OSError as exc:
        log.error("Could not read .env: %s", exc)
        return False
    _register_secrets()
    log.info("Loaded environment from %s", path.name)
    return True


def _format_value(value: str) -> str:
    if any(ch.isspace() for ch in value) or "#" in value:
        return '"' + value + '"'
    return value


def _write_atomic(path: Path, lines: list[str], new_file: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = ("\n".join(lines) + "\n") if lines else ""
    if new_file:
        text = _HEADER + text
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)                 # best effort (mostly meaningful on non-Windows)
    except OSError:
        pass
    os.replace(tmp, path)


def _rewrite(path: Path, key: str, value: str | None) -> None:
    """Set (value) or delete (None) one KEY, preserving every other line."""
    existed = path.is_file()
    lines = path.read_text(encoding="utf-8-sig").splitlines() if existed else []
    out: list[str] = []
    done = False
    for raw in lines:
        parsed = _parse_line(raw)
        if parsed is not None and parsed[0] == key:
            if value is not None and not done:
                out.append(f"{key}={_format_value(value)}")
            done = True
            continue                          # drops the old line and any duplicates
        out.append(raw)
    if value is not None and not done:
        out.append(f"{key}={_format_value(value)}")
    _write_atomic(path, out, new_file=not existed)


def save_env_value(key: str, value: str, path: Path = ENV_FILE) -> None:
    """Persist KEY=value in the .env file and apply it to this process immediately."""
    if not _KEY_NAME_RE.match(key):
        raise ValueError(f"Invalid setting name: {key!r}")
    value = value.strip()
    if not value:
        raise ValueError("The value is empty")
    if any(ch in value for ch in "\r\n\0\"'"):
        raise ValueError("The key contains characters that are not allowed (line breaks or quotes)")
    _rewrite(path, key, value)
    os.environ[key] = value
    register_secret(value)
    log.info("Saved %s to %s (value hidden)", key, path.name)


def remove_env_value(key: str, path: Path = ENV_FILE) -> None:
    if not _KEY_NAME_RE.match(key):
        raise ValueError(f"Invalid setting name: {key!r}")
    if path.is_file():
        _rewrite(path, key, None)
    os.environ.pop(key, None)
    log.info("Removed %s", key)


def mask_key(value: str) -> str:
    """Never reveal a key: show only the last four characters."""
    value = value.strip()
    return f"saved, ends …{value[-4:]}" if len(value) >= 12 else "saved"
