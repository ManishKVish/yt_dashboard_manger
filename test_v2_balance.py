import subprocess
from pathlib import Path

raw_audio = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\humpty_26s.mp3")
out_soft = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\temp\humpty_soft_master_v2.aac")

filter_chain = (
    "pan=stereo|c0=0.55*c0+0.45*c1|c1=0.45*c0+0.55*c1,"
    "equalizer=f=120:t=q:w=1.0:g=1.5,"
    "equalizer=f=250:t=q:w=1.2:g=2.5,"
    "equalizer=f=800:t=q:w=1.0:g=-1.5,"
    "equalizer=f=3500:t=q:w=1.5:g=-4.5,"
    "equalizer=f=7500:t=q:w=1.0:g=-3.5,"
    "lowpass=f=10500,"
    "acompressor=threshold=-20dB:ratio=2.2:attack=20:release=250:makeup=1.0,"
    "afade=t=in:ss=0:d=0.4:curve=exp,afade=t=out:st=23.0:d=1.5:curve=exp,"
    "loudnorm=I=-18.5:TP=-2.0:LRA=8.0"
)

cmd = [
    "ffmpeg", "-y",
    "-t", "24.5",
    "-i", str(raw_audio),
    "-af", filter_chain,
    "-c:a", "aac", "-b:a", "192k",
    str(out_soft)
]
subprocess.run(cmd, check=True)

# Test L & R
w = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\temp\soft_test_v2.wav")
subprocess.run(["ffmpeg", "-y", "-i", str(out_soft), "-ar", "44100", "-ac", "2", str(w)], capture_output=True)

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
