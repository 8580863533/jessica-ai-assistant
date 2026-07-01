"""
system.py — System Skills for Gilli AI
"""
import os
import re
import time
import ctypes
import subprocess
import webbrowser
import pyperclip
import pyautogui
import win32gui
import win32con
import win32process
import psutil

# ── Track opened URLs so we don't open duplicate tabs ────────────────────────
_opened_urls: dict[str, str] = {}   # domain → full URL


def _get_domain(url: str) -> str:
    """Extract base domain from a URL for deduplication."""
    url = url.lower().strip()
    url = re.sub(r'^https?://', '', url)
    url = re.sub(r'^www\.', '', url)
    domain = url.split('/')[0].split('?')[0]
    return domain


def find_and_focus_browser(url: str) -> bool:
    """
    Search for open browser windows (Chrome, Edge, Firefox, Brave, Opera).
    If a window's title matches the domain keyword, focus it and switch to the URL.
    If not, but a browser window is running, focus it and open a new tab.
    Returns True if successfully focused/reused, False otherwise.
    """
    domain = _get_domain(url)
    # Get base name, e.g. "youtube" from "youtube.com"
    keyword = domain.split('.')[0] if '.' in domain else domain
    if not keyword:
        keyword = domain

    browser_processes = {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe"}
    browser_windows = []

    def enum_callback(hwnd, extra):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title:
                try:
                    _, pid = win32process.GetWindowThreadProcessId(hwnd)
                    proc = psutil.Process(pid)
                    pname = proc.name().lower()
                    if pname in browser_processes or "chrome" in title.lower() or "edge" in title.lower():
                        browser_windows.append((hwnd, title, pname))
                except Exception:
                    pass

    win32gui.EnumWindows(enum_callback, None)

    if not browser_windows:
        return False

    # Step 1: Look for a browser window whose title contains the keyword (e.g. "youtube")
    match_hwnd = None
    for hwnd, title, pname in browser_windows:
        if keyword.lower() in title.lower():
            match_hwnd = hwnd
            break

    if match_hwnd:
        try:
            if win32gui.IsIconic(match_hwnd):
                win32gui.ShowWindow(match_hwnd, win32con.SW_RESTORE)
            else:
                win32gui.ShowWindow(match_hwnd, win32con.SW_SHOW)

            # Alt key bypass for SetForegroundWindow restriction
            pyautogui.press('alt')
            win32gui.SetForegroundWindow(match_hwnd)
            time.sleep(0.3)

            # Focus address bar, paste URL, and hit enter
            pyautogui.hotkey('ctrl', 'l')
            time.sleep(0.2)
            pyperclip.copy(url)
            pyautogui.hotkey('ctrl', 'a')
            time.sleep(0.1)
            pyautogui.hotkey('ctrl', 'v')
            time.sleep(0.1)
            pyautogui.press('enter')
            return True
        except Exception:
            pass

    # Step 2: No exact match, but we have a browser. Focus it and open a new tab
    hwnd, title, pname = browser_windows[0]
    try:
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        else:
            win32gui.ShowWindow(hwnd, win32con.SW_SHOW)

        pyautogui.press('alt')
        win32gui.SetForegroundWindow(hwnd)
        time.sleep(0.3)

        pyautogui.hotkey('ctrl', 't')
        time.sleep(0.3)
        pyperclip.copy(url)
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(0.1)
        pyautogui.press('enter')
        return True
    except Exception:
        return False


def open_website(url: str) -> str:
    """
    Open a URL in the browser.
    If the same domain is already open, switch to that tab instead of
    opening a new one — prevents duplicate tabs for repeated questions.
    """
    if not url.startswith("http"):
        url = "https://" + url

    domain = _get_domain(url)
    site_name = domain.replace(".com", "").replace(".org", "").replace(".net", "").title()

    # Try to find and focus/reuse an existing browser tab/window
    if find_and_focus_browser(url):
        _opened_urls[domain] = url
        return f"Switching to {site_name}."

    # ── Open fresh tab (fallback if browser not open) ──────────────────────
    webbrowser.open(url)
    _opened_urls[domain] = url
    return f"Opening {site_name} for you."


def scan_screen_text() -> str:
    """
    Grabs all text from the currently active window by selecting all and copying.
    Deselects text afterwards using 'escape' so the screen doesn't stay highlighted.
    """
    old_clip = pyperclip.paste()
    pyperclip.copy("")   # Clear clipboard

    try:
        time.sleep(0.3)
        pyautogui.hotkey("ctrl", "a")   # Select all
        time.sleep(0.2)
        pyautogui.hotkey("ctrl", "c")   # Copy
        time.sleep(0.3)
        
        scanned = pyperclip.paste()
        pyautogui.press("escape")      # Deselect text
        
        if not scanned or scanned == old_clip:
            pyperclip.copy(old_clip)   # Restore original clipboard
            return ""
            
        pyperclip.copy(old_clip)       # Restore original clipboard
        return scanned
    except Exception:
        try:
            pyperclip.copy(old_clip)
        except Exception:
            pass
        return ""


def reset_opened_urls():
    """Call this to clear the tab memory (e.g. when browser is closed)."""
    _opened_urls.clear()


def get_current_volume() -> int:
    """Get the current master volume level (0 to 100)."""
    try:
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        volume = interface.QueryInterface(IAudioEndpointVolume)
        val = volume.GetMasterVolumeLevelScalar()
        return int(round(val * 100))
    except Exception:
        return 50


def change_volume(level: int) -> str:
    """Set the system master volume level (0 to 100)."""
    try:
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        volume = interface.QueryInterface(IAudioEndpointVolume)
        
        level = max(0, min(100, level))
        volume.SetMasterVolumeLevelScalar(level / 100.0, None)
        return f"Volume set to {level} percent."
    except Exception as e:
        return f"Sorry, I couldn't change the volume: {e}"


def adjust_volume(direction: str, amount: int = 15) -> str:
    """Increase or decrease volume level by a relative amount."""
    current = get_current_volume()
    if direction == "up":
        new_val = current + amount
    else:
        new_val = current - amount
    return change_volume(new_val)


def get_current_brightness() -> int:
    """Get the current screen brightness level (0 to 100)."""
    try:
        cmd = 'powershell -Command "(Get-WmiObject -Namespace root/wmi -Class WmiMonitorBrightness).CurrentBrightness"'
        res = subprocess.run(cmd, capture_output=True, text=True, shell=True)
        out = res.stdout.strip()
        if out.isdigit():
            return int(out)
    except Exception:
        pass
    return 50


def change_brightness(level: int) -> str:
    """Set the screen brightness level (0 to 100)."""
    try:
        level = max(0, min(100, level))
        cmd = f'powershell -Command "(Get-WmiObject -Namespace root/wmi -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1, {level})"'
        subprocess.run(cmd, shell=True, capture_output=True)
        return f"Brightness set to {level} percent."
    except Exception as e:
        return f"Sorry, I couldn't change the brightness: {e}"


def adjust_brightness(direction: str, amount: int = 15) -> str:
    """Increase or decrease screen brightness by a relative amount."""
    current = get_current_brightness()
    if direction == "up":
        new_val = current + amount
    else:
        new_val = current - amount
    return change_brightness(new_val)


def shutdown_pc(seconds: int = 10) -> str:
    """Initiates a computer shutdown."""
    try:
        subprocess.run(f"shutdown /s /t {seconds}", shell=True)
        return f"Shutting down your computer in {seconds} seconds. Goodbye!"
    except Exception as e:
        return f"Sorry, I couldn't shut down the computer: {e}"


def restart_pc(seconds: int = 10) -> str:
    """Initiates a computer restart."""
    try:
        subprocess.run(f"shutdown /r /t {seconds}", shell=True)
        return f"Restarting your computer in {seconds} seconds."
    except Exception as e:
        return f"Sorry, I couldn't restart the computer: {e}"


def abort_shutdown() -> str:
    """Aborts a pending shutdown or restart."""
    try:
        subprocess.run("shutdown /a", shell=True)
        return "Shutdown or restart has been cancelled."
    except Exception as e:
        return f"Sorry, I couldn't cancel the shutdown: {e}"


def lock_screen() -> str:
    """Locks the Windows screen."""
    ctypes.windll.user32.LockWorkStation()
    return "Screen locked."

