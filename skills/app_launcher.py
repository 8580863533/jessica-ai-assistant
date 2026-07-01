"""
App Launcher Skill — Smart Windows application finder & launcher.

Scans the Windows registry, Start Menu shortcuts, and a hardcoded
fallback dictionary to build an index of installed apps, then uses
fuzzy matching to resolve spoken app names and launch them.

The app index is built lazily on first call and cached for the
lifetime of the process.
"""

import os
import re
import subprocess
import difflib
import winreg
from typing import Optional

# ---------------------------------------------------------------------------
# Module-level cache — populated once by _build_app_index()
# ---------------------------------------------------------------------------
_app_index: Optional[dict[str, str]] = None


# ---------------------------------------------------------------------------
# 1. Hardcoded fallback dictionary (fastest path)
# ---------------------------------------------------------------------------
HARDCODED_APPS: dict[str, str] = {
    # ── Built-in Windows apps ──────────────────────────────────────────
    "notepad":          r"notepad.exe",
    "calculator":       r"calc.exe",
    "calc":             r"calc.exe",
    "cmd":              r"cmd.exe",
    "command prompt":   r"cmd.exe",
    "powershell":       r"powershell.exe",
    "terminal":         r"wt.exe",
    "windows terminal": r"wt.exe",
    "settings":         r"ms-settings:",
    "task manager":     r"taskmgr.exe",
    "control panel":    r"control.exe",
    "file explorer":    r"explorer.exe",
    "file manager":     r"explorer.exe",
    "explorer":         r"explorer.exe",
    "paint":            r"mspaint.exe",
    "snipping tool":    r"SnippingTool.exe",
    "wordpad":          r"wordpad.exe",
    "device manager":   r"devmgmt.msc",
    "disk management":  r"diskmgmt.msc",
    "registry editor":  r"regedit.exe",
    "character map":    r"charmap.exe",
    "on-screen keyboard": r"osk.exe",
    "remote desktop":   r"mstsc.exe",
    "sound settings":   r"ms-settings:sound",
    "bluetooth settings": r"ms-settings:bluetooth",
    "wifi settings":    r"ms-settings:network-wifi",
    "display settings": r"ms-settings:display",

    # ── Browsers ───────────────────────────────────────────────────────
    "chrome":           r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "google chrome":    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "brave":            r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
    "brave browser":    r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
    "firefox":          r"C:\Program Files\Mozilla Firefox\firefox.exe",
    "mozilla firefox":  r"C:\Program Files\Mozilla Firefox\firefox.exe",
    "edge":             r"msedge.exe",
    "microsoft edge":   r"msedge.exe",

    # ── Dev tools ──────────────────────────────────────────────────────
    "vscode":           r"code",
    "vs code":          r"code",
    "visual studio code": r"code",
    "git bash":         r"C:\Program Files\Git\git-bash.exe",
    "anaconda":         r"C:\ProgramData\Anaconda3\python.exe",
    "jupyter":          r"jupyter-notebook",
    "jupyter notebook": r"jupyter-notebook",

    # ── Microsoft Office ───────────────────────────────────────────────
    "word":             r"winword.exe",
    "microsoft word":   r"winword.exe",
    "ms word":          r"winword.exe",
    "excel":            r"excel.exe",
    "microsoft excel":  r"excel.exe",
    "ms excel":         r"excel.exe",
    "powerpoint":       r"powerpnt.exe",
    "microsoft powerpoint": r"powerpnt.exe",
    "ms powerpoint":    r"powerpnt.exe",
    "outlook":          r"OUTLOOK.EXE",
    "onenote":          r"ONENOTE.EXE",

    # ── Media & Communication ──────────────────────────────────────────
    "spotify":          r"C:\Users\{user}\AppData\Roaming\Spotify\Spotify.exe",
    "discord":          r"C:\Users\{user}\AppData\Local\Discord\Update.exe --processStart Discord.exe",
    "whatsapp":         r"explorer.exe shell:AppsFolder\\5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App",
    "telegram":         r"C:\Users\{user}\AppData\Roaming\Telegram Desktop\Telegram.exe",
    "vlc":              r"C:\Program Files\VideoLAN\VLC\vlc.exe",
    "vlc media player": r"C:\Program Files\VideoLAN\VLC\vlc.exe",

    # ── Gaming / Streaming ─────────────────────────────────────────────
    "steam":            r"C:\Program Files (x86)\Steam\steam.exe",
    "obs":              r"C:\Program Files\obs-studio\bin\64bit\obs64.exe",
    "obs studio":       r"C:\Program Files\obs-studio\bin\64bit\obs64.exe",
    "epic games":       r"C:\Program Files (x86)\Epic Games\Launcher\Portal\Binaries\Win64\EpicGamesLauncher.exe",

    # ── Utilities ──────────────────────────────────────────────────────
    "7zip":             r"C:\Program Files\7-Zip\7zFM.exe",
    "winrar":           r"C:\Program Files\WinRAR\WinRAR.exe",
    "zoom":             r"C:\Users\{user}\AppData\Roaming\Zoom\bin\Zoom.exe",
}


