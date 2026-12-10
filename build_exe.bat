@echo off
setlocal
cd /d "%~dp0"
echo.
echo ============================================
echo   J.A.R.V.I.S V2.0 - build installer
echo ============================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [1/5] Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 goto :fail
) else (
    echo [1/5] Using existing virtual environment.
)

call ".venv\Scripts\activate.bat"
echo [2/5] Installing requirements...
python -m pip install --upgrade pip >nul
pip install -r requirements.txt -r requirements-build.txt
if errorlevel 1 goto :fail

echo [3/5] Creating the application icon...
python tools\update_credits_digest.py
python tools\make_icon.py

echo [4/5] Building JARVIS.exe with PyInstaller (takes a few minutes)...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
pyinstaller --noconfirm --clean JARVIS.spec
if errorlevel 1 goto :fail
echo       OK: dist\JARVIS\JARVIS.exe

echo [5/5] Building the setup installer with Inno Setup...
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" goto :have_iscc
echo.
echo   Inno Setup 6 was not found, so only the app folder was built.
echo   Install it from https://jrsoftware.org/isdl.php and run this file again.
echo   You can already test:  dist\JARVIS\JARVIS.exe
goto :end

:have_iscc
"%ISCC%" installer.iss
if errorlevel 1 goto :fail
echo.
echo ============================================
echo   DONE!  Send this file to your friend:
echo   installer_output\JARVIS_Setup_2.0.0.exe
echo ============================================
goto :end

:fail
echo.
echo *** BUILD FAILED - scroll up to read the error message. ***
exit /b 1

:end
endlocal
