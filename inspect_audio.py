import subprocess
from pathlib import Path

f1 = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\humpty_26s.mp3")
f2 = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\humpty_dumpty_raw.mp3")

for f in [f1, f2]:
    print(f"--- {f.name} ---")
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(f)], capture_output=True, text=True)
    print(f"Duration: {p.stdout.strip()}s")
