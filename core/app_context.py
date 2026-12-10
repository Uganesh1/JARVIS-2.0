"""Shared service container handed to every widget (no global singletons)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class AppContext:
    config: Any = None
    theme: Any = None
    assets: Any = None
    events: Any = None
    anim: Any = None
    audio: Any = None
    pool: Any = None
    monitor: Any = None
    weather: Any = None
    music: Any = None
    speech: Any = None
    ai: Any = None
    controller: Any = None
    catalog: Any = None
    scale: float = 1.0
