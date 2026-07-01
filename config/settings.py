"""
settings.py — Gilli AI Configuration
======================================
All settings are loaded from the .env file.
Set any ENABLE_* flag to "false" in .env to disable that feature.
"""
import os
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

# ── Core API & Voice ──────────────────────────────────────────────────────────
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
WAKE_WORD    = os.getenv("WAKE_WORD", "gilli").lower()
VOICE_NAME   = os.getenv("VOICE_NAME", "en-US-JennyNeural")

# ── Application Info ──────────────────────────────────────────────────────────
APP_NAME = "Gilli AI Assistant"
VERSION  = "2.0.0"

# ── New AI Feature Flags ──────────────────────────────────────────────────────
# Set "false" in .env to disable any feature without touching code.
ENABLE_VISION             = os.getenv("ENABLE_VISION",             "true").lower() == "true"
ENABLE_EMOTION            = os.getenv("ENABLE_EMOTION",            "true").lower() == "true"
ENABLE_MEMORY             = os.getenv("ENABLE_MEMORY",             "true").lower() == "true"
ENABLE_INTENT_CLASSIFIER  = os.getenv("ENABLE_INTENT_CLASSIFIER",  "true").lower() == "true"

# ── File Paths ────────────────────────────────────────────────────────────────
# Base directory = the jessica-ai folder (parent of config/)
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ChromaDB vector database storage
MEMORY_DB_PATH = os.getenv(
    "MEMORY_DB_PATH",
    os.path.join(_BASE_DIR, "data", "memory")
)

# Tesseract OCR binary path (Windows default install location)
TESSERACT_PATH = os.getenv(
    "TESSERACT_PATH",
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)
