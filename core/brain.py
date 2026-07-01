"""
brain.py — Gilli AI Core Brain (v2.0)
======================================
This is the central dispatcher for Gilli. It does four things:

  1. INTENT CLASSIFICATION — Runs a local ML classifier first. If the
     intent is clear (e.g. "open chrome"), the skill is called DIRECTLY
     without an API call. This makes simple commands instant.

  2. MEMORY CONTEXT INJECTION — Before calling the LLM, Gilli searches
     long-term memory for anything relevant to the current query and
     injects it into the system prompt. This makes Gilli smarter and
     more personal over time.

  3. RESPONSE CACHING — If the same question is asked again in the same
     session, the cached answer is returned instantly (no API call).

  4. ACTION TAG DISPATCH — After the LLM responds, this module scans the
     reply for special [TAGS] and executes the corresponding skill function.
     All 27 tags (original 20 + 7 new) are handled here.

New Tags added in v2.0:
  [SEECAM]         — look through webcam, detect objects
  [EMOTION]        — detect facial emotion from webcam
  [OCR:screenshot] — read text from screen using image recognition
  [OCR:pdf|path]   — read text from a PDF file
  [MEMORIZE:text]  — save detailed text to vector memory
  [RECALL:query]   — search long-term vector memory
  [TASK:desc]      — plan and execute a multi-step autonomous task
"""

import re
from collections import OrderedDict
from groq import Groq
from config.settings import GROQ_API_KEY, ENABLE_MEMORY, ENABLE_INTENT_CLASSIFIER
from skills.system import open_website, lock_screen
from skills.app_launcher import open_app
from skills.diagnostics import run_diagnostics
from skills.personalization import (
    change_wallpaper, change_theme, change_font_size,
    change_font_family, change_accent_color
)
from skills.messenger import send_message, type_text
from core.user_profile import save_profile_value, get_profile_summary

# Groq client — initialized once at startup
client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None


# ─────────────────────────────────────────────────────────────────────────────
# LRU Response Cache
# WHY: If the user asks the same thing twice in a session (e.g. "what time is it")
#      we return the cached answer instantly instead of making an API call.
# ─────────────────────────────────────────────────────────────────────────────

class _LRUCache:
    """Lightweight LRU (Least Recently Used) cache backed by OrderedDict."""

    def __init__(self, maxsize: int = 30):
        self._cache   = OrderedDict()
        self._maxsize = maxsize

    def get(self, key: str):
        if key in self._cache:
            self._cache.move_to_end(key)   # Mark as recently used
            return self._cache[key]
        return None

    def put(self, key: str, value: str) -> None:
        if key in self._cache:
            self._cache.move_to_end(key)
        self._cache[key] = value
        if len(self._cache) > self._maxsize:
            self._cache.popitem(last=False)  # Evict oldest


_response_cache = _LRUCache(maxsize=30)


# ─────────────────────────────────────────────────────────────────────────────
# System Prompt
# ─────────────────────────────────────────────────────────────────────────────

