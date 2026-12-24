import subprocess
from pathlib import Path

# Run ffmpeg silencedetect to find pauses in speech
audio = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\temp\humpty_mastered_audio.aac")
cmd = [
    "ffmpeg", "-i", str(audio),
    "-af", "silencedetect=noise=-28dB:d=0.2",
    "-f", "null", "-"
]
res = subprocess.run(cmd, capture_output=True, text=True)
for line in res.stderr.splitlines():
    if "silence" in line:
        print(line)
