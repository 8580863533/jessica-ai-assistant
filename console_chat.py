"""
console_chat.py — Console Interface for Gilli AI
=================================================
Allows you to chat with Gilli directly in the terminal/console.
No GUI (PyQt6) window required.

Usage:
  $env:PYTHONPATH="."; python console_chat.py
"""

import sys
import os
import time

# Ensure root directory is in python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.brain import generate_response
from core.tts import speak

EXIT_WORDS = {"bye", "goodbye", "stop", "exit", "quit", "that's all", "sleep"}

def main():
    os.system("color 0A" if os.name == "nt" else "")
    
    print("\n" + "=" * 60)
    print(" GILLI AI ASSISTANT — CONSOLE CHAT INTERFACE (v2.0) ")
    print("=" * 60)
    print("  * Type your message below and press Enter.")
    print("  * Gilli will respond in text and speak it aloud.")
    print("  * Type 'exit', 'quit', or 'bye' to close.")
    print("=" * 60 + "\n")

    # Time-aware greeting
    from datetime import datetime
    hour = datetime.now().hour
    if 5 <= hour < 12:
        greeting = "Good morning! Gilli is ready. What's on your mind?"
    elif 12 <= hour < 17:
        greeting = "Good afternoon! Gilli is ready. What can I do for you?"
    else:
        greeting = "Good evening! Gilli is ready. What's on your mind?"

    print(f"Gilli: {greeting}")
    speak(greeting)

    while True:
        try:
            print("\n" + "-" * 30)
            user_input = input("You: ").strip()
            
            if not user_input:
                continue

            if user_input.lower() in EXIT_WORDS:
                farewell = "Alright, talk to you later! Take care!"
                print(f"Gilli: {farewell}")
                speak(farewell)
                break

            print("Gilli is thinking...")
            reply = generate_response(user_input)
            
            print(f"Gilli: {reply}")
            speak(reply)
            
        except KeyboardInterrupt:
            print("\nExiting...")
            break
        except Exception as e:
            print(f"\n[Error] {e}")

if __name__ == "__main__":
    main()