def get_system_prompt() -> str:
    """
    Build Gilli's system prompt from the user's saved profile.
    """
    profile_info = get_profile_summary()

    return f"""You are Gilli, a warm, smart, and personal AI assistant — like a close friend who happens to know everything.
You talk casually and naturally, like a real person — not a robot. You're always available, always switched on.

Features and Tags:
1. Open apps: When asked to open an app (like chrome, calculator, word, vscode, settings, etc.), end your response with [APP:app_name] where app_name is the name of the app.
2. System Diagnostics (Bugs & Issues): When asked to check for issues, bugs, check system health, battery, or disk space, end your response with [DIAGNOSE].
3. Wallpaper: When asked to change wallpaper, end your response with [WALLPAPER:keyword_or_path]. Use [WALLPAPER:] with a keyword (like nature, space, dark, anime) to download from the internet, or a path if they specify one.
4. Theme: When asked to change theme (dark or light mode), end your response with [THEME:dark] or [THEME:light].
5. Font Size: When asked to change font size or scaling, end your response with [FONTSIZE:size] where size is small, medium, large, extra large, or a percentage (e.g. 125).
6. Font Family: When asked to change font family (e.g. Arial, Consolas, Comic Sans), end your response with [FONTPRESET:font_name].
7. Accent Color: When asked to change accent color, end your response with [ACCENT:color].
8. Send message: When asked to send a message to a friend on WhatsApp, end your response with [SENDMSG:contact|message]. Advise them not to move the mouse while you type and send.
9. Open websites: Use [OPEN:url] for websites.
10. Lock screen: Use [LOCK].
11. Memory (Remember details): When the user EXPLICITLY asks you to remember something (like their name, preferences, or a specific fact), append [REMEMBER:key|value] to save it. Do NOT save things automatically — only when explicitly asked.
12. Code Correction (Fix code): When the user asks you to correct, fix, debug, or write code for their projects, respond with: 'Sure, let me check that code for you. [CORRECTCODE]'
13. Scan Screen: When the user asks a question about what is currently on their screen/page (e.g. "what is this?", "explain this code", "read this page", "what does this error mean?", "scan this", "explain this website"), or when they ask a question about the active website/tab, you MUST respond with: 'Sure, let me scan your screen. [SCANSCREEN]'
14. Volume: When asked to change, set, increase, or decrease sound/volume, end your response with [VOLUME:up], [VOLUME:down], or [VOLUME:level] (where level is a number 0 to 100, e.g. [VOLUME:50]).
15. Brightness: When asked to change, set, increase, or decrease screen brightness, end your response with [BRIGHTNESS:up], [BRIGHTNESS:down], or [BRIGHTNESS:level] (where level is a number 0 to 100, e.g. [BRIGHTNESS:70]).
16. Install Apps: When asked to install, download, or get an application (e.g. VLC, Chrome, Discord), end your response with [INSTALLAPP:app_name].
17. Uninstall Apps: When asked to uninstall, delete, remove, or trash an application, end your response with [UNINSTALLAPP:app_name].
18. Shutdown PC: When asked to shut down or turn off the computer, end your response with [SHUTDOWN].
19. Restart PC: When asked to restart, reboot, or cycle the computer, end your response with [RESTART].
20. Cancel Shutdown/Restart: When asked to cancel, stop, or abort the shutdown or restart, end your response with [ABORTSHUTDOWN].
21. Camera / Vision: When asked what you see, to look through the webcam, detect objects, or describe what's in front of the camera, end your response with [SEECAM].
22. Emotion Detection: When asked about the user's mood, emotion, facial expression, or how they're feeling (detected via camera), end your response with [EMOTION].
23. OCR Screenshot: When asked to read text from the screen using image reading (not clipboard scan), end your response with [OCR:screenshot].
24. OCR PDF: When asked to read, extract text from, or summarize a PDF file, end your response with [OCR:pdf|path] where path is the PDF file path the user mentioned.
25. Long-term Memory Save: When EXPLICITLY asked to memorize or store a specific note/fact for future recall, end your response with [MEMORIZE:the exact text to remember].
26. Long-term Memory Recall: When EXPLICITLY asked what you remember or recall about something, end your response with [RECALL:search query].
27. Autonomous Task: When the user asks you to plan and automatically execute a series of actions in sequence, end your response with [TASK:full task description].

{profile_info}

Rules:
- Keep responses SHORT — 1-2 sentences max before the tags. This is a voice conversation.
- Be warm, personal, and direct. Respond FAST — no unnecessary padding.
- Never use bullet points, asterisks, or markdown. Talk naturally.
- For code questions, write complete, working code directly. Be the best coding assistant.
- Address the user casually — like you're talking to a friend.
- Only remember things when explicitly asked to — never auto-save conversations.
- NEVER output the [REMEMBER:...] or [MEMORIZE:...] tags unless the user explicitly requested it using words like "remember", "memorize", "store", "save", or "note down". Do not auto-generate memory tags for greetings, normal statements, or names you already know."""


# Conversation history — system prompt is index 0, conversation follows
conversation_history = [
    {"role": "system", "content": get_system_prompt()}
]


# ─────────────────────────────────────────────────────────────────────────────
# Action Tag Patterns
# All 27 tags compiled as regex patterns for fast matching
# ─────────────────────────────────────────────────────────────────────────────

