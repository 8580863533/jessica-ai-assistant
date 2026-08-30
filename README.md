---
title: Jessica AI Assistant
emoji: 🤖
colorFrom: indigo
colorTo: cyan
sdk: streamlit
sdk_version: 1.62.0
app_file: app.py
pinned: false
license: mit
---

# Jessica AI Assistant

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Hugging Face Spaces](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-Spaces-blue)](https://huggingface.co/spaces)

> A smart, voice-controlled Windows AI assistant powered by **Groq LLM (Llama 3.3 70B / GPT-OSS 120B)** and **Whisper** speech recognition.
> Talks like a real person, controls your PC, opens apps, writes code, and handles desktop tasks — all by voice.

---

## 🌐 24/7 Permanent Cloud Deployment (Hugging Face Spaces)

This repository is pre-configured to run 24/7 on Hugging Face Spaces so anyone can use it from any mobile phone or computer even when your laptop is turned off!

### 🚀 1-Minute 24/7 Hugging Face Setup:

1. Go to **[huggingface.co/new-space](https://huggingface.co/new-space)**
2. Fill in:
   - **Space name**: jessica-ai-assistant
   - **License**: mit
   - **Select the Space SDK**: **Streamlit**
   - **Space visibility**: **Public**
3. Click **Create Space**.
4. In your new Space:
   - Click **Files and versions** -> **Add file** -> **Repository sync** (or connect your GitHub repo 8580863533/jessica-ai-assistant).
   - Go to **Settings** -> **Variables and secrets** -> **New secret**:
     - Key: GROQ_API_KEY
     - Value: your_groq_api_key_here
5. Click **Save**! Your Space will build in ~30 seconds and run 24/7 permanently.

---

## What It Can Do

| Skill | Example Command |
|---|---|
| Open any app | "Open Excel", "Open File Manager", "Open Notepad" |
| System control | "Shut down my laptop", "Turn volume up", "Lock screen" |
| Web search | "Open YouTube", "Go to GitHub" |
| Write / fix code | "Write a Python script", "Fix my code" |
| Read your screen | "What is on my screen?", "Explain this error" |
| Webcam vision | "What do you see?", "Detect objects" |
| Emotion detection | "How am I feeling?" |
| WhatsApp messages | "Send a message to John saying hello" |
| Smart memory | "Remember that my project is jessica-ai" |

---

## Setup & Local Installation

### Prerequisites
- Windows 10 or 11
- Python 3.10+
- A working microphone
- Internet connection

### 1 - Clone the repo
`ash
git clone https://github.com/8580863533/jessica-ai-assistant.git
cd jessica-ai-assistant
`

### 2 - Install dependencies
`ash
pip install -r requirements.txt
`

### 3 - Set up your .env file
Copy the example file and add your free Groq API key:
`ash
copy .env.example .env
`
Then open .env and fill in:
`
GROQ_API_KEY=your_groq_api_key_here
`
Get a **free** Groq API key at: https://console.groq.com

### 4 - Run locally
`ash
python main.py
`

---

## Project Structure

`
jessica-ai-assistant/
+-- app.py                 Streamlit Web App Live Demo
+-- main.py                Desktop App Entry point
+-- requirements.txt       All Python dependencies
+-- .env.example           Template for API keys (copy to .env)
+-- core/                  AI engine (brain, STT, TTS, memory)
+-- skills/                Feature modules (apps, system, vision)
+-- ui/                    PyQt6 GUI Window
+-- config/                Settings loader
`

---

## Tech Stack

| Component | Technology |
|---|---|
| Language Model | Groq API - OpenAI GPT-OSS 120B / Llama 3.3 70B |
| Speech-to-Text | Groq Whisper Large v3 Turbo |
| Text-to-Speech | Microsoft Edge TTS |
| Web UI | Streamlit Framework |
| Desktop GUI | PyQt6 |
| Object Detection | YOLOv8 |
| Emotion Detection | DeepFace |
| Intent Classifier | scikit-learn (TF-IDF + Naive Bayes) |
| Memory Store | ChromaDB |

---

## License

MIT License - see [LICENSE](LICENSE) for details.

---

## Author

Built by Piyush for BTEC CSC AI Project
