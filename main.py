import sys
import random
import time
from datetime import datetime
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QThread, pyqtSignal

from ui.main_window import JessicaWindow
from core.stt import listen_continuously
from core.brain import generate_response
from core.tts import speak
from config.settings import WAKE_WORD
from skills.code_corrector import start_hotkey_listener_in_background

EXIT_WORDS = {"bye", "goodbye", "stop", "shut down", "that's all", "thanks bye", "sleep"}

THINKING_PHRASES = [
    "Give me a second.",
    "Let me think about that.",
    "Sure, one moment.",
    "On it.",
    "Let me check that for you.",
    "Hmm, let me see.",
]

def get_time_greeting() -> str:
    hour = datetime.now().hour
    name = "boss"
    if 5 <= hour < 12:
        return f"Good morning, {name}! You're up early. What's on your mind?"
    elif 12 <= hour < 17:
        return f"Hey {name}! Good afternoon. What can I do for you?"
    elif 17 <= hour < 21:
        return f"Good evening, {name}! How's your day going?"
    elif 21 <= hour < 24:
        return f"You're awake late tonight, {name}. What you up to?"
    else:
        return f"It's late night, {name}. Can't sleep? What's on your mind?"

def _is_real_speech(text: str) -> bool:
    """Filter out noise, single words, and random sounds."""
    if not text:
        return False
    words = text.strip().split()
    # Needs at least 2 words to be a real command
    if len(words) < 2:
        return False
    # Skip pure filler sounds
    fillers = {"uh", "um", "hmm", "ah", "oh", "okay", "ok", "yeah", "yes", "no", "hey"}
    if len(words) <= 2 and all(w.lower() in fillers for w in words):
        return False
    return True


class AssistantThread(QThread):
    chat_signal = pyqtSignal(str, str)
    status_signal = pyqtSignal(str)

    def _process_command(self, command: str):
        self.chat_signal.emit("You", command)

        # Check if handled locally
        from skills.intent_classifier import should_handle_locally
        from core.tts import speak_async, wait_for_speech
        
        local_handled, intent = should_handle_locally(command)

        if local_handled:
            # Handle locally — NO thinking phrase, immediate execution!
            self.status_signal.emit("On it...")
            reply = generate_response(command)
            self.chat_signal.emit("Gilli", reply)
            self.status_signal.emit("Speaking...")
            speak(reply)
        else:
            # LLM path — speak thinking phrase in background while querying Groq!
            self.status_signal.emit("Thinking...")
            thinking = random.choice(THINKING_PHRASES)
            
            # Start speaking thinking phrase asynchronously
            speak_async(thinking)
            
            # Concurrently call Groq LLM
            reply = generate_response(command)
            
            # Wait for thinking phrase to finish speaking (if still playing)
            wait_for_speech()
            
            self.chat_signal.emit("Gilli", reply)
            self.status_signal.emit("Speaking...")
            speak(reply)

        time.sleep(0.8)  # Pause so mic doesn't catch Gilli's own voice

    def run(self):
        self.status_signal.emit("Waking up...")

        # Time-aware greeting
        greeting = get_time_greeting()
        self.chat_signal.emit("Gilli", greeting)
        speak(greeting)

        while True:
            self.status_signal.emit("Listening...")
            text = listen_continuously()

            if not text:
                continue

            if not _is_real_speech(text):
                continue

            # Check if user wants to stop
            if any(word in text.lower() for word in EXIT_WORDS):
                farewell = "Alright, I'll be here whenever you need me. Take care!"
                speak(farewell)
                self.chat_signal.emit("Gilli", farewell)
                self.status_signal.emit("Sleeping...")
                break

            self._process_command(text)


def main():
    app = QApplication(sys.argv)
    window = JessicaWindow()
    window.setWindowTitle("Gilli — AI Assistant")
    window.show()

    # Start global hotkey Ctrl+Shift+F for instant code fixing (teacher mode)
    start_hotkey_listener_in_background(speak_fn=speak)

    thread = AssistantThread()
    thread.chat_signal.connect(window.append_chat)
    thread.status_signal.connect(window.update_status)
    thread.start()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
