"""
app_manager.py — Gilli AI App Installer & Uninstaller
======================================================
Uses Microsoft Windows Package Manager (winget) to install and uninstall apps.
Runs operations asynchronously in background threads so the voice assistant stays responsive.
"""

import subprocess
import threading
from core.tts import speak

def _run_install_thread(app_name: str):
    """Worker thread to run winget install."""
    try:
        speak(f"Starting installation of {app_name} in the background.")
        
        # Run silent install
        cmd = f'winget install "{app_name}" --silent --accept-package-agreements --accept-source-agreements'
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        
        if result.returncode == 0:
            speak(f"Great news! {app_name} has been successfully installed on your computer.")
        else:
            # Try interactive fallback if silent failed
            speak(f"Silent installation for {app_name} was not supported. Launching the standard installer window now.")
            cmd_interactive = f'winget install "{app_name}" --accept-package-agreements --accept-source-agreements'
            result_int = subprocess.run(cmd_interactive, shell=True)
            if result_int.returncode == 0:
                speak(f"Excellent! {app_name} is now installed.")
            else:
                speak(f"I was unable to install {app_name}. Please try installing it manually or check your internet connection.")
    except Exception as e:
        speak(f"I ran into an error trying to install {app_name}: {e}")


def install_app(app_name: str) -> str:
    """Asynchronously install an application using winget."""
    # Start the worker thread
    t = threading.Thread(target=_run_install_thread, args=(app_name,), daemon=True)
    t.start()
    return f"Sure, I am starting the installation of {app_name} in the background."


def _run_uninstall_thread(app_name: str):
    """Worker thread to run winget uninstall."""
    try:
        speak(f"Starting uninstallation of {app_name} in the background.")
        
        # Run silent uninstall
        cmd = f'winget uninstall "{app_name}" --silent --accept-source-agreements'
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        
        if result.returncode == 0:
            speak(f"Successfully uninstalled {app_name} from your system.")
        else:
            # Interactive fallback
            speak(f"I could not uninstall {app_name} silently. Opening the uninstaller window for you.")
            cmd_interactive = f'winget uninstall "{app_name}" --accept-source-agreements'
            result_int = subprocess.run(cmd_interactive, shell=True)
            if result_int.returncode == 0:
                speak(f"Successfully uninstalled {app_name}.")
            else:
                speak(f"I was unable to uninstall {app_name}.")
    except Exception as e:
        speak(f"I encountered an error trying to uninstall {app_name}: {e}")


def uninstall_app(app_name: str) -> str:
    """Asynchronously uninstall an application using winget."""
    t = threading.Thread(target=_run_uninstall_thread, args=(app_name,), daemon=True)
    t.start()
    return f"Sure, I am starting the uninstallation of {app_name} in the background."
