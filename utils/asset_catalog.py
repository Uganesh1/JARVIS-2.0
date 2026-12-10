"""Pure helpers describing the expected asset files, grouped by section (no Qt)."""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from utils.constants import EXPECTED_ASSETS, EXPECTED_FONTS

SECTION_ORDER = ["backgrounds", "logo", "holograms", "characters", "earth", "icons", "panels",
                 "animations", "effects", "sounds", "fonts"]
SECTION_TITLES = {
    "backgrounds": "Backgrounds", "logo": "Logo", "holograms": "AI core & holograms",
    "characters": "Robot character", "earth": "Earth globe", "icons": "Icons", "panels": "Panel frames",
    "animations": "Animations", "effects": "Glow & effects", "sounds": "Sounds", "fonts": "Fonts",
}
MAX_BYTES = 60 * 1024 * 1024


def kind_of(rel: str) -> str:
    ext = Path(rel).suffix.lower()
    return {".gif": "gif", ".svg": "svg", ".wav": "sound", ".ttf": "font", ".otf": "font"}.get(ext, "image")


def title_of(rel: str) -> str:
    return Path(rel).stem.replace("_", " ").replace("-", " ").title()


def catalog() -> dict[str, list[str]]:
    """section -> list of expected relative paths (fonts are listed as 'fonts/<file>')."""
    out: dict[str, list[str]] = {name: [] for name in SECTION_ORDER}
    for rel in EXPECTED_ASSETS:
        out.setdefault(rel.split("/", 1)[0], []).append(rel)
    out["fonts"] = [f"fonts/{name}" for name in EXPECTED_FONTS]
    return {k: v for k, v in out.items() if v}


def accepted_extensions(rel: str) -> tuple[str, ...]:
    """Extensions a user may pick for this slot (images are converted to the slot's own format)."""
    kind = kind_of(rel)
    return {"image": (".png", ".jpg", ".jpeg", ".webp", ".bmp"), "gif": (".gif",), "svg": (".svg",),
            "sound": (".wav",), "font": (".ttf", ".otf")}[kind]


def dialog_filter(rel: str) -> str:
    exts = " ".join("*" + e for e in accepted_extensions(rel))
    label = {"image": "Images", "gif": "GIF animation", "svg": "SVG icon", "sound": "WAV sound",
             "font": "Font"}[kind_of(rel)]
    return f"{label} ({exts})"


def check_wav(path: Path) -> str | None:
    """None if `path` is a plain PCM WAV that Qt can play, otherwise a readable reason."""
    import wave
    try:
        with wave.open(str(path), "rb") as w:
            if w.getnframes() <= 0:
                return "The sound file is empty."
    except (wave.Error, EOFError):
        return "Not a valid WAV file (use an uncompressed PCM .wav)."
    except OSError as exc:
        return f"Cannot read file: {exc}"
    return None


def move_to_backup(path: Path, backup_dir: Path, label: str) -> Path | None:
    """Move an existing file into the backup folder instead of deleting it. Returns the new location."""
    if not path.is_file():
        return None
    backup_dir.mkdir(parents=True, exist_ok=True)
    target = backup_dir / f"{time.strftime('%Y%m%d-%H%M%S')}_{label.replace('/', '_')}"
    shutil.move(str(path), str(target))
    return target


def reset_all(assets_dir: Path, fonts_dir: Path, backup_root: Path) -> tuple[Path | None, int]:
    """Move every catalogued file the user has into backup_root/reset_<time>/ (keeping its sub-folder),
    so the built-in defaults are used again. Returns (backup folder or None, number of files moved)."""
    stamp = backup_root / f"reset_{time.strftime('%Y%m%d-%H%M%S')}"
    moved = 0
    for rels in catalog().values():
        for rel in rels:
            if rel.startswith("fonts/"):
                src, dst = fonts_dir / Path(rel).name, stamp / "fonts" / Path(rel).name
            else:
                src, dst = assets_dir.joinpath(*rel.split("/")), stamp / "assets" / Path(*rel.split("/"))
            if src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dst))
                moved += 1
    return (stamp if moved else None), moved


def latest_reset(backup_root: Path) -> Path | None:
    folders = sorted(p for p in backup_root.glob("reset_*") if p.is_dir()) if backup_root.is_dir() else []
    return folders[-1] if folders else None


def restore_reset(folder: Path, assets_dir: Path, fonts_dir: Path) -> int:
    """Put a reset backup back. Slots that were filled again since then are left untouched."""
    restored = 0
    for sub, target in (("assets", assets_dir), ("fonts", fonts_dir)):
        base = folder / sub
        if not base.is_dir():
            continue
        for src in [p for p in base.rglob("*") if p.is_file()]:
            dst = target / src.relative_to(base)
            if dst.exists():
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            restored += 1
    return restored
