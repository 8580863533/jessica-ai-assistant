"""
debug_mic.py — Run this to diagnose microphone issues with the clap launcher.
Usage: python debug_mic.py
"""
import pyaudio
import numpy as np
import time

p = pyaudio.PyAudio()
count = p.get_device_count()

print("=" * 60)
print("All Audio Input Devices:")
print("=" * 60)
default_input = p.get_default_input_device_info()
print(f"Default input: [{default_input['index']}] {default_input['name']}")
print()

input_devices = []
for i in range(count):
    try:
        d = p.get_device_info_by_index(i)
        if d['maxInputChannels'] > 0:
            print(f"  INPUT [{i}]: {d['name']}")
            print(f"           Channels={d['maxInputChannels']}, Rate={d['defaultSampleRate']}")
            input_devices.append(i)
    except Exception as e:
        print(f"  [{i}]: Error - {e}")

print()
print("=" * 60)
print("Testing default microphone for 5 seconds...")
print("CLAP LOUDLY near your mic!")
print("=" * 60)

try:
    stream = p.open(
        format=pyaudio.paInt16,
        channels=1,
        rate=44100,
        input=True,
        frames_per_buffer=1024
    )
    print("Stream opened successfully.")

    max_peak = 0
    end_time = time.time() + 5
    while time.time() < end_time:
        data = stream.read(1024, exception_on_overflow=False)
        peak = int(np.max(np.abs(np.frombuffer(data, dtype=np.int16))))
        if peak > max_peak:
            max_peak = peak
        bar = "█" * min(50, peak // 100)
        remaining = end_time - time.time()
        print(f"\r  [{remaining:.1f}s] Peak: {peak:6d} {bar}          ", end="", flush=True)

    stream.stop_stream()
    stream.close()
    print(f"\n\nMax peak recorded: {max_peak}")
    print()
    if max_peak < 100:
        print("⚠️  PROBLEM: Microphone volume is VERY LOW or MUTED.")
        print("   Fix: Right-click the speaker icon in taskbar → Sound Settings")
        print("        → Input → Choose your microphone → Set volume to 80-100%")
        print("        → Also check that mic is not muted in Privacy Settings.")
    elif max_peak < 3000:
        print(f"⚠️  Mic is working but quiet. Recommended THRESHOLD = {max_peak // 2}")
        print("   Update THRESHOLD in clap_launcher.pyw to this value.")
    else:
        print(f"✅ Mic working well! Recommended THRESHOLD = {max_peak // 2}")
        print("   The clap launcher should work with THRESHOLD=3000.")

except Exception as e:
    print(f"\nERROR opening stream: {e}")
    print("Try selecting a different input device from the list above.")

p.terminate()
print("Done.")
