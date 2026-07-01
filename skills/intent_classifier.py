"""
intent_classifier.py — Local ML Intent Classification for Gilli AI
===================================================================
A lightweight scikit-learn classifier that understands what the user
wants WITHOUT sending anything to the Groq API.

WHY this matters:
  - Commands like "open chrome" are simple — no need to call an LLM.
  - The classifier runs in under 1 millisecond after it's trained.
  - High-confidence simple commands are routed directly to skill functions.
  - Only complex / ambiguous queries go to Groq (saving time and API calls).

HOW it works:
  1. At import time (~200ms), the model trains on ~250 built-in example phrases.
  2. Each phrase is converted to a TF-IDF vector (word frequency features).
  3. A Complement Naive Bayes model learns which intent maps to which phrases.
  4. classify("open chrome") → ("open_app", 0.97) — instant, no API needed.

Setup:
  pip install scikit-learn   (included in install_ai_deps.bat)
"""

from __future__ import annotations

import re
from typing import Optional

# ── Training Dataset (~250 examples covering all intents) ─────────────────────
_TRAINING_DATA: list[tuple[str, str]] = [
    # ── open_app ──────────────────────────────────────────────────────────────
    ("open chrome",                     "open_app"),
    ("launch spotify",                  "open_app"),
    ("start notepad",                   "open_app"),
    ("open visual studio code",         "open_app"),
    ("run calculator",                  "open_app"),
    ("open discord",                    "open_app"),
    ("start whatsapp",                  "open_app"),
    ("open file explorer",              "open_app"),
    ("launch obs studio",               "open_app"),
    ("open task manager",               "open_app"),
    ("launch steam",                    "open_app"),
    ("open settings",                   "open_app"),
    ("start powershell",                "open_app"),
    ("open word",                       "open_app"),
    ("launch excel",                    "open_app"),
    ("open brave browser",              "open_app"),
    ("start telegram",                  "open_app"),
    ("launch vlc",                      "open_app"),
    ("open zoom",                       "open_app"),
    ("run git bash",                    "open_app"),
    ("open paint",                      "open_app"),
    ("launch command prompt",           "open_app"),
    ("open terminal",                   "open_app"),

    # ── web_search / open_website ─────────────────────────────────────────────
    ("search for python tutorials",     "web_search"),
    ("google how to make pasta",        "web_search"),
    ("look up the weather",             "web_search"),
    ("open youtube",                    "web_search"),
    ("go to github",                    "web_search"),
    ("open reddit",                     "web_search"),
    ("search youtube for lofi music",   "web_search"),
    ("open netflix",                    "web_search"),
    ("go to stackoverflow",             "web_search"),
    ("open twitter",                    "web_search"),
    ("open instagram",                  "web_search"),
    ("browse to google",                "web_search"),
    ("go to amazon",                    "web_search"),
    ("open twitch",                     "web_search"),
    ("navigate to gmail",               "web_search"),
    ("search the web for",              "web_search"),

    # ── system_control ────────────────────────────────────────────────────────
    ("turn volume up",                  "system_control"),
    ("lower the volume",                "system_control"),
    ("set volume to 50",                "system_control"),
    ("increase brightness",             "system_control"),
    ("dim the screen",                  "system_control"),
    ("set brightness to 70",            "system_control"),
    ("lock the screen",                 "system_control"),
    ("lock my computer",                "system_control"),
    ("shut down the pc",                "system_control"),
    ("restart the computer",            "system_control"),
    ("turn off the computer",           "system_control"),
    ("reboot the system",               "system_control"),
    ("cancel the shutdown",             "system_control"),
    ("abort restart",                   "system_control"),
    ("mute the sound",                  "system_control"),
    ("switch to dark mode",             "system_control"),
    ("enable light mode",               "system_control"),
    ("change wallpaper",                "system_control"),
    ("change accent color to blue",     "system_control"),
    ("change font to arial",            "system_control"),
    ("volume up please",                "system_control"),
    ("make it brighter",                "system_control"),

    # ── diagnostics ───────────────────────────────────────────────────────────
    ("check my battery",                "diagnostics"),
    ("how much ram am i using",         "diagnostics"),
    ("check disk space",                "diagnostics"),
    ("how is my cpu doing",             "diagnostics"),
    ("run system diagnostics",          "diagnostics"),
    ("is my internet working",          "diagnostics"),
    ("check network connection",        "diagnostics"),
    ("show system health",              "diagnostics"),
    ("what is my cpu usage",            "diagnostics"),
    ("how much memory is free",         "diagnostics"),
    ("check startup programs",          "diagnostics"),
    ("any bugs or issues",              "diagnostics"),
    ("scan for problems",               "diagnostics"),
    ("check system status",             "diagnostics"),

    # ── code_fix ──────────────────────────────────────────────────────────────
    ("fix my code",                     "code_fix"),
    ("correct this code",               "code_fix"),
    ("there is a bug in my code",       "code_fix"),
    ("debug my program",                "code_fix"),
    ("why is my code not working",      "code_fix"),
    ("help me fix this error",          "code_fix"),
    ("correct the code on screen",      "code_fix"),
    ("find the bug",                    "code_fix"),
    ("my code is broken",               "code_fix"),
    ("review my code",                  "code_fix"),
    ("check my python script",          "code_fix"),

    # ── screen_scan ───────────────────────────────────────────────────────────
    ("what is on my screen",            "screen_scan"),
    ("read this page",                  "screen_scan"),
    ("explain this error",              "screen_scan"),
    ("what does this website say",      "screen_scan"),
    ("scan my screen",                  "screen_scan"),
    ("read the text on screen",         "screen_scan"),
    ("what is this",                    "screen_scan"),
    ("explain what i see on screen",    "screen_scan"),
    ("summarize this webpage",          "screen_scan"),
    ("what error is showing",           "screen_scan"),
    ("read this for me",                "screen_scan"),
    ("explain this to me",              "screen_scan"),

    # ── vision_cam ────────────────────────────────────────────────────────────
    ("what do you see",                 "vision_cam"),
    ("look at my webcam",               "vision_cam"),
    ("what is in front of you",         "vision_cam"),
    ("describe what you see",           "vision_cam"),
    ("detect objects",                  "vision_cam"),
    ("look around",                     "vision_cam"),
    ("what objects are visible",        "vision_cam"),
    ("use the camera",                  "vision_cam"),
    ("scan with camera",                "vision_cam"),
    ("take a look",                     "vision_cam"),
    ("what can you see right now",      "vision_cam"),

    # ── ocr ───────────────────────────────────────────────────────────────────
    ("read text from image",            "ocr"),
    ("read this pdf",                   "ocr"),
    ("extract text from screenshot",    "ocr"),
    ("ocr this image",                  "ocr"),
    ("read the text in this picture",   "ocr"),
    ("scan this document",              "ocr"),
    ("convert image to text",           "ocr"),
    ("read this pdf file",              "ocr"),

    # ── emotion_detect ────────────────────────────────────────────────────────
    ("how am i feeling",                "emotion_detect"),
    ("what is my mood",                 "emotion_detect"),
    ("detect my emotion",               "emotion_detect"),
    ("am i happy",                      "emotion_detect"),
    ("read my facial expression",       "emotion_detect"),
    ("what emotion am i showing",       "emotion_detect"),
    ("analyze my mood",                 "emotion_detect"),
    ("how do i look",                   "emotion_detect"),
    ("what expression am i making",     "emotion_detect"),

    # ── memory_save ───────────────────────────────────────────────────────────
    ("remember that i love pizza",      "memory_save"),
    ("save this information",           "memory_save"),
    ("keep in mind that i am a developer", "memory_save"),
    ("store this for later",            "memory_save"),
    ("memorize this",                   "memory_save"),
    ("do not forget that",              "memory_save"),
    ("please remember",                 "memory_save"),
    ("make a note that",                "memory_save"),
    ("note this down",                  "memory_save"),

    # ── memory_recall ─────────────────────────────────────────────────────────
    ("what do you know about my hobbies", "memory_recall"),
    ("do you remember my name",         "memory_recall"),
    ("what did i tell you about",       "memory_recall"),
    ("recall what i said",              "memory_recall"),
    ("what do you remember about me",   "memory_recall"),
    ("search your memory for",          "memory_recall"),
    ("what have i told you",            "memory_recall"),
    ("look up in your memory",          "memory_recall"),
    ("what do you know about",          "memory_recall"),

    # ── autonomous_task ───────────────────────────────────────────────────────
    ("plan a task for me",              "autonomous_task"),
    ("execute multiple steps",          "autonomous_task"),
    ("do the following tasks",          "autonomous_task"),
    ("automate this workflow",          "autonomous_task"),
    ("run a series of commands",        "autonomous_task"),
    ("do this step by step",            "autonomous_task"),

    # ── send_message ──────────────────────────────────────────────────────────
    ("send a message to mom",           "send_message"),
    ("text john on whatsapp",           "send_message"),
    ("message my friend",               "send_message"),
    ("send whatsapp message",           "send_message"),
    ("text someone on whatsapp",        "send_message"),

    # ── install_app ───────────────────────────────────────────────────────────
    ("install vlc",                     "install_app"),
    ("download chrome",                 "install_app"),
    ("get discord",                     "install_app"),
    ("install this application",        "install_app"),
    ("download and install",            "install_app"),

    # ── uninstall_app ─────────────────────────────────────────────────────────
    ("uninstall spotify",               "uninstall_app"),
    ("remove discord",                  "uninstall_app"),
    ("delete this app",                 "uninstall_app"),
    ("uninstall this program",          "uninstall_app"),

    # ── general_chat (goes to LLM) ────────────────────────────────────────────
    ("hello gilli",                     "general_chat"),
    ("how are you",                     "general_chat"),
    ("what time is it",                 "general_chat"),
    ("tell me a joke",                  "general_chat"),
    ("what is the weather like",        "general_chat"),
    ("who are you",                     "general_chat"),
    ("thanks",                          "general_chat"),
    ("good morning",                    "general_chat"),
    ("what can you do",                 "general_chat"),
    ("calculate 25 times 4",            "general_chat"),
    ("what is the capital of france",   "general_chat"),
    ("tell me about machine learning",  "general_chat"),
    ("explain quantum computing",       "general_chat"),
    ("write a poem",                    "general_chat"),
    ("translate this to spanish",       "general_chat"),
    ("what is today",                   "general_chat"),
    ("tell me something interesting",   "general_chat"),
    ("i need help",                     "general_chat"),
    ("give me some advice",             "general_chat"),
]


