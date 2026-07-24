# Jessica AI Assistant

A smart, voice-controlled Windows AI assistant powered by **Groq LLM (Llama 3.3 70B)** and **Whisper** speech recognition. Talks like a real person, controls your PC, opens apps, writes code - all by voice.

---

## Features

- Voice Commands - Always listening, responds naturally
- App Launcher - Opens any Windows app (Excel, Word, Notepad, File Explorer, Chrome, etc.)
- System Control - Volume, brightness, shutdown, restart, lock screen
- Web Search - Opens websites and searches the web
- Code Assistant - Writes, debugs and corrects code
- Screen Scanner - Reads and explains what is on your screen
- Webcam Vision - Detects objects and emotions via camera
- WhatsApp Messaging - Sends messages hands-free
- Smart Memory - Remembers facts you ask it to store
- Local Intent Routing - Simple commands handled instantly without API call

---

## Setup

### Step 1 - Clone the repo

    git clone https://github.com/8580863533/jessica-ai-assistant.git
    cd jessica-ai-assistant

### Step 2 - Install dependencies

    pip install -r requirements.txt

### Step 3 - Create your .env file

Copy the template:

    copy .env.example .env

Open .env and add your free Groq API key from https://console.groq.com

    GROQ_API_KEY=your_groq_api_key_here

### Step 4 - Run

    python main.py

---

## Project Structure

    jessica-ai-assistant/
    +-- main.py                Entry point
    +-- requirements.txt       All Python dependencies
    +-- .env.example           API key template
    +-- core/                  AI engine (brain, STT, TTS, memory)
    +-- skills/                Feature modules (apps, system, vision)
    +-- ui/                    PyQt6 GUI
    +-- config/                Settings

---

## Tech Stack

| Component | Technology |
|-----------|------------|
| Language Model | Groq API - Llama 3.3 70B |
| Speech-to-Text | Groq Whisper Large v3 Turbo |
| Text-to-Speech | Microsoft Edge TTS |
| GUI | PyQt6 |
| Object Detection | YOLOv8 (Ultralytics) |
| Emotion Detection | DeepFace |
| Intent Classifier | scikit-learn TF-IDF + Naive Bayes |
| Memory Store | ChromaDB |

---

## Requirements

- Windows 10 or 11
- Python 3.10+
- Microphone
- Internet connection (for Groq API)

---

## License

MIT License - see LICENSE for details.

## Author

Built by Piyush - BTEC CSC AI Project
