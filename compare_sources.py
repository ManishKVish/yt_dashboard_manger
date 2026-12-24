import subprocess
from pathlib import Path

f1 = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\humpty_26s.mp3")
f2 = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\humpty_dumpty_raw.mp3")

# Let's compare the beginning of humpty_26s with humpty_dumpty_raw
cmd1 = ["ffmpeg", "-t", "5", "-i", str(f1), "-af", "volumedetect", "-f", "null", "-"]
cmd2 = ["ffmpeg", "-t", "5", "-i", str(f2), "-af", "volumedetect", "-f", "null", "-"]

res1 = subprocess.run(cmd1, capture_output=True, text=True)
res2 = subprocess.run(cmd2, capture_output=True, text=True)

print("humpty_26s (first 5s):")
for line in res1.stderr.splitlines():
    if "volume" in line:
        print(line)

print("humpty_dumpty_raw (first 5s):")
for line in res2.stderr.splitlines():
    if "volume" in line:
        print(line)
