import subprocess
from pathlib import Path

# Convert to wav and measure L & R
f = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\temp\humpty_soft_master_test.aac")
w = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\temp\soft_test.wav")
subprocess.run(["ffmpeg", "-y", "-i", str(f), "-ar", "44100", "-ac", "2", str(w)], capture_output=True)

import wave, struct, math
with wave.open(str(w), "rb") as wf:
    raw = wf.readframes(wf.getnframes())
    samples = struct.unpack(f"<{wf.getnframes() * 2}h", raw)

left = [samples[i] for i in range(0, len(samples), 2)]
right = [samples[i] for i in range(1, len(samples), 2)]

rms_l = math.sqrt(sum(s**2 for s in left)/len(left))
rms_r = math.sqrt(sum(s**2 for s in right)/len(right))
peak_l = max(abs(s) for s in left)
peak_r = max(abs(s) for s in right)

print(f"Left:  RMS = {rms_l:.1f}, Peak = {peak_l} ({peak_l/32768*100:.1f}%)")
print(f"Right: RMS = {rms_r:.1f}, Peak = {peak_r} ({peak_r/32768*100:.1f}%)")
