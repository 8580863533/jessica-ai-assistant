"""
test_clap_threshold.py
======================
Run this from the terminal to see what audio peaks your microphone picks up.
Clap loudly and see the peak values printed — use those values to calibrate
the THRESHOLD in clap_launcher.pyw.

Usage:
    python test_clap_threshold.py
"""

import pyaudio
import numpy as np
import time

CHUNK_SIZE = 1024
RATE = 44100

def run_test(duration=15):
    p = pyaudio.PyAudio()
    stream = p.open(
        format=pyaudio.paInt16,
        channels=1,
        rate=RATE,
        input=True,
        frames_per_buffer=CHUNK_SIZE
    )

    print("=" * 50)
    print("🎙️  Microphone Threshold Tester")
    print("=" * 50)
    print(f"Listening for {duration} seconds...")
    print("Clap loudly 2-3 times and watch the PEAK values!\n")

    max_seen = 0
    start = time.time()

    while time.time() - start < duration:
        data = stream.read(CHUNK_SIZE, exception_on_overflow=False)
        audio = np.frombuffer(data, dtype=np.int16)
        peak = int(np.max(np.abs(audio)))

        bar_len = min(50, peak // 200)
        bar = "█" * bar_len

        if peak > 1000:
            print(f"Peak: {peak:6d}  {bar}")

        if peak > max_seen:
            max_seen = peak

    stream.stop_stream()
    stream.close()
    p.terminate()

    print("\n" + "=" * 50)
    print(f"✅ Max peak seen: {max_seen}")
    print(f"💡 Recommended THRESHOLD = {int(max_seen * 0.5)}")
    print("   Set this value in clap_launcher.pyw → THRESHOLD = ...")
    print("=" * 50)

if __name__ == "__main__":
    run_test()
