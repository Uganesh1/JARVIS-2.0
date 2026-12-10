"""Validated desktop actions. Every action is allow-listed; no shell strings are ever built.

execute() runs on the GUI thread (all actions are quick and non-blocking). Destructive actions
(shutdown / restart / sleep) are confirmed by the AssistantController *before* reaching here.
"""
from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import psutil

from integrations import application_launcher as launcher
from integrations.command_router import ActionPlan
from integrations.web_search import parse_target, search_url
from utils.i18n import format_date, format_time, tr
from utils.logger import get_logger

log = get_logger("desktop")
IS_WINDOWS = sys.platform == "win32"
_NO_WINDOW = 0x08000000 if IS_WINDOWS else 0

VK_VOLUME_MUTE, VK_VOLUME_DOWN, VK_VOLUME_UP = 0xAD, 0xAE, 0xAF


@dataclass
class ActionResult:
    ok: bool
    message: str
    kind: str = "info"        # app | search | music | system | info | error
    activity: str = ""        # text for the Recent Activity feed


def _press_key(vk: int, times: int = 1) -> None:
    if not IS_WINDOWS:
        raise OSError("Volume keys are only supported on Windows")
    import ctypes
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    for _ in range(times):
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, 2, 0)


def _run(args: list[str]) -> None:
    if not IS_WINDOWS:
        raise OSError("Power actions are only supported on Windows")
    subprocess.Popen(args, creationflags=_NO_WINDOW)  # fixed list args, never shell=True