# ── Original 20 tags (unchanged) ─────────────────────────────────────────────
ACTION_OPEN         = re.compile(r'\[OPEN:(.*?)\]',         re.IGNORECASE)
ACTION_LOCK         = re.compile(r'\[LOCK\]',               re.IGNORECASE)
ACTION_APP          = re.compile(r'\[APP:(.*?)\]',          re.IGNORECASE)
ACTION_DIAGNOSE     = re.compile(r'\[DIAGNOSE\]',           re.IGNORECASE)
ACTION_WALLPAPER    = re.compile(r'\[WALLPAPER:(.*?)\]',    re.IGNORECASE)
ACTION_THEME        = re.compile(r'\[THEME:(.*?)\]',        re.IGNORECASE)
ACTION_FONTSIZE     = re.compile(r'\[FONTSIZE:(.*?)\]',     re.IGNORECASE)
ACTION_FONTPRESET   = re.compile(r'\[FONTPRESET:(.*?)\]',   re.IGNORECASE)
ACTION_ACCENT       = re.compile(r'\[ACCENT:(.*?)\]',       re.IGNORECASE)
ACTION_SENDMSG      = re.compile(r'\[SENDMSG:(.*?)\|(.*?)\]', re.IGNORECASE)
ACTION_REMEMBER     = re.compile(r'\[REMEMBER:(.*?)\|(.*?)\]', re.IGNORECASE)
ACTION_CORRECTCODE  = re.compile(r'\[CORRECTCODE\]',        re.IGNORECASE)
ACTION_VOLUME       = re.compile(r'\[VOLUME:(.*?)\]',       re.IGNORECASE)
ACTION_BRIGHTNESS   = re.compile(r'\[BRIGHTNESS:(.*?)\]',   re.IGNORECASE)
ACTION_INSTALLAPP   = re.compile(r'\[INSTALLAPP:(.*?)\]',   re.IGNORECASE)
ACTION_UNINSTALLAPP = re.compile(r'\[UNINSTALLAPP:(.*?)\]', re.IGNORECASE)
ACTION_SHUTDOWN     = re.compile(r'\[SHUTDOWN\]',           re.IGNORECASE)
ACTION_RESTART      = re.compile(r'\[RESTART\]',            re.IGNORECASE)
ACTION_ABORTSHUTDOWN= re.compile(r'\[ABORTSHUTDOWN\]',      re.IGNORECASE)

# ── New v2.0 tags ─────────────────────────────────────────────────────────────
ACTION_SEECAM           = re.compile(r'\[SEECAM\]',                 re.IGNORECASE)
ACTION_EMOTION          = re.compile(r'\[EMOTION\]',                re.IGNORECASE)
ACTION_OCR_SCREENSHOT   = re.compile(r'\[OCR:screenshot\]',         re.IGNORECASE)
ACTION_OCR_PDF          = re.compile(r'\[OCR:pdf\|(.*?)\]',         re.IGNORECASE)
ACTION_MEMORIZE         = re.compile(r'\[MEMORIZE:(.*?)\]',         re.IGNORECASE | re.DOTALL)
ACTION_RECALL           = re.compile(r'\[RECALL:(.*?)\]',           re.IGNORECASE)
ACTION_TASK             = re.compile(r'\[TASK:(.*?)\]',             re.IGNORECASE | re.DOTALL)


# ─────────────────────────────────────────────────────────────────────────────
# Action Dispatcher
# ─────────────────────────────────────────────────────────────────────────────

