# Jessica AI Assistant

[![Streamlit Web App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://jessica-ai-assistant.streamlit.app/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)

> A smart, voice-controlled Windows AI assistant powered by **Groq LLM (Llama 3.3 70B)** and **Whisper** speech recognition.
> Talks like a real person, controls your PC, opens apps, writes code, and handles desktop tasks — all by voice.

---

## 🌐 Live Web Demo

Test Jessica AI Assistant (Gilli) directly in your browser without installing anything locally:

👉 **[Launch Live Web Demo (https://jessica-ai-assistant.streamlit.app)](https://jessica-ai-assistant.streamlit.app)**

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

## ☁️ Deploying Your Own Web Demo

To deploy your own live web demo on Streamlit Community Cloud for free:

1. Fork or push this repository to your GitHub account.
2. Go to **[share.streamlit.io](https://share.streamlit.io/)** and click **New app**.
3. Select your repository jessica-ai-assistant and set **Main file path** to pp.py.
4. Under **Advanced settings** -> **Secrets**, paste your Groq API key:
   `	oml
   GROQ_API_KEY = "your_groq_api_key_here"
   `
5. Click **Deploy**! Streamlit will build and publish your web app live.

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
| Language Model | Groq API - Llama 3.3 70B Versatile |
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
