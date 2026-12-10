"""Create assets/logo/jarvis_icon.ico from jarvis_icon.png (or jarvis_logo.png) for the .exe/installer.

Run automatically by build_exe.bat. Safe to run repeatedly; skips quietly if no PNG is available.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
LOGO_DIR = ROOT / "assets" / "logo"
SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def main() -> int:
    source = next((p for p in (LOGO_DIR / "jarvis_icon.png", LOGO_DIR / "jarvis_logo.png") if p.is_file()), None)
    if source is None:
        print("No jarvis_icon.png / jarvis_logo.png found - building without a custom icon.")
        return 0
    try:
        from PIL import Image
    except ImportError:
        print("Pillow is not installed - building without a custom icon (pip install pillow).")
        return 0
    image = Image.open(source).convert("RGBA")
    side = max(image.size)                       # centre on a square transparent canvas (no stretching)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(image, ((side - image.width) // 2, (side - image.height) // 2))
    target = LOGO_DIR / "jarvis_icon.ico"
    canvas.save(target, format="ICO", sizes=SIZES)
    print(f"Icon written: {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