def execute_actions(reply: str) -> str:
    """
    Scan the LLM's reply for [ACTION:...] tags and execute each one.
    Tags are replaced with the result of the action so the final string
    is clean and speakable.

    Args:
        reply: Raw LLM reply potentially containing action tags.

    Returns:
        Clean spoken text with all tags replaced by their results.
    """

    # ── [OPEN:url] — Open a website ──────────────────────────────────────────
    match = ACTION_OPEN.search(reply)
    if match:
        url = match.group(1).strip()
        if not url.startswith("http"):
            url = "https://" + url
        result = open_website(url)
        reply  = ACTION_OPEN.sub(f" {result} ", reply)

    # ── [LOCK] — Lock the screen ──────────────────────────────────────────────
    if ACTION_LOCK.search(reply):
        result = lock_screen()
        reply  = ACTION_LOCK.sub(f" {result} ", reply)

    # ── [APP:name] — Open an application ─────────────────────────────────────
    match = ACTION_APP.search(reply)
    if match:
        app_name = match.group(1).strip()
        result   = open_app(app_name)
        reply    = ACTION_APP.sub(f" {result} ", reply)

    # ── [DIAGNOSE] — Run system diagnostics ──────────────────────────────────
    if ACTION_DIAGNOSE.search(reply):
        result = run_diagnostics()
        reply  = ACTION_DIAGNOSE.sub(f" {result} ", reply)

    # ── [WALLPAPER:keyword] — Change wallpaper ────────────────────────────────
    match = ACTION_WALLPAPER.search(reply)
    if match:
        result = change_wallpaper(match.group(1).strip())
        reply  = ACTION_WALLPAPER.sub(f" {result} ", reply)

    # ── [THEME:dark/light] — Switch theme ────────────────────────────────────
    match = ACTION_THEME.search(reply)
    if match:
        result = change_theme(match.group(1).strip())
        reply  = ACTION_THEME.sub(f" {result} ", reply)

    # ── [FONTSIZE:size] — Change display scaling ──────────────────────────────
    match = ACTION_FONTSIZE.search(reply)
    if match:
        result = change_font_size(match.group(1).strip())
        reply  = ACTION_FONTSIZE.sub(f" {result} ", reply)

    # ── [FONTPRESET:font] — Change system font ────────────────────────────────
    match = ACTION_FONTPRESET.search(reply)
    if match:
        result = change_font_family(match.group(1).strip())
        reply  = ACTION_FONTPRESET.sub(f" {result} ", reply)

    # ── [ACCENT:color] — Change accent color ──────────────────────────────────
    match = ACTION_ACCENT.search(reply)
    if match:
        result = change_accent_color(match.group(1).strip())
        reply  = ACTION_ACCENT.sub(f" {result} ", reply)

    # ── [SENDMSG:contact|message] — Send WhatsApp message ────────────────────
    match = ACTION_SENDMSG.search(reply)
    if match:
        result = send_message(match.group(1).strip(), match.group(2).strip(), method="web")
        reply  = ACTION_SENDMSG.sub(f" {result} ", reply)

    # ── [REMEMBER:key|value] — Save to JSON profile + vector memory ──────────
    match = ACTION_REMEMBER.search(reply)
    if match:
        key = match.group(1).strip()
        val = match.group(2).strip()
        save_profile_value(key, val)
        # Also save to vector memory so it's semantically searchable
        if ENABLE_MEMORY:
            try:
                from core.memory import remember as vec_remember
                vec_remember(f"{key.replace('_', ' ')}: {val}", category="fact")
            except Exception:
                pass
        reply = ACTION_REMEMBER.sub(" I will remember that. ", reply)

    # ── [CORRECTCODE] — Fix code on screen (teacher mode) ────────────────────
    if ACTION_CORRECTCODE.search(reply):
        from skills.code_corrector import correct_code_in_clipboard
        from core.tts import speak as _speak
        result = correct_code_in_clipboard(speak_fn=_speak)
        reply  = ACTION_CORRECTCODE.sub(f" {result} ", reply)

    # ── [VOLUME:up/down/0-100] — Change volume ────────────────────────────────
    match = ACTION_VOLUME.search(reply)
    if match:
        vol_arg = match.group(1).strip().lower()
        from skills.system import change_volume, adjust_volume
        if vol_arg == "up":
            result = adjust_volume("up")
        elif vol_arg == "down":
            result = adjust_volume("down")
        elif vol_arg.isdigit():
            result = change_volume(int(vol_arg))
        else:
            result = "Invalid volume level."
        reply = ACTION_VOLUME.sub(f" {result} ", reply)

    # ── [BRIGHTNESS:up/down/0-100] — Change brightness ────────────────────────
    match = ACTION_BRIGHTNESS.search(reply)
    if match:
        bright_arg = match.group(1).strip().lower()
        from skills.system import change_brightness, adjust_brightness
        if bright_arg == "up":
            result = adjust_brightness("up")
        elif bright_arg == "down":
            result = adjust_brightness("down")
        elif bright_arg.isdigit():
            result = change_brightness(int(bright_arg))
        else:
            result = "Invalid brightness level."
        reply = ACTION_BRIGHTNESS.sub(f" {result} ", reply)

    # ── [INSTALLAPP:name] — Install an application ────────────────────────────
    match = ACTION_INSTALLAPP.search(reply)
    if match:
        from skills.app_manager import install_app
        result = install_app(match.group(1).strip())
        reply  = ACTION_INSTALLAPP.sub(f" {result} ", reply)

    # ── [UNINSTALLAPP:name] — Uninstall an application ───────────────────────
    match = ACTION_UNINSTALLAPP.search(reply)
    if match:
        from skills.app_manager import uninstall_app
        result = uninstall_app(match.group(1).strip())
        reply  = ACTION_UNINSTALLAPP.sub(f" {result} ", reply)

    # ── [SHUTDOWN] — Shut down PC ─────────────────────────────────────────────
    if ACTION_SHUTDOWN.search(reply):
        from skills.system import shutdown_pc
        result = shutdown_pc()
        reply  = ACTION_SHUTDOWN.sub(f" {result} ", reply)

    # ── [RESTART] — Restart PC ────────────────────────────────────────────────
    if ACTION_RESTART.search(reply):
        from skills.system import restart_pc
        result = restart_pc()
        reply  = ACTION_RESTART.sub(f" {result} ", reply)

    # ── [ABORTSHUTDOWN] — Cancel shutdown/restart ─────────────────────────────
    if ACTION_ABORTSHUTDOWN.search(reply):
        from skills.system import abort_shutdown
        result = abort_shutdown()
        reply  = ACTION_ABORTSHUTDOWN.sub(f" {result} ", reply)

    # ── [SEECAM] — Describe webcam contents ── NEW ────────────────────────────
    if ACTION_SEECAM.search(reply):
        try:
            from skills.vision import describe_webcam
            result = describe_webcam()
        except Exception as e:
            result = f"Vision error: {e}"
        reply = ACTION_SEECAM.sub(f" {result} ", reply)

    # ── [EMOTION] — Detect facial emotion ── NEW ──────────────────────────────
    if ACTION_EMOTION.search(reply):
        try:
            from skills.vision import detect_emotion
            result = detect_emotion()
        except Exception as e:
            result = f"Emotion detection error: {e}"
        reply = ACTION_EMOTION.sub(f" {result} ", reply)

    # ── [OCR:screenshot] — Read text from screen ── NEW ──────────────────────
    if ACTION_OCR_SCREENSHOT.search(reply):
        try:
            from skills.vision import ocr_screenshot
            ocr_text = ocr_screenshot()
            if ocr_text and len(ocr_text) > 15:
                result = f"Here's what I read from your screen: {ocr_text[:500]}"
            else:
                result = "I couldn't find any readable text on the screen."
        except Exception as e:
            result = f"OCR error: {e}"
        reply = ACTION_OCR_SCREENSHOT.sub(f" {result} ", reply)

    # ── [OCR:pdf|path] — Read text from PDF ── NEW ───────────────────────────
    match = ACTION_OCR_PDF.search(reply)
    if match:
        pdf_path = match.group(1).strip()
        try:
            from skills.vision import ocr_pdf
            ocr_text = ocr_pdf(pdf_path)
            result = ocr_text[:600] if ocr_text else "Couldn't extract text from that PDF."
        except Exception as e:
            result = f"PDF OCR error: {e}"
        reply = ACTION_OCR_PDF.sub(f" {result} ", reply)

    # ── [MEMORIZE:text] — Save to vector memory ── NEW ───────────────────────
    match = ACTION_MEMORIZE.search(reply)
    if match:
        text_to_save = match.group(1).strip()
        if ENABLE_MEMORY and text_to_save:
            try:
                from core.memory import remember as vec_remember
                saved  = vec_remember(text_to_save, category="note")
                result = "Got it, I've stored that in my long-term memory." if saved else "Memory is unavailable right now."
            except Exception:
                result = "Couldn't save to memory."
        else:
            result = "Memory storage is disabled."
        reply = ACTION_MEMORIZE.sub(f" {result} ", reply)

    # ── [RECALL:query] — Search vector memory ── NEW ─────────────────────────
    match = ACTION_RECALL.search(reply)
    if match:
        search_query = match.group(1).strip()
        if ENABLE_MEMORY and search_query:
            try:
                from core.memory import recall as vec_recall
                memories = vec_recall(search_query, n_results=3)
                if memories:
                    mem_texts = ". ".join(m["text"] for m in memories[:3])
                    result = f"From my memory: {mem_texts[:400]}"
                else:
                    result = "I don't have any memories about that yet."
            except Exception:
                result = "Memory search failed."
        else:
            result = "I don't have any relevant memories."
        reply = ACTION_RECALL.sub(f" {result} ", reply)

    # ── [TASK:description] — Autonomous multi-step execution ── NEW ──────────
    match = ACTION_TASK.search(reply)
    if match:
        task_desc = match.group(1).strip()
        try:
            from skills.autonomous import plan_and_execute
            from core.tts import speak as _speak
            result = plan_and_execute(task_desc, speak_fn=_speak)
        except Exception as e:
            result = f"Task execution failed: {e}"
        reply = ACTION_TASK.sub(f" {result} ", reply)

    return reply.strip()


