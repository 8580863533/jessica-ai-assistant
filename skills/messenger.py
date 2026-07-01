"""
Messenger skill — automates sending WhatsApp messages via keyboard/mouse automation.

Supports two methods:
  • 'web'     — opens WhatsApp Web in the default browser
  • 'desktop' — launches the WhatsApp Desktop app

Safety: call `prepare_message()` first to get a spoken confirmation prompt.
        Only call `send_message()` after the user confirms.
"""

import time
import subprocess
import webbrowser
from typing import Optional

import pyautogui
import pyperclip

# ── PyAutoGUI safety & timing ──────────────────────────────────────────────
pyautogui.FAILSAFE = True          # move mouse to top-left corner to abort
pyautogui.PAUSE = 0.5              # 500 ms pause between every pyautogui call


# ── Helpers ─────────────────────────────────────────────────────────────────

def _safe_type(text: str, interval: float = 0.02) -> None:
    """Type *text* character-by-character.

    Falls back to clipboard paste (Ctrl+V) for strings that contain
    non-ASCII characters, because ``pyautogui.write()`` only handles
    basic ASCII reliably.
    """
    try:
        # Fast path — ASCII-only
        text.encode("ascii")
        pyautogui.write(text, interval=interval)
    except UnicodeEncodeError:
        # Fallback — copy to clipboard and paste
        pyperclip.copy(text)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.3)


# ── WhatsApp Web ────────────────────────────────────────────────────────────

def send_whatsapp_web(contact: str, message: str) -> str:
    """Send a WhatsApp message through WhatsApp Web in the default browser.

    Args:
        contact: Display name of the contact or group.
        message: The text message to send.

    Returns:
        A natural-language confirmation string suitable for TTS.
    """
    try:
        # 1. Open WhatsApp Web
        webbrowser.open("https://web.whatsapp.com")

        # 2. Wait for the page (and possible QR scan) to load.
        #    This is generous — WhatsApp Web can be slow on first load.
        time.sleep(12)

        # Focus the browser viewport first
        width, height = pyautogui.size()
        pyautogui.click(width // 2, height // 2)
        time.sleep(1)

        # 3. Open the search overlay with Ctrl+Alt+/ (WhatsApp Web native search shortcut)
        #    and type the contact name.
        pyautogui.hotkey("ctrl", "alt", "/")
        time.sleep(1)

        _safe_type(contact)
        time.sleep(2)  # let search results populate

        # 4. Select the first result
        pyautogui.press("enter")
        time.sleep(1.5)

        # 5. The message input box should now be focused.
        #    Type the message and send it.
        _safe_type(message)
        time.sleep(0.3)
        pyautogui.press("enter")

        return f"Done! I sent your message to {contact}."

    except pyautogui.FailSafeException:
        return "I stopped because you moved the mouse to the corner. Message was not sent."
    except Exception as e:
        return f"Something went wrong while sending the message: {e}"


# ── WhatsApp Desktop ───────────────────────────────────────────────────────

def send_whatsapp_desktop(contact: str, message: str) -> str:
    """Send a WhatsApp message through the WhatsApp Desktop app.

    Args:
        contact: Display name of the contact or group.
        message: The text message to send.

    Returns:
        A natural-language confirmation string suitable for TTS.
    """
    try:
        # 1. Launch WhatsApp Desktop (Windows Store or standalone installer)
        subprocess.Popen(
            ["cmd", "/c", "start", "whatsapp:"],
            shell=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        # 2. Wait for the app to come to the foreground
        time.sleep(6)

        # 3. Open the search / new-chat bar (Ctrl+K works on recent versions,
        #    fall back to clicking the search area isn't needed for now).
        pyautogui.hotkey("ctrl", "k")
        time.sleep(1)

        # 4. Type contact name and wait for results
        _safe_type(contact)
        time.sleep(2)

        # 5. Select first result
        pyautogui.press("enter")
        time.sleep(1.5)

        # 6. Type and send the message
        _safe_type(message)
        time.sleep(0.3)
        pyautogui.press("enter")

        return f"Done! I sent your message to {contact}."

    except pyautogui.FailSafeException:
        return "I stopped because you moved the mouse to the corner. Message was not sent."
    except FileNotFoundError:
        return "It looks like WhatsApp Desktop isn't installed on this PC."
    except Exception as e:
        return f"Something went wrong while sending the message: {e}"


# ── Router ──────────────────────────────────────────────────────────────────

def send_message(contact: str, message: str, method: str = "web") -> str:
    """Route a WhatsApp message to the chosen automation method.

    Args:
        contact: Display name of the contact or group.
        message: The text message to send.
        method:  ``'web'`` for WhatsApp Web, ``'desktop'`` for the native app.

    Returns:
        A natural-language confirmation (or error) string for TTS.
    """
    method = method.strip().lower()

    if method == "web":
        return send_whatsapp_web(contact, message)
    elif method == "desktop":
        return send_whatsapp_desktop(contact, message)
    else:
        return (
            f"I don't know the method '{method}'. "
            "Please say web or desktop."
        )


# ── Safety / confirmation ──────────────────────────────────────────────────

def prepare_message(contact: str, message: str) -> str:
    """Return a spoken confirmation prompt *before* actually sending.

    The brain should call this first and only proceed to ``send_message()``
    when the user confirms.

    Args:
        contact: Display name of the contact or group.
        message: The text message to send.

    Returns:
        A natural-language confirmation prompt for TTS.
    """
    return (
        f"I'm going to send the message \"{message}\" "
        f"to {contact} on WhatsApp. Should I go ahead?"
    )


# ── Generic typing utility ─────────────────────────────────────────────────

def type_text(text: str) -> str:
    """Type *text* at the current cursor position using GUI automation.

    Handles non-ASCII characters by falling back to a clipboard paste.

    Args:
        text: The string to type.

    Returns:
        A natural-language confirmation string for TTS.
    """
    try:
        _safe_type(text, interval=0.02)
        return "Done, I typed that out for you."
    except pyautogui.FailSafeException:
        return "I stopped because you moved the mouse to the corner."
    except Exception as e:
        return f"Something went wrong while typing: {e}"