def _resolve_user_paths(path: str) -> str:
    """Replace ``{user}`` placeholder with the current Windows username."""
    return path.replace("{user}", os.getlogin())


# ---------------------------------------------------------------------------
# 2. Registry scanner
# ---------------------------------------------------------------------------
_REGISTRY_ROOTS = [
    r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths",
    r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths",
]


def _scan_registry() -> dict[str, str]:
    """
    Walk ``App Paths`` in HKLM to discover installed applications.

    Returns a dict mapping *lowercase* friendly name → executable path.
    """
    apps: dict[str, str] = {}

    for subkey_path in _REGISTRY_ROOTS:
        try:
            root_key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, subkey_path)
        except OSError:
            continue

        try:
            index = 0
            while True:
                try:
                    exe_name = winreg.EnumKey(root_key, index)
                    index += 1
                except OSError:
                    break  # no more subkeys

                try:
                    app_key = winreg.OpenKey(root_key, exe_name)
                    exe_path, _ = winreg.QueryValueEx(app_key, "")
                    winreg.CloseKey(app_key)

                    if exe_path:
                        # Strip surrounding quotes if present
                        exe_path = exe_path.strip('"')
                        # Derive a friendly name from the .exe filename
                        friendly = os.path.splitext(exe_name)[0].lower()
                        apps[friendly] = exe_path
                except OSError:
                    continue
        finally:
            winreg.CloseKey(root_key)

    return apps


# ---------------------------------------------------------------------------
# 3. Start Menu scanner (with optional win32com for .lnk parsing)
# ---------------------------------------------------------------------------
def _parse_lnk_target(lnk_path: str) -> Optional[str]:
    """
    Resolve the target path of a ``.lnk`` shortcut.

    Uses ``win32com.client`` if available; returns ``None`` otherwise.
    """
    try:
        # Lazy import — only when we actually need it
        import win32com.client  # type: ignore[import-untyped]

        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortCut(lnk_path)
        target: str = shortcut.Targetpath
        return target if target else None
    except Exception:
        # win32com not installed or COM error — silently skip
        return None


def _scan_start_menu() -> dict[str, str]:
    """
    Scan common Start Menu directories for ``.lnk`` shortcuts and
    resolve their targets.

    Returns a dict mapping *lowercase* friendly name → executable path.
    """
    apps: dict[str, str] = {}

    start_menu_dirs = [
        r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs",
        os.path.expanduser(
            r"~\AppData\Roaming\Microsoft\Windows\Start Menu\Programs"
        ),
    ]

    for base_dir in start_menu_dirs:
        if not os.path.isdir(base_dir):
            continue

        for root, _dirs, files in os.walk(base_dir):
            for fname in files:
                if not fname.lower().endswith(".lnk"):
                    continue

                lnk_path = os.path.join(root, fname)
                target = _parse_lnk_target(lnk_path)

                if target and os.path.isfile(target):
                    friendly = os.path.splitext(fname)[0].lower()
                    apps[friendly] = target

    return apps


# ---------------------------------------------------------------------------
# 4. Index builder with lazy caching
# ---------------------------------------------------------------------------
def _build_app_index() -> dict[str, str]:
    """
    Merge all discovery sources into a single index.

    Priority (last writer wins):
        Start Menu  →  Registry  →  Hardcoded
    This means hardcoded entries take the highest priority because they
    are hand-tuned for common spoken names.
    """
    index: dict[str, str] = {}

    # Lowest priority — Start Menu
    try:
        index.update(_scan_start_menu())
    except Exception:
        pass  # non-critical

    # Medium priority — Registry
    try:
        index.update(_scan_registry())
    except Exception:
        pass  # non-critical

    # Highest priority — hardcoded (resolve user placeholders)
    for name, path in HARDCODED_APPS.items():
        index[name] = _resolve_user_paths(path)

    return index


