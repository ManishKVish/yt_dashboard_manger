import wave
import struct
import math
from pathlib import Path

wav1 = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\temp\h26.wav")

with wave.open(str(wav1), "rb") as wf:
    nchannels, sampwidth, framerate, nframes, comptype, compname = wf.getparams()
    raw = wf.readframes(nframes)
    samples = struct.unpack(f"<{nframes * nchannels}h", raw)

left = [samples[i] for i in range(0, len(samples), 2)]
right = [samples[i] for i in range(1, len(samples), 2)]

rms_l = math.sqrt(sum(s**2 for s in left) / len(left))
rms_r = math.sqrt(sum(s**2 for s in right) / len(right))

max_l = max(abs(s) for s in left)
max_r = max(abs(s) for s in right)

print(f"Left Channel:  RMS = {rms_l:.1f}, Max = {max_l}")
print(f"Right Channel: RMS = {rms_r:.1f}, Max = {max_r}")
