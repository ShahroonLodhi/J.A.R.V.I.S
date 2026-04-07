import pyaudio
import numpy as np
import webbrowser
import subprocess
import os
import time
import threading
from datetime import datetime
from dotenv import load_dotenv
from elevenlabs.client import ElevenLabs
import pygame
from rich.live import Live
from rich.panel import Panel
from rich.layout import Layout
from rich.console import Console
from rich.table import Table
from rich.text import Text
import psutil
import requests
import speech_recognition as sr
import google.generativeai as genai

# Load environment variables from .env file
load_dotenv()

# Initialize Pygame for silent audio playback
pygame.mixer.init()

# --- CONFIGURATION ---
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")
JARVIS_VOICE_ID = os.getenv("JARVIS_VOICE_ID")
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
client = ElevenLabs(api_key=ELEVENLABS_API_KEY)

# Initialize Gemini
genai.configure(api_key=GEMINI_API_KEY)
gemini_model = genai.GenerativeModel('gemini-2.0-flash')

# Weather Config (City name)
CITY_NAME = "Lahore"

THRESHOLD = 1000
CHUNK = 1024
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 44100
YOUTUBE_URL = "https://www.youtube.com/watch?v=xMaE6toi4mk&list=RDxMaE6toi4mk&start_radio=1"
CLAUDE_COMMAND = "ollama launch claude --model gemma4:31b-cloud"

console = Console()

class JarvisTerminalHUD:
    def __init__(self):
        self.status = "STANDBY"
        self.logs = ["S Y S T E M  O N L I N E", "Awaiting audio trigger..."]
        self.cpu = 0
        self.ram = 0

    def update_status(self, status):
        self.status = status
        self.logs.append(f"[S Y S T E M]: {status}")
        if len(self.logs) > 5:
            self.logs.pop(0)

    def update_metrics(self):
        self.cpu = psutil.cpu_percent()
        self.ram = psutil.virtual_memory().percent

    def generate_display(self):
        header = Panel(
            Text(f"JARVIS TERMINAL HUD\nStatus: {self.status}", style="bold cyan", justify="center"),
            subtitle="STARK INDUSTRIES - OS v4.0",
            border_style="cyan"
        )

        metrics_table = Table(show_header=False, box=None)
        metrics_table.add_row(Text(f"CPU: {self.cpu}%", style="cyan"))
        metrics_table.add_row(Text(f"RAM: {self.ram}%", style="cyan"))

        stats_panel = Panel(
            metrics_table,
            title="S Y S T E M  M E T R I C S",
            border_style="blue"
        )

        log_text = Text()
        for log in self.logs:
            log_text.append(f" > {log}\n", style="white")

        main_panel = Panel(
            log_text,
            title="S Y S T E M  L O G S",
            border_style="blue"
        )

        container = Table.grid()
        container.add_row(header)
        container.add_row(stats_panel)
        container.add_row(main_panel)

        return Panel(
            container,
            border_style="cyan",
            title="[bold blue]STARK HUD[/bold blue]"
        )

hud = JarvisTerminalHUD()

def speak(text):
    try:
        hud.update_status("COMMUNICATING...")
        audio_generator = client.text_to_speech.convert(
            text=text,
            voice_id=JARVIS_VOICE_ID,
            model_id="eleven_multilingual_v2",
            output_format="mp3_44100_128",
            voice_settings={
                "stability": 0.70,
                "similarity_boost": 0.85,
                "style": 0.05,
                "use_speaker_boost": True
            }
        )

        filename = "jarvis_voice.mp3"

        # Unload the music to release the file lock on Windows
        try:
            pygame.mixer.music.unload()
        except:
            pass

        with open(filename, "wb") as f:
            for chunk in audio_generator:
                if chunk:
                    f.write(chunk)

        pygame.mixer.music.load(filename)
        pygame.mixer.music.play()

        while pygame.mixer.music.get_busy():
            time.sleep(0.1)

    except Exception as e:
        print(f"Voice Error: {e}")

def get_weather():
    try:
        url = f"http://api.openweathermap.org/data/2.5/weather?q={CITY_NAME}&appid={OPENWEATHER_API_KEY}&units=metric"
        response = requests.get(url, timeout=5)
        data = response.json()
        if response.status_code != 200:
            return "I'm sorry sir, I'm unable to retrieve the weather data at the moment"
        temp = data["main"]["temp"]
        desc = data["weather"][0]["description"]
        return f"The current temperature is {temp} degrees Celsius with {desc}"
    except Exception as e:
        return "I'm sorry sir, I'm unable to retrieve the weather data at the moment"