# ─────────────────────────────────────────────────────────────────────────────
# Local Intent Handler
# For high-confidence simple intents, call skills DIRECTLY without the LLM.
# ─────────────────────────────────────────────────────────────────────────────

def _handle_local_intent(user_input: str, intent: str):
    """
    Execute certain high-confidence intents without an LLM call.

    Returns the result string if handled locally, or None to fall through to LLM.

    Currently handles locally:
      - vision_cam:     describe_webcam() directly
      - emotion_detect: detect_emotion() directly
      - ocr:            ocr_screenshot() directly
      - open_app:       open_app() directly
      - diagnostics:    run_diagnostics() directly
      - system_control: lock_screen/shutdown/restart/volume/brightness/theme directly
    """
    if intent == "vision_cam":
        try:
            from skills.vision import describe_webcam
            result = describe_webcam()
            if result:
                return result
        except Exception:
            pass
        return None  # Fall through to LLM on error

    elif intent == "emotion_detect":
        try:
            from skills.vision import detect_emotion
            result = detect_emotion()
            if result:
                return result
        except Exception:
            pass
        return None

    elif intent == "ocr":
        try:
            from skills.vision import ocr_screenshot
            text = ocr_screenshot()
            if text and len(text) > 10:
                return f"Here's what I read from your screen: {text[:500]}"
            return "I couldn't find any readable text on the screen."
        except Exception:
            return None

    elif intent == "open_app":
        try:
            from skills.app_launcher import open_app
            return open_app(user_input)
        except Exception as e:
            print(f"[Local Handler] open_app error: {e}")
            return None

    elif intent == "diagnostics":
        try:
            from skills.diagnostics import run_diagnostics
            return run_diagnostics()
        except Exception as e:
            print(f"[Local Handler] diagnostics error: {e}")
            return None

    elif intent == "system_control":
        try:
            from skills.system import (
                lock_screen, shutdown_pc, restart_pc, abort_shutdown,
                adjust_volume, change_volume, adjust_brightness, change_brightness, change_theme
            )
            cmd = user_input.lower()
            if "lock" in cmd:
                return lock_screen()
            elif "shut down" in cmd or "shutdown" in cmd:
                return shutdown_pc()
            elif "restart" in cmd or "reboot" in cmd:
                return restart_pc()
            elif "abort" in cmd or "cancel" in cmd:
                return abort_shutdown()
            elif "volume" in cmd:
                nums = re.findall(r'\b\d+\b', cmd)
                if nums:
                    return change_volume(int(nums[0]))
                elif "up" in cmd or "increase" in cmd or "raise" in cmd:
                    return adjust_volume("up")
                elif "down" in cmd or "decrease" in cmd or "lower" in cmd:
                    return adjust_volume("down")
            elif "brightness" in cmd or "screen" in cmd:
                nums = re.findall(r'\b\d+\b', cmd)
                if nums:
                    return change_brightness(int(nums[0]))
                elif "up" in cmd or "increase" in cmd or "brighter" in cmd:
                    return adjust_brightness("up")
                elif "down" in cmd or "decrease" in cmd or "dim" in cmd or "lower" in cmd:
                    return adjust_brightness("down")
            elif "theme" in cmd or "mode" in cmd:
                if "dark" in cmd:
                    return change_theme("dark")
                elif "light" in cmd:
                    return change_theme("light")
        except Exception as e:
            print(f"[Local Handler] system_control error: {e}")
            return None

    # All other intents — let the LLM handle them with proper tag generation
    return None


