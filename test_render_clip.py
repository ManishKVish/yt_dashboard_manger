import subprocess
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
FONTS_DIR = BASE_DIR / "assets" / "fonts"
TEMP_DIR = BASE_DIR / "temp"

ass_file = TEMP_DIR / "test_v1.ass"
sub_esc = str(ass_file).replace("\\", "/").replace(":", "\\:")
fonts_esc = str(FONTS_DIR).replace("\\", "/").replace(":", "\\:")

cmd = [
    "ffmpeg", "-y",
    "-ss", "00:00:13.50", "-t", "4.0",
    "-i", str(TEMP_DIR / "raw_vehicles_concat.mp4"),
    "-vf", f"subtitles='{sub_esc}':fontsdir='{fonts_esc}'",
    "-c:v", "libx264", "-crf", "18", "-preset", "fast",
    str(TEMP_DIR / "test_v1_clip.mp4")
]
subprocess.run(cmd, check=True)
print("Successfully rendered test_v1_clip.mp4!")
