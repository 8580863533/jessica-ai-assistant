import asyncio
import threading
import re
import edge_tts
import pygame
import os
import tempfile
from config.settings import VOICE_NAME

pygame.mixer.init()

# Patterns to strip before speaking
_URL_PATTERN = re.compile(
    r'https?://\S+|www\.\S+',
    re.IGNORECASE
)
_TAG_PATTERN = re.compile(r'\[.*?\]')  # Remove any leftover [TAG:...] brackets


def clean_for_speech(text: str) -> str:
    """Strip URLs, leftover action tags, and extra whitespace so Gilli never reads raw links."""
    text = _URL_PATTERN.sub('', text)      # Remove https://... links
    text = _TAG_PATTERN.sub('', text)      # Remove leftover [APP:...] style tags
    text = re.sub(r'\s{2,}', ' ', text)   # Collapse multiple spaces
    return text.strip()


async def _async_speak(text: str):
    communicate = edge_tts.Communicate(text, VOICE_NAME)
    temp_path = os.path.join(tempfile.gettempdir(), "gilli_speech.mp3")
    await communicate.save(temp_path)
    pygame.mixer.music.load(temp_path)
    pygame.mixer.music.play()
    while pygame.mixer.music.get_busy():
        await asyncio.sleep(0.1)
    pygame.mixer.music.unload()
    try:
        os.remove(temp_path)
    except Exception:
        pass


def speak(text: str):
    """Synchronous TTS — always works regardless of event loop context."""
    clean_text = clean_for_speech(text)
    if not clean_text:
        return
    print(f"Gilli: {clean_text}")

    def _run():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(_async_speak(clean_text))
        finally:
            loop.close()

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    t.join()


def speak_async(text: str):
    """Asynchronous TTS — starts speaking in the background and returns immediately."""
    clean_text = clean_for_speech(text)
    if not clean_text:
        return
    print(f"Gilli: {clean_text}")

    def _run():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(_async_speak(clean_text))
        finally:
            loop.close()

    t = threading.Thread(target=_run, daemon=True)
    t.start()


def wait_for_speech():
    """Wait until Gilli is done speaking."""
    import time
    while pygame.mixer.music.get_busy():
        time.sleep(0.05)

