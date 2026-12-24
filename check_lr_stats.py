import wave
import struct
import math
from pathlib import Path

def get_stats(wav_path):
    with wave.open(str(wav_path), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
        samples = struct.unpack(f"<{wf.getnframes()}h", raw)
        rms = math.sqrt(sum(s**2 for s in samples)/len(samples))
        peak = max(abs(s) for s in samples)
        return rms, peak

l_wav = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\temp\left_test.wav")
r_wav = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\temp\right_test.wav")

print("Left:", get_stats(l_wav))
print("Right:", get_stats(r_wav))
