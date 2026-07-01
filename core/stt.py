import io
import speech_recognition as sr
from groq import Groq
from config.settings import GROQ_API_KEY

_recognizer = sr.Recognizer()
_recognizer.pause_threshold = 0.5
_recognizer.energy_threshold = 500
_recognizer.dynamic_energy_threshold = False
_microphone = sr.Microphone()
_groq_client = Groq(api_key=GROQ_API_KEY)

# Calibrate ONCE at startup
with _microphone as source:
    print("Calibrating microphone...")
    _recognizer.adjust_for_ambient_noise(source, duration=1.5)
    if _recognizer.energy_threshold < 400:
        _recognizer.energy_threshold = 400
    print(f"Ready. Energy threshold: {_recognizer.energy_threshold:.0f}")

def _transcribe(audio) -> str | None:
    """Send recorded audio to Groq Whisper — much faster than Google STT."""
    try:
        wav_bytes = audio.get_wav_data()
        result = _groq_client.audio.transcriptions.create(
            file=("audio.wav", io.BytesIO(wav_bytes)),
            model="whisper-large-v3-turbo",
            response_format="text",
            language="en"
        )
        text = result.strip().lower() if result else None
        if text:
            print(f"[HEARD] {text}")
        return text
    except Exception as e:
        print(f"[STT Error] {e}")
        return None

def listen_continuously():
    """Always-on listener for wake word detection."""
    with _microphone as source:
        try:
            audio = _recognizer.listen(source, timeout=None, phrase_time_limit=8)
            return _transcribe(audio)
        except Exception:
            return None

def listen_for_command(timeout=6, phrase_time_limit=12):
    """Listens for a user command."""
    with _microphone as source:
        try:
            audio = _recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
            return _transcribe(audio)
        except sr.WaitTimeoutError:
            return None
        except Exception:
            return None
