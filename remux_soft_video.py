import subprocess
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
OUTPUT_DIR = BASE_DIR / "output"
TEMP_DIR = BASE_DIR / "temp"

orig_video = OUTPUT_DIR / "PREVIEW_ONLY_humpty_dumpty_safe_zone_master.mp4"
soft_audio = TEMP_DIR / "humpty_soft_master_v3.aac"
temp_output = OUTPUT_DIR / "PREVIEW_ONLY_humpty_dumpty_safe_zone_master_soft.mp4"

cmd = [
    "ffmpeg", "-y",
    "-i", str(orig_video),
    "-i", str(soft_audio),
    "-map", "0:v",
    "-map", "1:a",
    "-c:v", "copy",
    "-c:a", "copy",
    "-shortest",
    str(temp_output)
]

print("Remuxing with mastered soft audio...")
res = subprocess.run(cmd, capture_output=True, text=True)
if res.returncode == 0:
    print(f"Success! {temp_output} ({temp_output.stat().st_size} bytes)")
    # Replace original master with this soft audio master
    orig_backup = OUTPUT_DIR / "backup_humpty_before_soft.mp4"
    if orig_video.exists():
        orig_video.replace(orig_backup)
    temp_output.replace(orig_video)
    print(f"✅ Replaced {orig_video.name} with new soft audio master!")
    print(f"New file size: {orig_video.stat().st_size} bytes ({orig_video.stat().st_size / (1024*1024):.2f} MB)")
else:
    print("Error:", res.stderr)
