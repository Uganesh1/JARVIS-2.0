<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&height=240&color=0:020b1f,45:0a4d8c,100:00e5ff&text=J.A.R.V.I.S%202.0&fontColor=ffffff&fontSize=64&fontAlignY=38&desc=Just%20A%20Rather%20Very%20Intelligent%20System&descAlignY=60&descSize=20&animation=fadeIn" alt="J.A.R.V.I.S 2.0 banner" width="100%"/>

<a href="https://github.com/Uganesh1/JARVIS-2.0">
  <img src="https://readme-typing-svg.demolab.com?font=Orbitron&weight=700&size=22&duration=3200&pause=900&color=00E5FF&center=true&vCenter=true&width=760&lines=Your+futuristic+AI+desktop+assistant;Speaks+English%2C+%E0%AE%A4%E0%AE%AE%E0%AE%BF%E0%AE%B4%E0%AF%8D+%26+Tanglish;Powered+by+Google+Gemini+%2B+Grok;Holographic+HUD+%7C+Live+system+gauges+%7C+Real+PC+control" alt="Typing animation"/>
</a>

<br/>

<img src="https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D6?style=for-the-badge&logo=windows&logoColor=white" alt="Windows"/>
<img src="https://img.shields.io/badge/Python-3.10%20--%203.13-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
<img src="https://img.shields.io/badge/UI-PySide6%20(Qt%206)-41CD52?style=for-the-badge&logo=qt&logoColor=white" alt="PySide6"/>
<img src="https://img.shields.io/badge/AI-Gemini%20%2B%20Grok-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Gemini and Grok"/>
<img src="https://img.shields.io/badge/License-MIT-00E5FF?style=for-the-badge" alt="MIT"/>
<img src="https://hits.sh/github.com/Uganesh1/JARVIS-2.0.svg?style=for-the-badge&label=Visitors&color=00e5ff&labelColor=020b1f" alt="Visitors"/>

<br/><br/>

<img src="assets/earth/earth_rotation.gif" alt="Holographic Earth" height="170"/>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;
<img src="assets/characters/jarvis_robot_wave.gif" alt="JARVIS robot waving" height="170"/>

<br/>

**A holographic, voice-controlled AI assistant for Windows, built from scratch with Python and PySide6.**
<br/>
Talk to it, type to it, watch your PC's vitals live, and let it open apps, search the web, play music and control your computer.

<br/>

