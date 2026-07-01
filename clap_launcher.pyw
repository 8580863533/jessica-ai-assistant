"""
clap_launcher.pyw — Silent Background Double-Clap Listener
==========================================================
Runs invisibly (no console window) and listens to the microphone.
When it hears 2 claps in quick succession, it launches the Gilli Assistant GUI.
Automatically prevents multiple instances from running.
"""

import os
import sys
import time

# ── Redirect stdout/stderr to prevent crash under pythonw.exe ──────────────
class DevNull:
    def write(self, data): pass
    def flush(self): pass

if sys.stdout is None:
    sys.stdout = DevNull()
if sys.stderr is None:
    sys.stderr = DevNull()

import subprocess
import numpy as np
import psutil

# ── Configuration ────────────────────────────────────────────────────────────
# Device index 9 = Microphone Array (AMD Audio Device) at 48000 Hz
# Run find_best_mic.py to rediscover best device if mic stops working
INPUT_DEVICE_INDEX = 9      # Use 9 (48kHz AMD mic) or None for default
RATE               = 48000  # Must match the device's native sample rate
CHANNELS           = 1

THRESHOLD        = 60     # Ambient noise peaks ~48, claps hit ~169 — 60 avoids false triggers
CLAP_COOLDOWN    = 0.08   # Min gap (sec) between two sounds to avoid echo
DOUBLE_CLAP_MAX  = 0.9    # Max window (sec) for double-clap to register
LAUNCH_COOLDOWN  = 8.0    # Ignore sounds for N seconds after launching the app
HEARTBEAT_EVERY  = 30     # Write heartbeat to log every N seconds
CHUNK_SIZE       = 1024

LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clap_launcher.log")
MAIN_PY  = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")

# ── Find python.exe (not pythonw.exe) to launch GUI scripts ─────────────────
def get_python_exe() -> str:
    exe = sys.executable
    if exe.lower().endswith("pythonw.exe"):
        candidate = os.path.join(os.path.dirname(exe), "python.exe")
        if os.path.isfile(candidate):
            return candidate
    return exe

PYTHON_EXE = get_python_exe()

# ── Logging ───────────────────────────────────────────────────────────────────
def log(msg: str):
    try:
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] {msg}\n")
    except Exception:
        pass

# ── Boost mic volume via Windows registry/API ────────────────────────────────
def try_boost_mic_volume():
    """Try to raise mic volume to 80% via Windows audio COM API."""
    try:
        # Use PowerShell to set microphone volume high
        ps_cmd = (
            "$obj = New-Object -ComObject WScript.Shell; "
            "Add-Type -TypeDefinition '"
            "using System.Runtime.InteropServices;"
            "[Guid(\"5CDF2C82-841E-4546-9722-0CF74078229A\"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]"
            "public interface IAudioEndpointVolume { }"
            "' -ErrorAction SilentlyContinue"
        )
        # Simpler approach: use nircmd if available, else skip
        nircmd_paths = [
            r"C:\Windows\nircmd.exe",
            r"C:\Program Files\NirCmd\nircmd.exe",
        ]
        for nc in nircmd_paths:
            if os.path.isfile(nc):
                subprocess.run([nc, "mutesysvolume", "0", "capture"], capture_output=True)
                subprocess.run([nc, "setsysvolume", "60000", "capture"], capture_output=True)
                log("Mic volume boosted via nircmd.")
                return
        log("nircmd not found — mic volume not auto-boosted. Boost manually in Windows Settings.")
    except Exception as e:
        log(f"Could not boost mic volume: {e}")

# ── Process detection ─────────────────────────────────────────────────────────
def is_assistant_running() -> bool:
    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            cmd = " ".join(proc.info.get("cmdline") or []).lower()
            if "main.py" in cmd and proc.pid != os.getpid():
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    return False

