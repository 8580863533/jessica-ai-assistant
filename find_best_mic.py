"""
find_best_mic.py - Automatically scans all audio devices and finds which one captures sound.
Run: python find_best_mic.py
"""
import pyaudio
import numpy as np

p = pyaudio.PyAudio()
count = p.get_device_count()
working = []

print("Scanning all input devices...\n")

for i in range(count):
    try:
        d = p.get_device_info_by_index(i)
        if d['maxInputChannels'] < 1:
            continue
        name = d['name']
        ch = min(int(d['maxInputChannels']), 2)
        rate = int(d['defaultSampleRate'])
        stream = p.open(
            format=pyaudio.paInt16,
            channels=ch,
            rate=rate,
            input=True,
            input_device_index=i,
            frames_per_buffer=1024
        )
        peaks = []
        for _ in range(20):
            data = stream.read(1024, exception_on_overflow=False)
            arr = np.frombuffer(data, dtype='int16')
            peaks.append(int(np.max(abs(arr))))
        stream.close()
        mx = max(peaks)
        print(f"  [{i}] {name[:45]} | rate={rate} ch={ch} | peak={mx}")
        working.append((i, name, rate, ch, mx))
    except Exception as e:
        print(f"  [{i}] FAILED: {str(e)[:60]}")

p.terminate()
print()

if working:
    best = max(working, key=lambda x: x[4])
    print(f">>> BEST DEVICE: [{best[0]}] {best[1]}")
    print(f"    Peak={best[4]}, Rate={best[2]}, Channels={best[3]}")
    print(f"\n>>> Use this in clap_launcher.pyw:")
    print(f"    INPUT_DEVICE_INDEX = {best[0]}")
    print(f"    RATE = {best[2]}")
    print(f"    CHANNELS = {best[3]}")
