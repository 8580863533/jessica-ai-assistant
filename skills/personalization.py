"""
Personalization skill module for Gilli.

Handles Windows desktop personalization including wallpaper changes,
dark/light theme switching, display scaling, system font changes,
and accent color customization.

Dependencies:
    - ctypes, winreg, urllib (stdlib — always available)
    - PIL / Pillow (optional — only needed for non-BMP image conversion)
"""

import os
import random
import ctypes
import winreg
import urllib.request
import string
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SUPPORTED_IMAGE_EXTENSIONS: set[str] = {".jpg", ".jpeg", ".png", ".bmp"}

WALLPAPER_DIR: Path = Path(os.path.expanduser("~")) / "Pictures" / "GilliWallpapers"

# SPI_SETDESKWALLPAPER = 0x0014 (20)
SPI_SETDESKWALLPAPER: int = 20
# SPIF_UPDATEINIFILE | SPIF_SENDCHANGE
SPI_FLAGS: int = 3

# Registry paths
_THEME_KEY: str = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Themes\Personalize"
_DESKTOP_KEY: str = r"Control Panel\Desktop"
_FONTS_KEY: str = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"
_FONT_SUBS_KEY: str = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\FontSubstitutes"
_DWM_KEY: str = r"SOFTWARE\Microsoft\Windows\DWM"

# WM_SETTINGCHANGE / HWND_BROADCAST constants
HWND_BROADCAST: int = 0xFFFF
WM_SETTINGCHANGE: int = 0x001A
SMTO_ABORTIFHUNG: int = 0x0002

# Color name → ABGR (DWORD) mapping used by Windows DWM
COLOR_MAP: dict[str, int] = {
    "red":       0xFF0000FF,
    "blue":      0xFFFF0000,
    "green":     0xFF00FF00,
    "purple":    0xFFFF00FF,
    "pink":      0xFFCB69CB,
    "orange":    0xFF0078FF,
    "teal":      0xFFAAAA00,
    "yellow":    0xFF00FFFF,
    "cyan":      0xFFFFFF00,
    "brown":     0xFF2A4580,
    "magenta":   0xFFFF00FF,
    "navy":      0xFF800000,
    "maroon":    0xFF000080,
    "olive":     0xFF008080,
    "coral":     0xFF507FFF,
    "gold":      0xFF00D7FF,
    "silver":    0xFFC0C0C0,
    "white":     0xFFFFFFFF,
    "black":     0xFF000000,
    "gray":      0xFF808080,
    "grey":      0xFF808080,
    "dark blue": 0xFF8B0000,
    "sky blue":  0xFFEBCE87,
    "lime":      0xFF00FF00,
}

# DPI scaling presets
SCALING_PRESETS: dict[str, int] = {
    "small":        96,   # 100 %
    "medium":       120,  # 125 %
    "large":        144,  # 150 %
    "extra large":  168,  # 175 %
}

# Common system fonts available on Windows
COMMON_FONTS: set[str] = {
    "Arial", "Verdana", "Tahoma", "Calibri", "Consolas",
    "Comic Sans MS", "Times New Roman", "Courier New",
    "Georgia", "Trebuchet MS", "Segoe UI", "Lucida Console",
    "Palatino Linotype", "Impact", "Century Gothic",
    "Franklin Gothic Medium", "Candara", "Cambria",
}


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

def _broadcast_setting_change(param: str = "ImmersiveColorSet") -> None:
    """Broadcast WM_SETTINGCHANGE so Windows picks up registry edits."""
    ctypes.windll.user32.SendMessageTimeoutW(
        HWND_BROADCAST,
        WM_SETTINGCHANGE,
        0,
        param,
        SMTO_ABORTIFHUNG,
        1000,
        None,
    )


def _ensure_wallpaper_dir() -> Path:
    """Create the wallpaper download directory if it doesn't exist."""
    WALLPAPER_DIR.mkdir(parents=True, exist_ok=True)
    return WALLPAPER_DIR


def _random_filename(extension: str = ".jpg") -> str:
    """Generate a short random filename for downloaded wallpapers."""
    chars = string.ascii_lowercase + string.digits
    tag = "".join(random.choices(chars, k=8))
    return f"gilli_wallpaper_{tag}{extension}"


def _convert_to_bmp(image_path: str) -> str:
    """Convert an image to BMP format using Pillow (fallback-safe).

    Windows *SystemParametersInfoW* officially supports BMP, but in
    practice modern Windows also handles JPG/PNG.  This helper is
    called only when the source file is in an unsupported format.
    """
    try:
        from PIL import Image  # type: ignore[import-untyped]

        img = Image.open(image_path)
        bmp_path = str(Path(image_path).with_suffix(".bmp"))
        img.save(bmp_path, "BMP")
        return bmp_path
    except ImportError:
        raise RuntimeError(
            "Pillow is required to convert this image format. "
            "Install it with: pip install Pillow"
        )


