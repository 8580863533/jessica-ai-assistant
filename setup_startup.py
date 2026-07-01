"""
setup_startup.py — Windows Startup Registry Setup
=================================================
Creates a batch script in the Windows Startup folder pointing to Gilli's clap launcher.
This ensures clap detection starts automatically when your laptop boots.
"""

import os
import sys
import subprocess

def register_startup():
    startup_dir = os.path.expandvars(r'%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup')
    if not os.path.exists(startup_dir):
        print(f"Error: Startup directory not found at {startup_dir}")
        return False
        
    bat_path = os.path.join(startup_dir, "gilli_clap_launcher.bat")
    launcher_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "clap_launcher.pyw"))
    
    # Write the batch command
    # pythonw is used to run the pyw script silently in the background
    bat_content = f'@echo off\nstart "" "{sys.executable.replace("python.exe", "pythonw.exe")}" "{launcher_path}"\n'
    
    try:
        with open(bat_path, "w", encoding="utf-8") as f:
            f.write(bat_content)
        print(f"Successfully registered startup script at:\n{bat_path}")
        
        # Launch it immediately so the user can test without restarting
        print("Starting clap launcher background process now...")
        subprocess.Popen(
            [sys.executable.replace("python.exe", "pythonw.exe"), launcher_path],
            cwd=os.path.dirname(launcher_path),
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
        )
        print("Clap launcher is now active! Try clapping twice to wake Gilli.")
        return True
    except Exception as e:
        print(f"Failed to set up startup shortcut: {e}")
        return False

if __name__ == "__main__":
    register_startup()