def is_launcher_already_running() -> bool:
    my_pid = os.getpid()
    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if proc.pid == my_pid:
                continue
            cmd = " ".join(proc.info.get("cmdline") or []).lower()
            name = proc.info.get("name", "").lower()
            if "clap_launcher.pyw" in cmd and "python" in name:
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    return False

# ── Launch Gilli ──────────────────────────────────────────────────────────────
def launch_assistant():
    log(f"Launching Gilli: {PYTHON_EXE} {MAIN_PY}")
    try:
        subprocess.Popen(
            [PYTHON_EXE, MAIN_PY],
            cwd=os.path.dirname(MAIN_PY),
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
            close_fds=True,
        )
        log("Gilli launched successfully!")
    except Exception as e:
        log(f"Launch FAILED: {e}")

# ── Main listener ─────────────────────────────────────────────────────────────
def listen_for_claps():
    import pyaudio

    log("=" * 55)
    log(f"Clap listener starting. python={PYTHON_EXE}")
    log(f"Device={INPUT_DEVICE_INDEX}, Rate={RATE}, THRESHOLD={THRESHOLD}")
    log("=" * 55)

    try_boost_mic_volume()

    p = pyaudio.PyAudio()

    # Print device name we're using
    try:
        dev_name = p.get_device_info_by_index(INPUT_DEVICE_INDEX)['name']
        log(f"Using mic: [{INPUT_DEVICE_INDEX}] {dev_name}")
    except Exception:
        log(f"Using mic device index: {INPUT_DEVICE_INDEX}")

    try:
        stream = p.open(
            format=pyaudio.paInt16,
            channels=CHANNELS,
            rate=RATE,
            input=True,
            input_device_index=INPUT_DEVICE_INDEX,
            frames_per_buffer=CHUNK_SIZE
        )
    except Exception as e:
        log(f"FATAL: Could not open audio stream: {e}")
        # Fallback: try default device
        try:
            log("Trying default input device instead...")
            stream = p.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=44100,
                input=True,
                frames_per_buffer=CHUNK_SIZE
            )
            log("Opened default device as fallback.")
        except Exception as e2:
            log(f"Default device also failed: {e2}")
            p.terminate()
            return

    last_clap_time = 0.0
    last_heartbeat = time.time()
    clap_count_since_last_hb = 0

    log("Listening for double claps... (clap twice quickly to launch Gilli!)")

    try:
        while True:
            now = time.time()

            # Periodic heartbeat
            if now - last_heartbeat >= HEARTBEAT_EVERY:
                log(f"Heartbeat alive. Claps detected since last: {clap_count_since_last_hb}")
                clap_count_since_last_hb = 0
                last_heartbeat = now

            try:
                data = stream.read(CHUNK_SIZE, exception_on_overflow=False)
                audio_data = np.frombuffer(data, dtype=np.int16)
                peak = int(np.max(np.abs(audio_data)))

                if peak > THRESHOLD:
                    now = time.time()
                    time_diff = now - last_clap_time

                    if time_diff > CLAP_COOLDOWN:
                        if last_clap_time > 0 and time_diff < DOUBLE_CLAP_MAX:
                            # ── DOUBLE CLAP! ──────────────────────────────
                            log(f"*** DOUBLE CLAP! Peak={peak}, gap={time_diff:.2f}s ***")
                            clap_count_since_last_hb += 1

                            if is_assistant_running():
                                log("Gilli already running — skipping launch.")
                            else:
                                launch_assistant()
                                time.sleep(LAUNCH_COOLDOWN)

                            last_clap_time = 0.0
                        else:
                            # First clap detected
                            log(f"First clap (peak={peak})")
                            clap_count_since_last_hb += 1
                            last_clap_time = now

            except Exception as e:
                log(f"Capture error: {e}")
                time.sleep(0.3)

    finally:
        try:
            stream.stop_stream()
            stream.close()
        except Exception:
            pass
        p.terminate()
        log("Listener stopped.")

# ── Entry ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if is_launcher_already_running():
        log("Another clap launcher already running. Exiting.")
        sys.exit(0)

    listen_for_claps()