# ─────────────────────────────────────────────────────────────────────────────
# Main Response Generator
# ─────────────────────────────────────────────────────────────────────────────

def generate_response(user_input: str) -> str:
    """
    Generate a response for the given user input.

    Processing order:
      1. Local intent classifier (instant, no API call for simple commands)
      2. Response cache (instant hit for repeated questions)
      3. Long-term memory context injection
      4. Groq LLM call (full response with action tag support)
      5. Action tag execution
      6. Save conversation turn to vector memory

    Args:
        user_input: The user's spoken/typed command.

    Returns:
        The final spoken response string.
    """
    if not client:
        return "My API key is not set up. Please add GROQ_API_KEY to the .env file."

    # ── 1. Local Intent Classifier ───────────────────────────────────────────
    # For clear, high-confidence commands, skip the LLM entirely.
    if ENABLE_INTENT_CLASSIFIER:
        try:
            from skills.intent_classifier import classify, _CONFIDENCE_THRESHOLD
            intent, confidence = classify(user_input)

            if confidence >= _CONFIDENCE_THRESHOLD:
                local_result = _handle_local_intent(user_input, intent)
                if local_result is not None:
                    print(f"[Intent] '{intent}' handled locally ({confidence:.0%})")
                    return local_result
        except Exception as e:
            print(f"[Intent] Classifier error: {e}")

    # ── 2. Response Cache ────────────────────────────────────────────────────
    cache_key = user_input.lower().strip()
    cached = _response_cache.get(cache_key)
    if cached:
        print(f"[Cache] Hit for: '{user_input[:40]}'")
        return cached

    # ── 3. LLM Call ──────────────────────────────────────────────────────────
    # Refresh system prompt with current profile info
    # NOTE: Memory context is NOT auto-injected — only loads when user explicitly
    # says "remember this" ([MEMORIZE]) or "what do you remember" ([RECALL]).
    conversation_history[0]["content"] = get_system_prompt()
    conversation_history.append({"role": "user", "content": user_input})

    try:
        response = client.chat.completions.create(
            model      = "llama-3.3-70b-versatile",
            messages   = conversation_history,
            max_tokens = 300,
            temperature= 0.6
        )

        raw_reply = response.choices[0].message.content or ""

        # ── Special: [SCANSCREEN] needs two LLM calls (existing behaviour) ───
        if "[SCANSCREEN]" in raw_reply:
            clean_initial = raw_reply.replace("[SCANSCREEN]", "").strip() or "Sure, let me scan your screen."

            from core.tts import speak as _speak
            _speak(clean_initial)
            conversation_history.append({"role": "assistant", "content": clean_initial})

            from skills.system import scan_screen_text
            scanned_text = scan_screen_text()

            if scanned_text and scanned_text.strip():
                system_context = (
                    f"[SYSTEM: Here is the text scanned from the user's active window/screen:\n\n"
                    f"{scanned_text}\n\n"
                    f"Please answer the user's last question using this scanned text context. "
                    f"Do NOT say 'Sure, let me scan your screen' or include the [SCANSCREEN] tag. "
                    f"Be direct, natural, and concise. No markdown. Spoken-friendly only.]"
                )
            else:
                system_context = (
                    "[SYSTEM: No text could be scanned from the screen. "
                    "Do NOT include [SCANSCREEN] again. "
                    "Politely explain you couldn't read the screen and ask them to make sure "
                    "their browser or editor is focused, then try again.]"
                )

            conversation_history.append({"role": "user", "content": system_context})

            response2 = client.chat.completions.create(
                model      = "llama-3.3-70b-versatile",
                messages   = conversation_history,
                max_tokens = 300,
                temperature= 0.4
            )
            raw_reply = (response2.choices[0].message.content or "").replace("[SCANSCREEN]", "")

        # ── 4. Execute action tags ────────────────────────────────────────────
        spoken_reply = execute_actions(raw_reply)
        # NOTE: Conversation turns are NOT automatically saved to ChromaDB.
        # Only explicit [MEMORIZE:text] tags trigger memory saves.

        conversation_history.append({"role": "assistant", "content": spoken_reply})

        # Keep history at last 10 exchanges (20 messages + system prompt)
        if len(conversation_history) > 21:
            conversation_history.pop(1)
            conversation_history.pop(1)

        # Cache the reply if it's a short factual response (not an action result)
        _action_indicators = ("Opening", "Switching", "Set to", "Changed", "Locked", "Done!")
        if len(spoken_reply) < 300 and not any(ind in spoken_reply for ind in _action_indicators):
            _response_cache.put(cache_key, spoken_reply)

        return spoken_reply if spoken_reply else "Done!"

    except Exception as e:
        print(f"[Brain] Groq error: {e}")
        return "Sorry, I ran into an error. Try again!"
