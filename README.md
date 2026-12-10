# J.A.R.V.I.S V2.0
**Just A Rather Very Intelligent System** – a futuristic personal AI desktop assistant for Windows, built with Python and PySide6.

Holographic AI core, live system gauges, voice control in **English, Tamil (தமிழ்) and Tanglish**, real desktop actions, and Gemini / Grok as the AI brain.

---

## 1. Install and run

Requires **Windows 10/11** and **Python 3.10 – 3.13**.

```bat
cd JARVIS
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

On first start JARVIS opens **Settings → AI providers**: paste your free Gemini and/or Grok key there and press **Save keys** (see section 2). Without any key JARVIS still opens apps, searches the web, plays music and controls the PC; only open conversation needs an AI key.

Want an installer for a friend? See **INSTALLER_GUIDE.md**.

## 2. AI providers (Gemini + Grok)

| Provider | Free key | `.env` variable |
|---|---|---|
| Google Gemini (primary) | https://aistudio.google.com/apikey | `GEMINI_API_KEY` |
| Grok (xAI) | https://console.x.ai | `GROK_API_KEY` |
| Groq (if your "grok" key starts with `gsk_`) | https://console.groq.com | `GROK_API_KEY` (auto-detected) |

* **Gemini** handles conversation, Tamil/Tanglish understanding, speech-to-text fallback and live web answers (Google Search grounding for news, scores, weather questions).
* **Grok** is the automatic fallback if Gemini is rate-limited or offline. Choose a preferred provider in **Settings → AI providers**.
* Model names change over time. Defaults are `gemini-flash-latest` and an auto-detected Grok model. If a call fails with a "model not found" error, set `GEMINI_MODEL` / `GROK_MODEL` in `.env` (or in Settings).
* **Add or change keys in the app:** Settings → AI providers → paste the key → **Save keys** (it tests the key right away). **Remove saved keys** deletes them. No file editing needed.
* Use **Settings → AI providers → Test connection** to verify both keys.
* Free tiers have rate limits. JARVIS shows a clear message when the quota is used up.
* Keys are saved in a private `.env` file (next to `main.py` when run from source, in `%APPDATA%\JARVIS` when installed): never in settings, source code or logs (they are redacted from logs). Advanced users can still edit that file or copy `.env.example`.

## 3. Microphone

1. Windows **Settings → Privacy & security → Microphone**: allow desktop apps to use the microphone.
2. Pick your microphone in **Settings → Voice input** (default: system default).
3. Click the big mic (or the hologram core, or press **Ctrl+Space**) and speak. Listening stops automatically after you pause.
4. For Tamil / Tanglish choose **Language → Auto** (uses Gemini transcription when a Gemini key is set).

Audio is processed in memory only and never saved to disk.

## 4. Things you can say or type

| English | Tanglish | Tamil |
|---|---|---|
| open chrome | chrome open pannu | குரோம் திற |
| search python tutorials | thedu best phones | |
| play despacito | paatu podu | |
| what time is it | time enna | நேரம் என்ன |
| volume up / mute | | |
| take a screenshot, lock the screen | | |
| open downloads folder | | |
| shutdown *(asks for confirmation)* | | |

Anything else goes to the AI ("who won the match today?", "explain RAM", "என்ன வானிலை?").

## 5. Keyboard shortcuts

`Ctrl+1…8` pages · `Ctrl+Space` microphone · `F11` full screen · `Esc` leave full screen

## 6. Assets

Place your files exactly as in the structure below; **missing files never crash the app**: each is logged once (with its expected path) and replaced by a built-in vector fallback. The **Assets** tab shows every file section by section (provided or not), lets you add or replace any image, GIF, sound or font at any time, and keeps the old file in a backups folder.

```
assets/{backgrounds,logo,holograms,characters,earth,icons,panels,animations,effects,sounds}
fonts/Orbitron-Bold.ttf  Rajdhani-Medium.ttf  Rajdhani-Bold.ttf  Exo2-Regular.ttf
```

Performance tuning for integrated graphics: **Settings → Appearance → Animation intensity**
(Low = 20 FPS and fewest GIF layers, Medium = 30 FPS, High = 60 FPS + animated background particles).

## 7. Project layout

```
main.py                    entry point
core/                      assistant_controller, assistant_state (state machine), event_manager,
                           animation_manager (one shared clock), asset_manager, workers
ui/                        main_window, dashboard, voice/tools/apps/settings/about pages, boot_overlay
ui/widgets/                hologram, gauges, voice visualizer + mic, activity feed, robot, earth, nav, header…
services/                  system_monitor, audio_service, notification_service, weather_service, music, app_catalog
integrations/              ai_service (Gemini/Grok), voice_recognition, speech_service (TTS),
                           command_router, desktop_control, application_launcher, web_search
utils/                     paths, config (QSettings + .env), logger, theme, i18n, startup
styles/theme.qss           global stylesheet
```

How a command flows: **voice/text → offline rule router (instant) → otherwise AI → validated ActionPlan → feature toggle check → confirmation if destructive → execute → speak**. Every blocking step runs on a worker thread; the UI only reacts to Qt signals.

## 8. Security design

* AI output can only select from a fixed **allow-list of actions**; it can never run shell commands, paths or code.
* Only `http(s)` URLs are opened; apps launch from a fixed built-in list or from Start-Menu shortcuts.
* **Shutdown / restart / sleep always ask for confirmation** (and shutdown can be cancelled with "cancel shutdown").
* Feature toggles really gate actions: Desktop Control, Application Launcher, Voice Chat, Smart Search, Voice Recognition.
* No recordings are stored; API keys are redacted from logs.

## 9. Logs, settings, troubleshooting

* Logs: `logs/jarvis.log` (rotating). Set environment variable `JARVIS_DEBUG=1` for verbose logs.
* Settings are saved automatically in `settings.ini` next to `main.py`.
* **Mic button says unavailable** → run `pip install -r requirements.txt` again and check the microphone privacy setting.
* **No spoken replies** → install `edge-tts` (online voices) or `pyttsx3` (offline); check *Voice Chat* is on.
* **Weather shows Offline** → needs internet (Open-Meteo, no key). Set your city in Settings.
* **Choppy animation** → lower the animation intensity.

Built by Cosmic Author. Om Muruga 🙏
