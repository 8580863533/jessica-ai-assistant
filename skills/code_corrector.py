"""
code_corrector.py — Gilli Teacher-Mode Code Correction
======================================================
Works on ANY screen — Replit, CodePen, VS Code, Notepad, any website.

How it works:
  1. Presses Ctrl+A to select ALL code on screen in the active window
  2. Presses Ctrl+C to copy it
  3. Sends it to Groq AI (teacher mode) for correction + explanation
  4. Presses Ctrl+A then Ctrl+V to replace ALL content with fixed code
  5. Speaks the teacher explanation aloud

Two ways to trigger:
  - Voice: Say "fix my code" / "correct this code" / "there's a bug"
  - Hotkey: Press Ctrl+Shift+F (works from anywhere)
"""

import re
import time
import threading
import pyperclip
import pyautogui
from groq import Groq
from config.settings import GROQ_API_KEY

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.05

# ── AI Teacher Prompt ─────────────────────────────────────────────────────────
TEACHER_SYSTEM_PROMPT = """You are Gilli, a friendly but strict coding teacher — like a senior developer reviewing a student's code.

When given code, you MUST:
1. Fix ALL errors: syntax errors, logical bugs, bad indentation, undefined variables, wrong function calls, missing imports, typos in keywords, etc.
2. Improve obvious bad practices (e.g. bare `except:` → `except Exception as e:`)
3. Keep the code structure and intent as close to the original as possible — don't rewrite from scratch.

Respond in this EXACT format (no deviation, no extra text before or after):

CORRECTED_CODE:
<the full corrected code here — raw code, NO markdown fences like ```python>

TEACHER_NOTE:
<A short casual explanation (2-4 sentences) of what was wrong and what you fixed. Talk like a teacher to a student. Example: "You had a missing colon after the if statement and used = instead of == for comparison. Also your indentation was off on line 4. Fixed all of that!">

If the code has NO errors:
CORRECTED_CODE:
<original code unchanged>

TEACHER_NOTE:
Your code looks good! I didn't find any issues.
"""


def _strip_fences(code: str) -> str:
    """Remove markdown code fences if the model adds them anyway."""
    code = code.strip()
    if code.startswith("```"):
        lines = code.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        code = "\n".join(lines).strip()
    return code


def _parse_teacher_response(raw: str):
    """Parse (corrected_code, teacher_note) from AI response."""
    code_match = re.search(
        r'CORRECTED_CODE:\s*(.*?)(?=TEACHER_NOTE:|$)',
        raw, re.DOTALL | re.IGNORECASE
    )
    note_match = re.search(
        r'TEACHER_NOTE:\s*(.*?)$',
        raw, re.DOTALL | re.IGNORECASE
    )
    if not code_match:
        return None, "I couldn't parse the corrected code. Please try again."
    corrected = _strip_fences(code_match.group(1).strip())
    note = note_match.group(1).strip() if note_match else "Code corrected!"
    return corrected, note


def _grab_screen_code() -> str:
    """
    Grab all code from the currently active window/editor/website.
    Uses Ctrl+A → Ctrl+C to select and copy everything on screen.
    Returns the grabbed text, or empty string if nothing found.
    """
    # Save whatever is already in clipboard so we can check if we got new content
    old_clip = pyperclip.paste()
    pyperclip.copy("")   # Clear clipboard first

    time.sleep(0.2)
    pyautogui.hotkey("ctrl", "a")   # Select all
    time.sleep(0.3)
    pyautogui.hotkey("ctrl", "c")   # Copy
    time.sleep(0.5)

    grabbed = pyperclip.paste()

    # If clipboard unchanged, the Ctrl+A didn't work (some editors use Cmd+A etc.)
    if not grabbed or grabbed == old_clip:
        return grabbed or ""

    return grabbed


def correct_code_on_screen(speak_fn=None) -> str:
    """
    Main function: grabs code from active screen, corrects it, pastes it back.
    Works on Replit, CodePen, VS Code, Notepad, any website with a code editor.

    Args:
        speak_fn: Optional speak callable — teacher note will be spoken immediately.

    Returns:
        Teacher's explanation string.
    """
    if not GROQ_API_KEY:
        return "My Groq API key is missing. Please add it to the dot-env file."

    # ── Step 1: Grab code from screen ──────────────────────────────────────
    code = _grab_screen_code()

    if not code or not code.strip():
        pyautogui.press("escape")
        return "I couldn't read any code from the screen. Make sure your code editor or website is focused and try again."

    if len(code) > 12000:
        pyautogui.press("escape")
        return "There's a lot of code here. Please select just the section you want me to fix, copy it, then say fix my code."

    # ── Step 2: Send to Groq AI ─────────────────────────────────────────────
    client = Groq(api_key=GROQ_API_KEY)

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": TEACHER_SYSTEM_PROMPT},
                {"role": "user", "content": f"Fix this code:\n\n{code}"}
            ],
            max_tokens=3000,
            temperature=0.1
        )

        raw_reply = response.choices[0].message.content or ""
        corrected_code, teacher_note = _parse_teacher_response(raw_reply)

        if corrected_code is None:
            pyautogui.press("escape")
            return teacher_note

        # ── Step 3: Replace code on screen with corrected version ───────────
        pyperclip.copy(corrected_code)
        time.sleep(0.3)

        pyautogui.hotkey("ctrl", "a")   # Select all existing code
        time.sleep(0.2)
        pyautogui.hotkey("ctrl", "v")   # Paste corrected code
        time.sleep(0.2)

        # ── Step 4: Speak teacher note ───────────────────────────────────────
        if speak_fn and callable(speak_fn):
            threading.Thread(target=speak_fn, args=(teacher_note,), daemon=True).start()

        return teacher_note

    except Exception as e:
        pyautogui.press("escape")
        return f"Sorry, I hit an error while fixing your code: {e}"


# Keep backward-compat alias for brain.py
def correct_code_in_clipboard(speak_fn=None) -> str:
    """Alias — now grabs from screen instead of clipboard only."""
    return correct_code_on_screen(speak_fn=speak_fn)


# ── Global Hotkey Listener (Ctrl+Shift+F) ─────────────────────────────────────
def start_hotkey_listener(speak_fn=None):
    """
    Runs as a daemon thread.
    Press Ctrl+Shift+F anywhere → Gilli reads and fixes code on screen.
    """
    try:
        import keyboard
    except ImportError:
        print("Install 'keyboard' package: pip install keyboard")
        return

    def _on_hotkey():
        try:
            if speak_fn:
                speak_fn("Let me fix that code for you.")
            result = correct_code_on_screen(speak_fn=speak_fn)
            # If correction failed (empty screen etc.), speak the error
            if any(w in result.lower() for w in ["couldn't", "empty", "missing", "error"]):
                if speak_fn:
                    speak_fn(result)
        except Exception as e:
            print(f"Hotkey handler error: {e}")

    keyboard.add_hotkey("ctrl+shift+f", _on_hotkey, suppress=False)
    print("Gilli: Ctrl+Shift+F hotkey active — press anytime to fix code on screen!")
    keyboard.wait()


def start_hotkey_listener_in_background(speak_fn=None):
    """Launch hotkey listener in a daemon thread."""
    t = threading.Thread(target=start_hotkey_listener, args=(speak_fn,), daemon=True)
    t.start()
    return t
