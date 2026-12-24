import subprocess
from pathlib import Path

raw_file = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\humpty_dumpty_raw.mp3")

# Let's extract 10-second segments of humpty_dumpty_raw.mp3 and check their loudness and peak
for start in [0, 5, 10, 20, 30, 40, 50]:
    cmd = [
        "ffmpeg", "-ss", str(start), "-t", "5", "-i", str(raw_file),
        "-af", "volumedetect",
        "-f", "null", "-"
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    max_vol = ""
    mean_vol = ""
    for line in res.stderr.splitlines():
        if "max_volume" in line:
            max_vol = line.strip()
        if "mean_volume" in line:
            mean_vol = line.strip()
    print(f"[{start}s - {start+5}s] {max_vol} | {mean_vol}")