class DesktopControl:
    def __init__(self, config, music, installed_provider, snapshot_provider) -> None:
        self._config = config
        self._music = music
        self._installed = installed_provider        # () -> list[InstalledApp]
        self._snapshot = snapshot_provider          # () -> dict | None

    # ---------------------------------------------------------------------------------------------
    def execute(self, plan: ActionPlan) -> ActionResult:
        handler = getattr(self, f"_do_{plan.action}", None)
        if handler is None:
            return ActionResult(False, tr("unsupported", plan.lang), "error",
                                f"Unsupported action: {plan.action}")
        log.info("Executing action: %s", plan.describe())
        try:
            return handler(plan)
        except Exception as exc:  # noqa: BLE001 - report every failure to the user
            log.exception("Action %s failed", plan.action)
            return ActionResult(False, tr("failed", plan.lang, err=str(exc)[:90]), "error",
                                f"Could not run {plan.action.replace('_', ' ')}")

    def launch_installed_path(self, name: str, path: str, lang: str = "en") -> ActionResult:
        try:
            launcher.launch_installed(launcher.InstalledApp(name, path))
        except OSError as exc:
            log.warning("Could not launch %s: %s", name, exc)
            return ActionResult(False, tr("failed", lang, err=str(exc)[:90]), "error",
                                f"Could not open {name}")
        return ActionResult(True, tr("opened_app", lang, name=name), "app", f"Opened {name}")

    # -- apps / web / folders ---------------------------------------------------------------------
    def _do_open_app(self, plan: ActionPlan) -> ActionResult:
        requested = plan.target.strip()
        key = launcher.canonical_app(requested) or requested.lower()
        display = requested
        if key in launcher.BUILTIN_APPS:
            display, target = launcher.BUILTIN_APPS[key]
            try:
                launcher.launch_target(target)
                return ActionResult(True, tr("opened_app", plan.lang, name=display), "app",
                                    f"Opened {display}")
            except OSError as exc:
                log.info("Built-in launch of %s failed (%s); trying Start Menu", target, exc)
        match = launcher.find_installed(display, self._installed())
        if match:
            launcher.launch_installed(match)
            return ActionResult(True, tr("opened_app", plan.lang, name=match.name), "app",
                                f"Opened {match.name}")
        return ActionResult(False, tr("not_found", plan.lang, name=requested), "error",
                            f"App not found: {requested}")

    def _do_open_website(self, plan: ActionPlan) -> ActionResult:
        target = plan.target.strip()
        site = launcher.canonical_site(target)
        if site:
            name, url = launcher.SITES[site]
        else:
            url = launcher.normalize_url(target)
            name = target
            if not url:
                return ActionResult(False, tr("not_found", plan.lang, name=target), "error",
                                    f"Website not recognised: {target[:40]}")
        launcher.open_url(url, self._config.get_str("browser/default"))
        return ActionResult(True, tr("opened_site", plan.lang, name=name), "app", f"Opened {name}")

    def _do_web_search(self, plan: ActionPlan) -> ActionResult:
        engine, query = parse_target(plan.target)
        if not query:
            return self._do_open_website(ActionPlan("open_website", engine, lang=plan.lang))
        launcher.open_url(search_url(query, engine), self._config.get_str("browser/default"))
        return ActionResult(True, tr("searching", plan.lang, q=query), "search",
                            f"Search completed: {query[:50]}")

    def _do_open_folder(self, plan: ActionPlan) -> ActionResult:
        name = plan.target.strip().lower()
        folders = launcher.known_folders()
        if name in launcher.FOLDER_ALIASES:
            path = folders[launcher.FOLDER_ALIASES[name]]
        elif name in ("", "default", "configured", "my folder"):
            path = Path(self._config.get_str("paths/folder") or Path.home())
        else:
            return ActionResult(False, tr("not_found", plan.lang, name=plan.target), "error",
                                f"Folder not allowed: {plan.target[:40]}")
        if not path.is_dir():
            return ActionResult(False, tr("not_found", plan.lang, name=str(path)), "error",
                                f"Folder missing: {path}")
        launcher.open_path(path)
        return ActionResult(True, tr("opened_folder", plan.lang, name=path.name or str(path)),
                            "app", f"Opened folder {path.name or path}")

    # -- music ----------------------------------------------------------------------------------------
    def _do_play_music(self, plan: ActionPlan) -> ActionResult:
        query = plan.target.strip()
        browser = self._config.get_str("browser/default")
        track = self._music.play_library(query)
        if track:
            return ActionResult(True, tr("playing_music", plan.lang, name=track), "music",
                                f"Playing {track}")
        if query:
            launcher.open_url(search_url(f"{query} song", "youtube"), browser)
            return ActionResult(True, tr("playing_query", plan.lang, q=query), "music",
                                f"Searching YouTube for {query[:40]}")
        launcher.open_url("https://music.youtube.com", browser)
        return ActionResult(True, tr("music_empty", plan.lang, path=self._music.folder), "music",
                            "Opened YouTube Music (no local music found)")

    def _music_control(self, plan: ActionPlan, method: str, key: str) -> ActionResult:
        if not getattr(self._music, method)():
            return ActionResult(True, tr("music_nothing", plan.lang), "info", "No music playing")
        return ActionResult(True, tr(key, plan.lang), "music", tr(key, "en"))

    def _do_music_pause(self, plan: ActionPlan) -> ActionResult:
        return self._music_control(plan, "pause", "music_paused")

    def _do_music_resume(self, plan: ActionPlan) -> ActionResult:
        return self._music_control(plan, "resume", "music_resumed")

    def _do_music_next(self, plan: ActionPlan) -> ActionResult:
        return self._music_control(plan, "next_track", "music_next")

    def _do_music_stop(self, plan: ActionPlan) -> ActionResult:
        return self._music_control(plan, "stop", "music_stopped")

    # -- information ---------------------------------------------------------------------------------
    def _do_time(self, plan: ActionPlan) -> ActionResult:
        return ActionResult(True, tr("time_is", plan.lang, t=format_time()), "info", "Told the time")

    def _do_date(self, plan: ActionPlan) -> ActionResult:
        return ActionResult(True, tr("date_is", plan.lang, d=format_date()), "info", "Told the date")

    def _do_system_info(self, plan: ActionPlan) -> ActionResult:
        snap = self._snapshot() or {}
        cpu = snap.get("cpu", psutil.cpu_percent(interval=0.2))
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage(snap.get("disk_path", "/"))
        parts = [f"CPU {cpu:.0f}%", f"RAM {mem.percent:.0f}% of {mem.total / 2**30:.1f} GB",
                 f"Disk {disk.percent:.0f}% of {disk.total / 2**30:.0f} GB"]
        battery = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
        if battery:
            parts.append(f"Battery {battery.percent:.0f}%"
                         f"{' (charging)' if battery.power_plugged else ''}")
        return ActionResult(True, ", ".join(parts) + ".", "system", "System information read")

    # -- system control ------------------------------------------------------------------------------
    def _do_volume_up(self, plan: ActionPlan) -> ActionResult:
        _press_key(VK_VOLUME_UP, 5)
        return ActionResult(True, tr("volume_up", plan.lang), "system", "Volume increased")

    def _do_volume_down(self, plan: ActionPlan) -> ActionResult:
        _press_key(VK_VOLUME_DOWN, 5)
        return ActionResult(True, tr("volume_down", plan.lang), "system", "Volume decreased")

    def _do_mute(self, plan: ActionPlan) -> ActionResult:
        _press_key(VK_VOLUME_MUTE, 1)
        return ActionResult(True, tr("muted", plan.lang), "system", "Mute toggled")

    def _do_screenshot(self, plan: ActionPlan) -> ActionResult:
        from PySide6.QtGui import QGuiApplication
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            raise RuntimeError("No screen available")
        folder = Path.home() / "Pictures" / "JARVIS"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"screenshot_{datetime.now():%Y%m%d_%H%M%S}.png"
        if not screen.grabWindow(0).save(str(path), "PNG"):
            raise OSError("Could not save the screenshot")
        return ActionResult(True, tr("screenshot", plan.lang, path=str(path)), "system",
                            f"Screenshot saved: {path.name}")

    def _do_lock_screen(self, plan: ActionPlan) -> ActionResult:
        if not IS_WINDOWS:
            raise OSError("Locking is only supported on Windows")
        import ctypes
        ctypes.windll.user32.LockWorkStation()  # type: ignore[attr-defined]
        return ActionResult(True, tr("locked", plan.lang), "system", "Screen locked")

    def _do_shutdown(self, plan: ActionPlan) -> ActionResult:
        _run(["shutdown", "/s", "/t", "10"])
        return ActionResult(True, tr("shutdown_started", plan.lang), "system",
                            "Shutdown scheduled in 10 seconds")

    def _do_restart(self, plan: ActionPlan) -> ActionResult:
        _run(["shutdown", "/r", "/t", "10"])
        return ActionResult(True, tr("restart_started", plan.lang), "system",
                            "Restart scheduled in 10 seconds")

    def _do_sleep(self, plan: ActionPlan) -> ActionResult:
        _run(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
        return ActionResult(True, tr("sleep_started", plan.lang), "system", "Going to sleep")

    def _do_cancel_shutdown(self, plan: ActionPlan) -> ActionResult:
        _run(["shutdown", "/a"])
        return ActionResult(True, tr("shutdown_cancelled", plan.lang), "system",
                            "Shutdown cancelled")
