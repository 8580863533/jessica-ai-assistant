# Jessica AI Assistant

A smart, personal Windows AI assistant powered by Groq LLM (Llama 3.3 70B) and Whisper speech recognition.
Talks like a real person, controls your PC, opens apps, writes code, and much more - all by voice.

## Features

- **Voice Commands** - Always listening, responds naturally
- **App Launcher** - Opens any app (Chrome, Excel, Word, Notepad, File Explorer, etc.)
- **System Control** - Volume, brightness, shutdown, restart, screen lock
- **Web Search** - Opens websites and searches the web
- **Code Assistant** - Writes, debugs and corrects code
- **Screen Scanner** - Reads and explains text on your screen
- **Webcam Vision** - Detects objects and emotions via camera
- **WhatsApp Messaging** - Sends messages hands-free
- **Long-term Memory** - Remembers things you explicitly ask it to memorize

## Setup

### 1. Install dependencies
pip install -r requirements.txt

### 2. Configure API Key
Create a .env file in the project root:
GROQ_API_KEY=your_groq_api_key_here
WAKE_WORD=gilli

Get a free API key at: https://console.groq.com

### 3. Run the assistant
python main.py

## Requirements
- Windows 10/11
- Python 3.10+
- Microphone and internet connection

## Tech Stack
- LLM: Groq API (Llama 3.3 70B)
- Speech-to-Text: Groq Whisper Large v3 Turbo
- Text-to-Speech: Microsoft Edge TTS
- GUI: PyQt6
- Vision: YOLOv8 + DeepFace
- Intent Classifier: scikit-learn TF-IDF + Naive Bayes
