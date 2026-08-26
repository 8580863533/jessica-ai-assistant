"""
setup_startup.py — Windows Startup Setup
=========================================
Registers Gilli's background web server and clap launcher in the Windows Startup folder.
Ensures your live web app and voice assistant start automatically when Windows boots.
"""

import os
import sys
import subprocess

def register_startup():
    startup_dir = os.path.expandvars(r'%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup')
    if not os.path.exists(startup_dir):
        print(f"Error: Startup directory not found at {startup_dir}")
        return False
        
    bat_path = os.path.join(startup_dir, "gilli_web_server.bat")
    launcher_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "start_web_server.pyw"))
    
    pythonw = sys.executable.replace("python.exe", "pythonw.exe")
    bat_content = f'@echo off\nstart "" "{pythonw}" "{launcher_path}"\n'
    
    try:
        with open(bat_path, "w", encoding="utf-8") as f:
            f.write(bat_content)
        print(f"Successfully registered web server startup script at:\n{bat_path}")
        
        print("Starting background web server now...")
        subprocess.Popen(
            [pythonw, launcher_path],
            cwd=os.path.dirname(launcher_path),
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
        )
        print("Jessica AI background web server is now active!")
        return True
    except Exception as e:
        print(f"Failed to set up startup shortcut: {e}")
        return False

if __name__ == "__main__":
    register_startup()
