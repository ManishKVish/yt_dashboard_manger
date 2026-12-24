import subprocess

cmd = [
    "ffmpeg", "-i", r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\humpty_dumpty_raw.mp3",
    "-af", "astats=metadata=1:reset=1",
    "-f", "null", "-"
]
res = subprocess.run(cmd, capture_output=True, text=True)
for line in res.stderr.splitlines():
    if "Channel:" in line or "RMS level" in line or "Peak level" in line or "Crest factor" in line:
        print(line)
