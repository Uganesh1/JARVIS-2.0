"""Pure-Python tests (no Qt needed):  pip install pytest  then  pytest"""
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from utils import asset_catalog, credits, envfile  # noqa: E402
from utils.content_bounds import FULL, union_box, zoom_layout  # noqa: E402


def test_credits_sealed_and_safe():
    assert credits.is_intact()
    assert credits.AUTHOR_NAME == "Cosmic Author"
    assert credits.safe_url("https://github.com/Uganesh1")
    assert credits.safe_url("http://github.com/x") == ""
    assert credits.safe_url("https://evil.example/github.com") == ""
    url, exact = credits.star_url()
    assert exact and url == credits.REPO_URL


def test_content_box_ignores_glow_and_sparkle():
    def px(x, y):
        if 20 <= x < 40 and 50 <= y < 90:
            return (255, 200, 200, 200)
        if (x, y) == (99, 0):
            return (255, 255, 255, 255)
        if 5 <= x < 95 and 5 <= y < 95:
            return (60, 40, 60, 90)
        return (0, 0, 0, 0)
    x, y, w, h = union_box([(100, 100, px)])
    assert 0.1 < x < 0.25 and 0.4 < y < 0.55 and w < 0.35 and h < 0.55
    assert union_box([(10, 10, lambda a, b: (0, 0, 0, 0))]) == FULL
    cw, ch = zoom_layout((100, 100), (0.2, 0.5, 0.25, 0.4), (200, 200))
    assert cw > 400 and ch > 400


def test_catalog_complete():
    cat = asset_catalog.catalog()
    assert sum(len(v) for v in cat.values()) == 71
    assert "fonts" in cat and "sounds" in cat


def test_reset_and_restore(tmp_path):
    assets, fonts, backup = tmp_path / "a", tmp_path / "f", tmp_path / "b"
    (assets / "sounds").mkdir(parents=True)
    (assets / "sounds" / "startup.wav").write_bytes(b"x")
    fonts.mkdir()
    (fonts / "Orbitron-Bold.ttf").write_bytes(b"x")
    folder, moved = asset_catalog.reset_all(assets, fonts, backup)
    assert moved == 2 and not (assets / "sounds" / "startup.wav").exists()
    assert asset_catalog.restore_reset(folder, assets, fonts) == 2
    assert (fonts / "Orbitron-Bold.ttf").exists()


def test_wav_check(tmp_path):
    good = tmp_path / "g.wav"
    with wave.open(str(good), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(8000), w.writeframes(b"\0\0" * 50)
    bad = tmp_path / "b.wav"
    bad.write_bytes(b"junk")
    assert asset_catalog.check_wav(good) is None
    assert asset_catalog.check_wav(bad)


def test_envfile_roundtrip(tmp_path):
    env = tmp_path / ".env"
    envfile.save_env_value("GEMINI_API_KEY", "AIza" + "x" * 30, env)
    assert "GEMINI_API_KEY" in env.read_text()
    envfile.remove_env_value("GEMINI_API_KEY", env)
    assert "GEMINI_API_KEY=AIza" not in env.read_text()
