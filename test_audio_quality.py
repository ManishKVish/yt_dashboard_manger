import subprocess
from pathlib import Path

# Let's inspect humpty_26s.mp3 loudnorm
cmd = [
    "ffmpeg", "-i", r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\humpty_26s.mp3",
    "-af", "loudnorm=print_format=json",
    "-f", "null", "-"
]
res = subprocess.run(cmd, capture_output=True, text=True)
print("=== humpty_26s.mp3 loudnorm ===")
for line in res.stderr.splitlines():
    if any(k in line for k in ["input_i", "input_tp", "input_lra", "input_thresh"]):
        print(line)

# Let's check humpty_broadcast_audio.aac
cmd2 = [
    "ffmpeg", "-i", r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\temp\humpty_broadcast_audio.aac",
    "-af", "loudnorm=print_format=json",
    "-f", "null", "-"
]
res2 = subprocess.run(cmd2, capture_output=True, text=True)
print("=== humpty_broadcast_audio.aac loudnorm ===")
for line in res2.stderr.splitlines():
    if any(k in line for k in ["input_i", "input_tp", "input_lra", "input_thresh"]):
        print(line)