def _is_image_file(path: str) -> bool:
    """Return True if *path* points to a file with a supported image extension."""
    return Path(path).suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS


# ---------------------------------------------------------------------------
# 1. Wallpaper Changer
# ---------------------------------------------------------------------------

def change_wallpaper(source: str = "") -> str:
    """Change the Windows desktop wallpaper.

    Args:
        source: One of:
            - A file path to an image  → set directly.
            - A folder path            → pick a random image from it.
            - A keyword / empty string → download from Unsplash.

    Returns:
        A human-readable confirmation string suitable for TTS.
    """
    try:
        source = source.strip()

        # --- Case 1: source is a valid image file --------------------------
        if source and os.path.isfile(source):
            image_path = os.path.abspath(source)
            if not _is_image_file(image_path):
                image_path = _convert_to_bmp(image_path)
            return _set_wallpaper(image_path, description="your chosen image")

        # --- Case 2: source is a directory ----------------------------------
        if source and os.path.isdir(source):
            images = [
                os.path.join(source, f)
                for f in os.listdir(source)
                if _is_image_file(f)
            ]
            if not images:
                return "I couldn't find any supported images in that folder."
            image_path = random.choice(images)
            return _set_wallpaper(image_path, description="a random image from your folder")

        # --- Case 3: download from Unsplash --------------------------------
        keyword = source if source else "wallpaper"
        # Sanitise keyword for URL
        keyword = keyword.strip().replace(" ", ",")
        url = f"https://source.unsplash.com/1920x1080/?{keyword}"

        dest_dir = _ensure_wallpaper_dir()
        dest_file = str(dest_dir / _random_filename(".jpg"))

        request = urllib.request.Request(url, headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        })
        with urllib.request.urlopen(request, timeout=20) as response:
            data = response.read()

        if len(data) < 1024:
            return "Hmm, I couldn't download a wallpaper right now. Try again in a moment."

        with open(dest_file, "wb") as f:
            f.write(data)

        nice_keyword = source if source else "random"
        return _set_wallpaper(dest_file, description=f"a nice {nice_keyword} image")

    except Exception as e:
        return f"Sorry, I couldn't change the wallpaper. Error: {e}"


def _set_wallpaper(image_path: str, description: str = "a new image") -> str:
    """Apply *image_path* as the desktop wallpaper via the Windows API.

    Args:
        image_path: Absolute path to the image file.
        description: Friendly label used in the spoken confirmation.

    Returns:
        Confirmation string.
    """
    result = ctypes.windll.user32.SystemParametersInfoW(
        SPI_SETDESKWALLPAPER, 0, image_path, SPI_FLAGS
    )
    if result:
        return f"Done! I changed your wallpaper to {description}."
    return "Something went wrong while setting the wallpaper. Make sure the image file is valid."


# ---------------------------------------------------------------------------
# 2. Theme Changer (Dark / Light mode)
# ---------------------------------------------------------------------------

def change_theme(mode: str) -> str:
    """Switch Windows between dark and light mode.

    Args:
        mode: ``'dark'`` or ``'light'``.

    Returns:
        Confirmation string for TTS.
    """
    try:
        mode_lower = mode.strip().lower()
        if mode_lower not in ("dark", "light"):
            return "I can switch to either dark mode or light mode. Which one do you want?"

        value = 0 if mode_lower == "dark" else 1

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, _THEME_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.SetValueEx(key, "AppsUseLightTheme", 0, winreg.REG_DWORD, value)
            winreg.SetValueEx(key, "SystemUsesLightTheme", 0, winreg.REG_DWORD, value)

        # Notify Windows so the change is reflected immediately
        _broadcast_setting_change("ImmersiveColorSet")

        return f"Switched to {mode_lower} mode for you!"

    except PermissionError:
        return "I don't have permission to change the theme. Try running me as administrator."
    except Exception as e:
        return f"Sorry, I couldn't change the theme. Error: {e}"


# ---------------------------------------------------------------------------
# 3. Font Size / Display Scaling
# ---------------------------------------------------------------------------