def listen_for_commands():
    recognizer = sr.Recognizer()
    mic = sr.Microphone()
    with mic as source:
        recognizer.adjust_for_ambient_noise(source)

    while True:
        try:
            with mic as source:
                hud.update_status("LISTENING...")
                audio = recognizer.listen(source, timeout=5, phrase_time_limit=5)

            hud.update_status("CONSULTING GEMINI...")
            command_text = recognizer.recognize_google(audio).lower()
            print(f"User said: {command_text}")

            prompt = f"""
            You are JARVIS, a sophisticated AI assistant.
            The user said: "{command_text}"

            Classify this intent into one of these categories:
            - OPEN_VSCODE: User wants to open Visual Studio Code.
            - WORK_MODE: User wants to start their professional workspace (VS Code + GitHub).
            - SHUTDOWN: User wants to exit the program.
            - GREETING: User is just saying hello or talking.
            - UNKNOWN: None of the above.

            Return ONLY the category name (e.g., OPEN_VSCODE).
            """
            response = gemini_model.generate_content(prompt)
            intent = response.text.strip()
            hud.update_status(f"INTENT: {intent}")

            if "OPEN_VSCODE" in intent:
                speak("Right away, sir. Opening Visual Studio Code.")
                subprocess.Popen("code", shell=True)
            elif "WORK_MODE" in intent:
                speak("Activating work mode. I've prepared your workspace, sir.")
                subprocess.Popen("code", shell=True)
                webbrowser.open("https://github.com")
            elif "SHUTDOWN" in intent:
                speak("Understood, sir. Powering down systems. Goodbye.")
                os._exit(0)
            elif "GREETING" in intent:
                speak("I am here and ready, sir. What can I do for you?")
            else:
                speak(f"I've processed your request, but I don't have a specific protocol for that yet, sir.")

        except (sr.WaitTimeoutError, sr.UnknownValueError):
            pass
        except Exception as e:
            print(f"LLM/Voice Error: {e}")
            hud.update_status("ERROR")

def trigger_actions():
    def run_voice():
        now = datetime.now()
        date_str = now.strftime("%A, %B %d, %Y")
        greeting = f"Welcome back, sir. Today is {date_str}. Initializing systems and queuing your music."
        speak(greeting)
        hud.update_status("STANDBY")

    def run_apps():
        webbrowser.open(YOUTUBE_URL)
        try:
            subprocess.Popen(f"start cmd /k {CLAUDE_COMMAND}", shell=True)
        except Exception as e:
            print(f"Error launching Claude Code: {e}")

    threading.Thread(target=run_voice).start()
    threading.Thread(target=run_apps).start()
    threading.Thread(target=listen_for_commands, daemon=True).start()

def main():
    p = pyaudio.PyAudio()
    stream = p.open(format=FORMAT, channels=CHANNELS, rate=RATE, input=True, frames_per_buffer=CHUNK)

    with Live(hud.generate_display(), refresh_per_second=4) as live:
        clap_count = 0
        last_clap_time = 0
        CLAP_WINDOW = 0.5

        try:
            while True:
                hud.update_metrics()
                live.update(hud.generate_display())
                data = stream.read(CHUNK, exception_on_overflow=False)
                audio_data = np.frombuffer(data, dtype=np.int16)
                peak = np.max(np.abs(audio_data))

                if peak > THRESHOLD:
                    current_time = time.time()
                    if current_time - last_clap_time < CLAP_WINDOW:
                        clap_count += 1
                    else:
                        clap_count = 1
                    last_clap_time = current_time

                    if clap_count >= 2:
                        hud.update_status("ACTIVATING...")
                        live.update(hud.generate_display())
                        trigger_actions()
                        time.sleep(1)
                        stream.stop_stream()
                        stream.close()
                        hud.update_status("LISTENER OFF")
                        live.update(hud.generate_display())
                        break
                    time.sleep(0.1)
        except KeyboardInterrupt:
            print("\nStopping Jarvis...")
        finally:
            try:
                stream.stop_stream()
                stream.close()
            except:
                pass
            p.terminate()

    print("\nListener shut down. Press Ctrl+C to fully exit.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    main()