def _get_app_index() -> dict[str, str]:
    """Return the cached app index, building it on first call."""
    global _app_index
    if _app_index is None:
        _app_index = _build_app_index()
    return _app_index


# ---------------------------------------------------------------------------
# 5. Fuzzy matching helper
# ---------------------------------------------------------------------------
_NOISE_WORDS = re.compile(r"\b(open|launch|start|run|the|app|application|please)\b", re.I)


def _normalize(name: str) -> str:
    """Lowercase, strip noise words, collapse whitespace."""
    name = name.lower().strip()
    name = _NOISE_WORDS.sub("", name)
    return " ".join(name.split())


def _fuzzy_find(query: str, index: dict[str, str]) -> Optional[str]:
    """
    Use ``difflib.get_close_matches`` to find the best-matching app
    name from the index for a given *query*.

    Returns the matched key or ``None``.
    """
    candidates = list(index.keys())
    matches = difflib.get_close_matches(query, candidates, n=1, cutoff=0.55)
    return matches[0] if matches else None


def _launch_program(target: str) -> None:
    """Launch a program using os.startfile with optional arguments split if needed."""
    if target.startswith("ms-settings:") or "shell:" in target:
        if "shell:" in target:
            subprocess.Popen(target, shell=True)
        else:
            os.startfile(target)
        return

    # If the target exists as a whole path on disk (can contain spaces)
    if os.path.isfile(target):
        os.startfile(target)
        return

    # Split executable path and arguments
    exe_path = target
    args_str = ""
    
    # Matches a .exe followed by spaces and arguments
    match = re.match(r'^(".*?"|.+?\.exe)\s+(.*)$', target, re.IGNORECASE)
    if match:
        exe_path = match.group(1).strip('"')
        args_str = match.group(2)
        
    # If the resolved exe_path exists on disk
    if os.path.isfile(exe_path):
        if args_str:
            os.startfile(exe_path, arguments=args_str)
        else:
            os.startfile(exe_path)
    else:
        # Try running with os.startfile directly (e.g. for bare names on system PATH/App Paths)
        try:
            if args_str:
                os.startfile(exe_path, arguments=args_str)
            else:
                os.startfile(exe_path)
        except Exception:
            # Last resort fallback to subprocess.Popen
            subprocess.Popen(target, shell=True)


# ---------------------------------------------------------------------------
# 6. Main public API
# ---------------------------------------------------------------------------
def open_app(app_name: str) -> str:
    """
    Find and launch a Windows application by its spoken name.

    Args:
        app_name: The name of the application as spoken by the user
                  (e.g. ``"chrome"``, ``"vs code"``, ``"task manager"``).

    Returns:
        A human-friendly confirmation or error string suitable for TTS.
    """
    index = _get_app_index()
    query = _normalize(app_name)

    if not query:
        return "I didn't catch which app you want me to open."

    # ── Step 1: Exact match ────────────────────────────────────────────
    target = index.get(query)

    # ── Step 2: Substring / contains match ─────────────────────────────
    if target is None:
        for name, path in index.items():
            if query in name or name in query:
                target = path
                query = name  # update for the confirmation message
                break

    # ── Step 3: Fuzzy match ────────────────────────────────────────────
    if target is None:
        best = _fuzzy_find(query, index)
        if best:
            target = index[best]
            query = best  # update for the confirmation message

    if target is None:
        return f"Sorry, I couldn't find an app called '{app_name}' on this PC."

    # ── Launch the app ─────────────────────────────────────────────────
    try:
        _launch_program(target)

        # Pretty-print the app name for speech
        display_name = query.title()
        return f"Opening {display_name} for you."

    except FileNotFoundError:
        return (
            f"I found {query.title()} in my records but the file doesn't "
            f"seem to exist at that path anymore."
        )
    except OSError as exc:
        return f"Something went wrong while trying to open {query.title()}: {exc}"
    except Exception as exc:
        return f"Unexpected error launching {query.title()}: {exc}"


# ---------------------------------------------------------------------------
# Quick manual test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    name = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "notepad"
    print(open_app(name))