# ── Constants ─────────────────────────────────────────────────────────────────

# Intents that ALWAYS use the LLM — too complex or conversational for local routing
_LLM_ONLY_INTENTS = {"general_chat", "autonomous_task"}

# Minimum probability to trust the local classifier (55% = safe threshold)
_CONFIDENCE_THRESHOLD = 0.55

# ── Trained model (lazy-loaded at import) ─────────────────────────────────────
_model      = None
_vectorizer = None


def _train_classifier() -> None:
    """
    Train a TF-IDF + Multinomial Naive Bayes classifier on the built-in examples.
    This runs once at import time — takes about 100–200ms.
    """
    global _model, _vectorizer
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.naive_bayes import MultinomialNB

        texts  = [t for t, _ in _TRAINING_DATA]
        labels = [l for _, l in _TRAINING_DATA]

        # TF-IDF: converts text to weighted word frequency vectors
        # ngram_range=(1,2) means we consider both single words AND word pairs
        _vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=1, analyzer="word")
        X = _vectorizer.fit_transform(texts)

        # Multinomial NB: works very well with TF-IDF for short text classification with well-calibrated probabilities
        _model = MultinomialNB(alpha=0.1)
        _model.fit(X, labels)
        print("[Intent] Classifier ready.")

    except ImportError:
        print("[Intent] scikit-learn not installed — routing all queries to LLM.")
    except Exception as e:
        print(f"[Intent] Training error: {e}")


