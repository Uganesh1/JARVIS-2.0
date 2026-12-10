# How to make the J.A.R.V.I.S installer (and give it to a friend)

Result: **one file, `JARVIS_Setup_2.0.0.exe`**. Your friend double-clicks it, JARVIS installs, opens
on the Settings page, he pastes his own free API key, and it works. No Python, no terminal.

You build it **once, on your Windows PC**.

---

## Part A: One-time setup on your PC

1. **Python 3.12 or 3.13 (64-bit)** from https://www.python.org/downloads/.
   On the first installer screen tick **"Add python.exe to PATH"**.
2. **Inno Setup 6** (free) from https://jrsoftware.org/isdl.php. Use version 6.3 or newer and install it with
   the default options. It turns the app folder into a single Setup.exe.
3. Make sure **all your final files are in place** inside the project folder: `assets/…`, `fonts/…`.
   Whatever is in these folders gets bundled. Missing files are fine (built-in fallbacks), but your friend only
   sees what you ship.
4. Test once from source: open Command Prompt in the project folder and run `python main.py`
   (after `pip install -r requirements.txt`). If it works, the installer will too.

## Part B: Build the installer

1. **Delete or ignore your own keys:** the build never copies `.env`, but double-check at the end (step 4).
2. In the project folder, **double-click `build_exe.bat`**. It does everything:
   1. creates a private virtual environment (`.venv`),
   2. installs the requirements + PyInstaller,
   3. makes `jarvis_icon.ico` from your `jarvis_icon.png`,
   4. builds `dist\JARVIS\JARVIS.exe`,
   5. runs Inno Setup to create `installer_output\JARVIS_Setup_2.0.0.exe`.

   The first run downloads packages and takes roughly 5–15 minutes. Later runs are faster.
3. **Test the app folder first:** run `dist\JARVIS\JARVIS.exe`. It should open exactly like `python main.py`.
   When it runs from `dist`, it stores settings, keys and logs in `%APPDATA%\JARVIS`
   (press **Win+R**, type `%APPDATA%\JARVIS`, Enter).
4. **Confirm no secrets were bundled.** In Command Prompt, in the project folder:
   ```bat
   dir /s /b dist\*.env dist\settings.ini installer_output
   ```
   Only `installer_output` should be listed; no `.env` or `settings.ini` under `dist`.
5. **Test the installer on a clean machine** if you can: another laptop, or **Windows Sandbox**
   (Windows 11 Pro: *Turn Windows features on or off → Windows Sandbox*). Copy the Setup.exe in, install,
   and walk through Part C yourself. This catches anything that only works on your PC.

If you don't have Inno Setup, the build still produces `dist\JARVIS\`. You can zip that folder and send it;
your friend extracts it and runs `JARVIS.exe`, but there is no Start-menu shortcut or uninstaller.

## Part C: What your friend does

1. Double-click **JARVIS_Setup_2.0.0.exe**.
2. Windows may show a blue **"Windows protected your PC"** box, because the installer isn't digitally signed
   (a certificate costs money). Click **More info → Run anyway**. Tell him this beforehand.
3. Click **Next → Install → Finish** (keep "Launch J.A.R.V.I.S" ticked). No admin password is needed.
4. JARVIS starts and **opens the Settings page**. Under **AI PROVIDERS**:
   - click **Get free key** next to *Gemini API key* (opens Google AI Studio), sign in, create a key, copy it;
   - paste it in the box, press **Save keys**. JARVIS tests it automatically and shows **OK**.
   - (Optional) do the same for Grok/Groq.
5. Allow the microphone if Windows asks (Settings → Privacy & security → Microphone), pick his mic in
   **Voice input**, set **Your name** and **City**, and enjoy.

Each person uses **his own keys** (free tiers have per-key limits). Your keys never leave your PC.

## Part D: Releasing updates

1. Change the version in **two places**: `utils/constants.py` (`APP_VERSION`) and `installer.iss`
   (`#define AppVersion`).
2. Run `build_exe.bat` again and send the new Setup.exe.
3. Your friend simply runs it over the old version: his keys and settings are kept (they live in `%APPDATA%\JARVIS`).

## Uninstalling

*Settings → Apps → J.A.R.V.I.S → Uninstall.* The uninstaller asks whether to also delete saved settings and
API keys.

## Troubleshooting

| Problem | What to do |
|---|---|
| `build_exe.bat` says Python not found | Reinstall Python with **Add to PATH** ticked, then open a new window. |
| Build error `No module named …` when running the built app | Add that module name to `hiddenimports` in `JARVIS.spec`, rebuild. |
| Antivirus flags the Setup.exe | Common for unsigned PyInstaller apps. Submit it as a false positive to the vendor (Microsoft Defender: https://www.microsoft.com/wdsi/filesubmission), or buy a code-signing certificate. |
| Installed app has no voice / no spoken replies | Read `%APPDATA%\JARVIS\logs\jarvis.log` (Settings → AI providers → **Open data folder**). |
| App icon is the default one | Make sure `assets\logo\jarvis_icon.png` exists before building. |
| Installer is large | Normal: it contains the Qt runtime and your GIF assets. Compress/trim big GIFs to shrink it. |

## Where things live

| | From source (`python main.py`) | Installed app |
|---|---|---|
| Program + assets | project folder | `%LOCALAPPDATA%\Programs\JARVIS` |
| Settings, API keys, logs | project folder | `%APPDATA%\JARVIS` |

API keys are stored as plain text in `%APPDATA%\JARVIS\.env`, a private per-user folder, and are never written to
the logs or the settings file.

## Developer page (Cosmic Author) and protecting it

The **Developer** tab shows the author name, the GitHub contact and a "Star the repository" button. Everything
comes from one file, `utils/credits.py`:

1. `REPO_URL` is already set to https://github.com/Uganesh1/JARVIS-2.0 (the star button opens it). Paste your
   Instagram link into `INSTAGRAM_URL` (marked `PASTE HERE`); the button only appears once it is filled in.
2. `build_exe.bat` re-seals the file automatically (`tools\update_credits_digest.py`). If you run from source,
   run that script yourself after editing.

How it is protected (and the honest limits):
* The credits are **not** in settings, `.env`, or any editable data file; the friend's installer contains them only
  as compiled code inside `JARVIS.exe`, so they cannot be changed with Notepad.
* A SHA-256 seal detects edits; a modified copy shows a "credits were modified" warning on the Developer page.
* Links must be `https` on github.com / instagram.com, anything else is ignored.
* No Python program can be made 100% tamper-proof: someone determined who has the **source code** can edit it.
  So send friends the installer only, never the source folder.

## Assets tab (changing artwork, sounds and fonts later)

The **Assets** tab lists every image, GIF, sound and font section by section, marks which ones are provided, and
lets anyone add or replace a file (the old one goes to a backups folder). **Reset/Remove** restores one file and **Reset all to default** restores everything to the built-in defaults; **Undo last reset** brings the files back.
In the installed app, files a user adds are stored in `%APPDATA%\JARVIS\assets` and `%APPDATA%\JARVIS\fonts`, so they
survive updates and override the bundled ones. Fonts keep their role by file name (Orbitron = titles,
Rajdhani = UI, Exo2 = body), so a replacement font works whatever family it carries.
