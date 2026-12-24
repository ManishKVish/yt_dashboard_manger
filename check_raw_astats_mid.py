import subprocess

cmd = [
    "ffmpeg", "-ss", "10", "-t", "10", "-i", r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\humpty_dumpty_raw.mp3",
    "-af", "astats",
    "-f", "null", "-"
]
res = subprocess.run(cmd, capture_output=True, text=True)
for line in res.stderr.splitlines():
    if "RMS level" in line or "Peak level" in line or "Flat factor" in line:
        print(line)
