"""Application-wide constants."""
from __future__ import annotations

APP_NAME = "J.A.R.V.I.S"
APP_TITLE = "J.A.R.V.I.S V2.0"
APP_VERSION = "2.0.0"
FULL_FORM = "Just A Rather Very Intelligent System"
DEVELOPER = "Cosmic Author"
ORGANISATION = "JARVIS"

TECH_STACK = [
    ("Python", "Application language (3.10 - 3.13)"),
    ("PySide6 (Qt 6)", "Widgets, QPainter HUD graphics, animations, multimedia"),
    ("psutil", "Live CPU / RAM / disk / network telemetry"),
    ("sounddevice + SpeechRecognition", "Microphone capture and speech-to-text"),
    ("Google Gemini API", "Primary AI brain, Tamil/Tanglish transcription, web grounding"),
    ("Grok (xAI) / Groq API", "Secondary AI provider (OpenAI-compatible)"),
    ("edge-tts / pyttsx3", "Text-to-speech output"),
    ("Open-Meteo", "Keyless weather provider"),
]

EXPECTED_ASSETS = [
    "backgrounds/main_background.jpg", "backgrounds/space_background.jpg",
    "backgrounds/grid_overlay.png", "backgrounds/particle_background.gif",
    "backgrounds/starfield_overlay.png",
    "logo/jarvis_logo.png", "logo/jarvis_icon.png", "logo/jarvis_logo_glow.png",
    "logo/title_banner.png",
    "holograms/ai_core.png", "holograms/ai_core.gif", "holograms/hologram_rings.gif",
    "holograms/hologram_circle.png", "holograms/hologram_platform.gif",
    "holograms/energy_particles.gif", "holograms/central_ai_glow.png",
    "characters/jarvis_robot_idle.png", "characters/jarvis_robot_wave.gif",
    "characters/jarvis_robot_listening.gif", "characters/jarvis_robot_thinking.gif",
    "characters/jarvis_robot_speaking.gif",
    "earth/earth_hologram.png", "earth/earth_rotation.gif", "earth/earth_orbit.gif",
    "earth/earth_glow.png",
    "icons/mic.png", "icons/browser.png", "icons/music.png", "icons/folder.png",
    "icons/settings.png", "icons/power.png", "icons/calculator.png", "icons/weather.png",
    "icons/cpu.png", "icons/ram.png", "icons/storage.png", "icons/network.png",
    "icons/notification.svg", "icons/home.svg", "icons/search.svg",
    "panels/panel_frame.png", "panels/left_panel.png", "panels/right_panel.png",
    "panels/header_frame.png", "panels/button_frame.png", "panels/voice_panel.png",
    "panels/navigation_frame.png",
    "animations/audio_wave.gif", "animations/loading_animation.gif",
    "animations/scanning_animation.gif", "animations/pulse_animation.gif",
    "animations/listening_animation.gif", "animations/system_boot.gif",
    "animations/voice_processing.gif",
    "effects/blue_glow.png", "effects/cyan_glow.png", "effects/purple_glow.png",
    "effects/light_flare.png", "effects/particle_texture.png",
    "effects/scanline_overlay.png",
    "sounds/startup.wav", "sounds/shutdown.wav", "sounds/notification.wav",
    "sounds/listening.wav", "sounds/confirmation.wav", "sounds/processing.wav",
    "sounds/error.wav",
]

EXPECTED_FONTS = ["Orbitron-Bold.ttf", "Rajdhani-Medium.ttf", "Rajdhani-Bold.ttf",
                  "Exo2-Regular.ttf"]