def _normalize(text: str) -> str:
    """Lowercase, strip punctuation, collapse whitespace for consistent matching."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def classify(text: str) -> tuple[str, float]:
    """
    Classify user input into an intent category.

    Args:
        text: Raw user query (e.g. "open chrome").

    Returns:
        Tuple of (intent_name, confidence 0–1).
        Falls back to ('general_chat', 0.0) on any failure.

    Example:
        intent, conf = classify("fix my code")
        # → ('code_fix', 0.93)
    """
    if _model is None or _vectorizer is None:
        return "general_chat", 0.0

    try:
        normalized = _normalize(text)
        X     = _vectorizer.transform([normalized])
        proba = _model.predict_proba(X)[0]
        idx   = proba.argmax()
        return _model.classes_[idx], float(proba[idx])
    except Exception as e:
        print(f"[Intent] Error: {e}")
        return "general_chat", 0.0


def should_handle_locally(text: str) -> tuple[bool, str]:
    """
    Decide whether a query can be handled locally (no LLM call needed).

    Returns:
        (can_handle_locally: bool, intent_name: str)

    Example:
        local, intent = should_handle_locally("what do you see on webcam")
        # → (True, 'vision_cam')
    """
    intent, confidence = classify(text)

    if intent in _LLM_ONLY_INTENTS:
        return False, intent

    if confidence < _CONFIDENCE_THRESHOLD:
        return False, "general_chat"

    return True, intent


# ── Train on import (runs once, ~150ms) ───────────────────────────────────────
try:
    _train_classifier()
except Exception:
    pass  # Fail silently — classifier is optional


# ── Quick self-test ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    test_phrases = [
        "open chrome",
        "fix my code",
        "what do you see on the webcam",
        "check my battery level",
        "how am I feeling today",
        "send a whatsapp message to dad",
        "remember that I love hiking",
        "what do you know about my hobbies",
        "tell me a joke",
        "lock the screen",
        "read this pdf",
        "increase the brightness",
    ]

    print("Intent Classification Test:")
    print("-" * 60)
    for phrase in test_phrases:
        intent, confidence = classify(phrase)
        local, _ = should_handle_locally(phrase)
        route = "[LOCAL - no API]" if local else "[-> Groq LLM]"
        print(f"  '{phrase}'")
        print(f"    -> {intent:20s} ({confidence:.0%}) {route}")
        print()
