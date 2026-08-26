"""
start_web_server.pyw — Silent Background Web Server & Tunnel Launcher
=====================================================================
Launches Streamlit (app.py) and the live web tunnel silently in the background
without opening a command prompt window.
"""
import os
import sys
import time
import subprocess

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))

# 1. Start Streamlit web server silently on port 8501
streamlit_cmd = [
    sys.executable.replace("python.exe", "pythonw.exe"),
    "-m", "streamlit", "run", "app.py",
    "--server.port", "8501",
    "--server.headless", "true"
]

subprocess.Popen(
    streamlit_cmd,
    cwd=PROJECT_DIR,
    creationflags=subprocess.CREATE_NO_WINDOW
)

time.sleep(3)

# 2. Start SSH tunnel silently
ssh_cmd = [
    "ssh", "-o", "StrictHostKeyChecking=no",
    "-R", "80:localhost:8501",
    "nokey@localhost.run"
]

subprocess.Popen(
    ssh_cmd,
    cwd=PROJECT_DIR,
    creationflags=subprocess.CREATE_NO_WINDOW
)
