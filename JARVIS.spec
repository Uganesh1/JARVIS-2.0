# -*- mode: python ; coding: utf-8 -*-
# PyInstaller build recipe for J.A.R.V.I.S V2.0  (run via build_exe.bat)
#
# IMPORTANT: only assets/, fonts/ and styles/ are bundled. Your .env, settings.ini and logs are
# NEVER included, so API keys cannot leak into the installer.
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH)

datas = [
    (str(ROOT / "assets"), "assets"),
    (str(ROOT / "fonts"), "fonts"),
    (str(ROOT / "styles"), "styles"),
]
datas += collect_data_files("speech_recognition")   # bundled FLAC converter used for speech upload
datas += collect_data_files("certifi")              # HTTPS certificates for requests / edge-tts

hiddenimports = []
for package in ("pyttsx3", "edge_tts", "speech_recognition"):
    hiddenimports += collect_submodules(package)
hiddenimports += ["pythoncom", "pywintypes", "comtypes", "comtypes.client", "win32com.client"]

icon_file = ROOT / "assets" / "logo" / "jarvis_icon.ico"

a = Analysis(
    ["main.py"],
    pathex=[str(ROOT)],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "matplotlib", "scipy", "pandas", "PIL.ImageTk", "unittest", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="JARVIS",
    console=False,                      # no black terminal window
    icon=str(icon_file) if icon_file.is_file() else None,
    upx=False,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="JARVIS",
)
