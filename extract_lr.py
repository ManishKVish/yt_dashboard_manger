import subprocess
from pathlib import Path

# Let's extract 5 seconds of Left only, and 5 seconds of Right only
f1 = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\humpty_26s.mp3")
l_wav = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\temp\left_test.wav")
r_wav = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\temp\right_test.wav")

subprocess.run(["ffmpeg", "-y", "-ss", "00:00:03", "-t", "5", "-i", str(f1), "-af", "pan=1c|c0=c0", str(l_wav)], capture_output=True)
subprocess.run(["ffmpeg", "-y", "-ss", "00:00:03", "-t", "5", "-i", str(f1), "-af", "pan=1c|c0=c1", str(r_wav)], capture_output=True)

print("Left and Right extracts saved.")