[**Quick start**](#-quick-start) &nbsp;•&nbsp; [**Features**](#-features) &nbsp;•&nbsp; [**Voice commands**](#-things-you-can-say) &nbsp;•&nbsp; [**Build an installer**](#-build-an-installer) &nbsp;•&nbsp; [**Security**](#-security-by-design)

</div>

---

## 🎬 See it in action

<div align="center">

<img src="docs/demo.gif" alt="J.A.R.V.I.S 2.0 live demo" width="92%"/>

<sub>The real application running: boot sequence, voice command, live gauges and page switching.</sub>

<br/><br/>

<img src="docs/screenshots/dashboard.png" alt="Home dashboard" width="95%"/>

<sub>Home dashboard: system gauges, AI feature toggles, quick actions, hologram core, voice panel, Earth and the JARVIS robot.</sub>

</div>

### 🖼️ Gallery

<table>
<tr>
<td width="50%"><img src="docs/screenshots/voice.png" alt="Voice page"/><br/><sub align="center"><b>Voice</b>: talk or type, see the conversation</sub></td>
<td width="50%"><img src="docs/screenshots/tools.png" alt="Tools page"/><br/><sub><b>Tools</b>: system information and one-click tools</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/settings.png" alt="Settings page"/><br/><sub><b>Settings</b>: paste your AI keys, voice, theme, size sliders</sub></td>
<td width="50%"><img src="docs/screenshots/assets.png" alt="Assets page"/><br/><sub><b>Assets</b>: replace or reset any artwork, sound or font</sub></td>
</tr>
</table>

---

## ✨ Features

<table>
<tr>
<td width="50%" valign="top">

### 🧠 Dual AI brain
- **Google Gemini** as the primary brain: conversation, Tamil / Tanglish understanding, speech-to-text fallback and live web answers.
- **Grok (xAI)** or **Groq** as an automatic fallback if Gemini is rate-limited or offline.
- Pick a preferred provider in Settings. Add or change keys in the app, no file editing.

### 🎙️ Voice in your language
- Speak **English,Tamil or Tanglish**.
- One click, **Ctrl + Space**, or the hologram core starts listening and it stops when you pause.
- Spoken replies with natural online voices (edge-tts) or offline Windows voices (pyttsx3).
- Audio is processed in memory and **never saved to disk**.

### ⚡ Instant offline commands
A rule-based router handles everyday commands in milliseconds without any AI call. Only open conversation goes to the AI.

</td>
<td width="50%" valign="top">

### 🖥️ Real desktop control
- Open apps and websites, search the web, play music.
- Volume, mute, screenshots, lock screen, open folders.
- **Shutdown / restart / sleep always ask for confirmation.**

### 📊 Live holographic HUD
- Animated hologram core, rotating Earth, waving robot companion with speech bubble.
- Real-time **CPU, RAM, disk and network** gauges, weather, clock and activity feed.
- Smooth page transitions, boot sequence, sound effects.

### 🧩 Make it yours
- **Assets tab**: see every image, GIF, sound and font section by section, replace any of them at any time, **reset to default** or undo.
- Themes, animation intensity (Low / Medium / High), globe and robot size sliders.
- Everything missing is drawn by built-in vector graphics, so the app always looks complete.

</td>
</tr>
</table>

---

## 🚀 Quick start

> **Requirements:** Windows 10 / 11 and Python 3.10 to 3.13 (64-bit).

```bat
git clone https://github.com/Uganesh1/JARVIS-2.0.git
cd JARVIS-2.0

python -m venv .venv
.venv\Scripts\activate

pip install -r requirements.txt
python main.py
```

On the first start JARVIS opens **Settings → AI providers**. Paste your free key and press **Save keys**. It tests the key right away.

### 🔑 Free AI keys

| Provider | Where to get a free key | Role |
|---|---|---|
| **Google Gemini** | <https://aistudio.google.com/apikey> | Primary brain |
| **Grok (xAI)** | <https://console.x.ai> | Fallback |
| **Groq** (keys start with `gsk_`) | <https://console.groq.com> | Fallback (detected automatically) |

Without any key JARVIS still opens apps, searches the web, plays music and controls the PC. Only open conversation needs a key.

> Keys are stored in a private `.env` file (next to `main.py`, or in `%APPDATA%\JARVIS` in the installed app). They are never written to settings, source code or logs.

---
## 🗣️ Things you can say

| English | Tanglish |
|---|---|
| `open chrome` | `chrome open pannu` |
| `search python tutorials` | `python tutorials thedu` |
| `play despacito` | `paatu podu` |
| `what time is it` | `time enna` |
| `volume up` / `mute` | |
| `take a screenshot` / `lock the screen` | |
| `open downloads folder` | |
| `shutdown` *(asks first)* | |

Anything else goes to the AI: *"who won the match today?"*, *"explain RAM"*, *"what's the weather?"*
---

## ⌨️ Keyboard shortcuts

| Keys | Action |
|---|---|
| `Ctrl` + `1` … `8` | Switch between the pages |
| `Ctrl` + `Space` | Start / stop the microphone |
| `F11` / `Esc` | Full screen / leave full screen |

---

## 🧭 The tabs

| Tab | What it does |
|---|---|
| 🏠 **Home** | Dashboard with gauges, quick actions, AI feature toggles, hologram, Earth and robot |
| 🎤 **Voice** | Conversation view with the microphone and text input |
| 🛠️ **Tools** | System information and one-click tools |
| 🧩 **Apps** | Browse and launch your installed applications |
| ⚙️ **Settings** | AI keys, voice, sound, appearance, startup, your name and city |
| ℹ️ **About** | Version, technology stack, AI provider status |
| 🖼️ **Assets** | See, add, replace or reset every artwork, sound and font |
| ⭐ **Developer** | About the author, GitHub contact and the star button |

---

## 🧬 How it works

```mermaid
flowchart LR
    A[🎙️ Voice or ⌨️ Text] --> B{Offline rule router}
    B -- understood --> E
    B -- not understood --> C[🧠 AI: Gemini, fallback Grok / Groq]
    C --> D[Validated action plan]
    D --> F{Feature toggle on?}
    F -- yes --> G{Destructive?}
    G -- yes --> H[Ask for confirmation]
    G -- no --> E
    H --> E[⚡ Execute action]
    E --> I[🔊 Speak the result]
```

Every blocking step runs on a worker thread, and the interface only reacts to Qt signals, so the UI stays smooth.

---

## 🔒 Security by design

- The AI can only choose from a **fixed allow-list of actions**. It can never run shell commands, paths or code.
- Only `http(s)` links are opened. Apps start from a built-in list or from Start Menu shortcuts.
- **Shutdown, restart and sleep always ask for confirmation**, and a shutdown can be cancelled by saying "cancel shutdown".
- Feature toggles really gate actions: Desktop Control, Application Launcher, Voice Chat, Smart Search, Voice Recognition.
- API keys are redacted from logs, and no recordings are stored.

---

## 📦 Build an installer

Make one `JARVIS_Setup_2.0.0.exe` that a friend can install and then paste his own free key.

1. Install **Python 3.12 / 3.13** and **[Inno Setup 6](https://jrsoftware.org/isdl.php)**.
2. Put your final `assets/` and `fonts/` in the project folder.
3. Double-click **`build_exe.bat`**.
4. Your installer appears in `installer_output\`.

Your `.env`, `settings.ini` and logs are **never** bundled. Full step-by-step guide: [`INSTALLER_GUIDE.md`](INSTALLER_GUIDE.md).

---

## 🗂️ Project structure

```text
JARVIS-2.0/
├── main.py                 entry point
├── core/                   controller, state machine, animation clock, asset manager, workers
├── ui/                     main window, dashboard, pages (voice, tools, apps, settings, about, assets, developer)
│   └── widgets/            hologram, gauges, visualizer, robot, earth, navigation, header ...
├── services/               system monitor, audio, notifications, weather, music, app catalog
├── integrations/           AI service, voice recognition, speech (TTS), command router, desktop control
├── utils/                  paths, config, logger, theme, credits, asset catalog ...
├── assets/                 backgrounds, logo, holograms, characters, earth, icons, panels, animations, effects, sounds
├── fonts/                  Orbitron, Rajdhani, Exo 2
├── styles/theme.qss        global stylesheet
├── tests/                  pure-Python tests
├── build_exe.bat           PyInstaller + Inno Setup build
└── INSTALLER_GUIDE.md      how to make the installer
```

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| Mic says unavailable | Run `pip install -r requirements.txt` again and allow desktop apps to use the microphone in Windows privacy settings |
| No spoken replies | Install `edge-tts` (online voices) or `pyttsx3` (offline) and check that *Voice Chat* is on |
| Weather shows Offline | It needs internet (Open-Meteo, no key). Set your city in Settings |
| Choppy animation | Lower **Animation intensity** in Settings → Appearance |
| Something looks wrong | Read `logs/jarvis.log` (set `JARVIS_DEBUG=1` for details) |

---

## 🧪 Tests

```bat
pip install pytest
pytest
```

---

## ⭐ Support the project

If JARVIS helped or inspired you, please **star the repository**. It takes one second and means a lot.

<div align="center">

<a href="https://github.com/Uganesh1/JARVIS-2.0">
  <img src="https://img.shields.io/badge/%E2%AD%90%20Star%20this%20repository-00E5FF?style=for-the-badge&logoColor=white&labelColor=020b1f" alt="Star this repository"/>
</a>

</div>

---

<div align="center">

### 👨‍💻 Created by **Cosmic Author**

[<img src="https://img.shields.io/badge/GitHub-Uganesh1-181717?style=for-the-badge&logo=github&logoColor=white" alt="GitHub"/>](https://github.com/Uganesh1)

Released under the [MIT License](LICENSE).

**ஓம் முருகா 🙏 Om Muruga**

<img src="https://capsule-render.vercel.app/api?type=waving&height=120&color=0:00e5ff,55:0a4d8c,100:020b1f&section=footer" alt="footer" width="100%"/>

</div>