def change_font_size(size: str) -> str:
    """Change Windows display scaling (DPI).

    Args:
        size: A preset name (``'small'``, ``'medium'``, ``'large'``,
              ``'extra large'``) **or** a percentage string like ``'125'``.

    Returns:
        Confirmation string for TTS.
    """
    try:
        size_lower = size.strip().lower()

        # Resolve preset or numeric value
        if size_lower in SCALING_PRESETS:
            log_pixels = SCALING_PRESETS[size_lower]
            label = f"{size_lower} ({_dpi_to_percent(log_pixels)}%)"
        else:
            # Try to parse a numeric percentage
            try:
                percent = int(size_lower.replace("%", "").strip())
            except ValueError:
                presets = ", ".join(SCALING_PRESETS.keys())
                return (
                    f"I didn't understand that size. "
                    f"Try one of {presets}, or a number like 125 for 125%."
                )
            log_pixels = int(percent * 96 / 100)
            label = f"{percent}%"

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, _DESKTOP_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.SetValueEx(key, "LogPixels", 0, winreg.REG_DWORD, log_pixels)

        _broadcast_setting_change("WindowMetrics")

        return (
            f"Display scaling set to {label}. "
            "You might need to sign out and back in for the change to fully take effect."
        )

    except PermissionError:
        return "I need administrator privileges to change the display scaling."
    except Exception as e:
        return f"Sorry, I couldn't change the font size. Error: {e}"


def _dpi_to_percent(dpi: int) -> int:
    """Convert a LogPixels DPI value to a human-readable percentage."""
    return round(dpi * 100 / 96)


# ---------------------------------------------------------------------------
# 4. Font Family Changer
# ---------------------------------------------------------------------------

def change_font_family(font_name: str) -> str:
    """Change the Windows system font.

    Modifies the ``Segoe UI`` TrueType registration so that Windows
    substitutes it with the desired font on next sign-in.

    Args:
        font_name: The name of the font to use (e.g. ``'Consolas'``).

    Returns:
        Confirmation string for TTS.
    """
    try:
        font_name = font_name.strip()
        if not font_name:
            return "Please tell me which font you'd like to use."

        # Friendly warning for uncommon fonts
        known = any(
            font_name.lower() == f.lower() for f in COMMON_FONTS
        )

        # Step 1: blank out the Segoe UI TrueType entry so Windows
        #         falls back to the substitute.
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, _FONTS_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.SetValueEx(key, "Segoe UI (TrueType)", 0, winreg.REG_SZ, "")

        # Step 2: register the desired font as the Segoe UI substitute.
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, _FONT_SUBS_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.SetValueEx(key, "Segoe UI", 0, winreg.REG_SZ, font_name)

        warning = ""
        if not known:
            warning = (
                f" Heads up — I'm not sure {font_name} is installed on your system. "
                "If it doesn't look right, let me know and I'll revert it."
            )

        return (
            f"System font changed to {font_name}! "
            "You'll need to sign out or restart for the change to take full effect."
            f"{warning}"
        )

    except PermissionError:
        return "I need administrator privileges to change the system font."
    except Exception as e:
        return f"Sorry, I couldn't change the font. Error: {e}"


# ---------------------------------------------------------------------------
# 5. Accent Color Changer
# ---------------------------------------------------------------------------

def change_accent_color(color: str) -> str:
    """Change the Windows accent / colorization color.

    Args:
        color: A common color name (e.g. ``'blue'``, ``'teal'``) **or**
               a hex string like ``'#FF6347'``.

    Returns:
        Confirmation string for TTS.
    """
    try:
        color_input = color.strip().lower()

        if color_input in COLOR_MAP:
            abgr_value = COLOR_MAP[color_input]
            label = color_input
        elif color_input.startswith("#") and len(color_input) in (7, 9):
            # Parse #RRGGBB or #AARRGGBB → convert to ABGR DWORD
            hex_str = color_input.lstrip("#")
            if len(hex_str) == 6:
                r, g, b = int(hex_str[0:2], 16), int(hex_str[2:4], 16), int(hex_str[4:6], 16)
                a = 0xFF
            else:
                a = int(hex_str[0:2], 16)
                r, g, b = int(hex_str[2:4], 16), int(hex_str[4:6], 16), int(hex_str[6:8], 16)
            abgr_value = (a << 24) | (b << 16) | (g << 8) | r
            label = color_input
        else:
            available = ", ".join(sorted(COLOR_MAP.keys()))
            return (
                f"I don't recognise the color '{color}'. "
                f"Try one of: {available}, or a hex code like #FF6347."
            )

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, _DWM_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.SetValueEx(key, "AccentColor", 0, winreg.REG_DWORD, abgr_value)
            winreg.SetValueEx(key, "ColorizationColor", 0, winreg.REG_DWORD, abgr_value)

        # Also update the Themes\Personalize accent palette flag
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, _THEME_KEY, 0, winreg.KEY_SET_VALUE
            ) as key:
                winreg.SetValueEx(key, "ColorPrevalence", 0, winreg.REG_DWORD, 1)
        except Exception:
            pass  # Non-critical; DWM values are what matter.

        _broadcast_setting_change("ImmersiveColorSet")

        return f"Accent color changed to {label}! You should see it update shortly."

    except PermissionError:
        return "I need administrator privileges to change the accent color."
    except Exception as e:
        return f"Sorry, I couldn't change the accent color. Error: {e}"
