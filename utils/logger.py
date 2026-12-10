"""Centralised logging with secret redaction."""
from __future__ import annotations

import logging
import os
import re
import sys
import threading
from logging.handlers import RotatingFileHandler

from utils.paths import LOGS_DIR

ROOT_NAME = "jarvis"
_configured = False


class RedactFilter(logging.Filter):
    """Removes API keys / bearer tokens from every log record."""

    _patterns = [
        re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
        re.compile(r"xai-[0-9A-Za-z]{20,}"),
        re.compile(r"gsk_[0-9A-Za-z]{20,}"),
        re.compile(r"(?i)(api[_-]?key|authorization|token)([\"'=:\s]+)([^\s\"',}]{6,})"),
        re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-~+/]{6,}"),
    ]
    _secrets: set[str] = set()

    @classmethod
    def register(cls, secret: str | None) -> None:
        if secret and len(secret) >= 8:
            cls._secrets.add(secret)

    def redact(self, text: str) -> str:
        for secret in self._secrets:
            text = text.replace(secret, "***")
        for pattern in self._patterns[:3]:
            text = pattern.sub("***", text)
        text = self._patterns[4].sub(r"\1***", text)           # "Bearer <token>"
        return self._patterns[3].sub(r"\1\2***", text)

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
            cleaned = self.redact(message)
            if cleaned != message:
                record.msg, record.args = cleaned, ()
        except Exception:  # never let logging break the app
            pass
        return True


def register_secret(secret: str | None) -> None:
    RedactFilter.register(secret)


def setup_logging() -> logging.Logger:
    global _configured
    logger = logging.getLogger(ROOT_NAME)
    if _configured:
        return logger
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    level = logging.DEBUG if os.environ.get("JARVIS_DEBUG") == "1" else logging.INFO
    logger.setLevel(level)
    fmt = logging.Formatter("%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
                            "%Y-%m-%d %H:%M:%S")
    redact = RedactFilter()

    file_handler = RotatingFileHandler(LOGS_DIR / "jarvis.log", maxBytes=1_000_000,
                                       backupCount=3, encoding="utf-8")
    file_handler.setFormatter(fmt)
    file_handler.addFilter(redact)
    logger.addHandler(file_handler)

    if sys.stderr is not None:
        console = logging.StreamHandler(sys.stderr)
        console.setFormatter(fmt)
        console.addFilter(redact)
        logger.addHandler(console)

    def _excepthook(exc_type, exc, tb):
        logger.critical("Uncaught exception", exc_info=(exc_type, exc, tb))

    def _thread_hook(args):
        logger.critical("Uncaught exception in thread %s", args.thread.name if args.thread else "?",
                        exc_info=(args.exc_type, args.exc_value, args.exc_traceback))

    sys.excepthook = _excepthook
    threading.excepthook = _thread_hook
    # urllib3/requests can print URLs; keep them quiet.
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    _configured = True
    logger.info("Logging initialised (level=%s, dir=%s)", logging.getLevelName(level), LOGS_DIR)
    return logger


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"{ROOT_NAME}.{name}")
