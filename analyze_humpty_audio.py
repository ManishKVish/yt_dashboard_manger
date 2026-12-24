import wave
import struct
import math
import subprocess
from pathlib import Path

f1 = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\humpty_26s.mp3")
f2 = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\humpty_dumpty_raw.mp3")

# Convert snippets to wav to inspect peaks and frequencies
wav1 = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\temp\h26.wav")
subprocess.run(["ffmpeg", "-y", "-i", str(f1), "-ar", "44100", "-ac", "2", str(wav1)], capture_output=True)

with wave.open(str(wav1), "rb") as wf:
    nchannels, sampwidth, framerate, nframes, comptype, compname = wf.getparams()
    raw = wf.readframes(nframes)
    samples = struct.unpack(f"<{nframes * nchannels}h", raw)
    
max_val = max(abs(s) for s in samples)
clipped = sum(1 for s in samples if abs(s) >= 32700)
print(f"Max peak: {max_val} / 32768 ({max_val/32768*100:.1f}%)")
print(f"Near clipped samples: {clipped} ({clipped/len(samples)*100:.3f}%)")

# Let's check metadata of humpty_dumpty_raw.mp3
cmd = ["ffprobe", "-v", "error", "-show_entries", "format_tags", "-of", "default=noprint_wrappers=1", str(f2)]
res = subprocess.run(cmd, capture_output=True, text=True)
print("Metadata of humpty_dumpty_raw.mp3:\n", res.stdout)
