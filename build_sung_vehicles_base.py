import os
import sys
import subprocess
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))

from motion_engine import ParallaxMotionEngine

TEMP_DIR = BASE_DIR / "temp"
OUTPUT_DIR = BASE_DIR / "output"
IMG_DIR = BASE_DIR / "cache" / "topic_images"
FONTS_DIR = BASE_DIR / "assets" / "fonts"
LOGO_FILE = BASE_DIR / "assets" / "logo.jpg"
ARTIFACT_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\brain\db3b089e-3ad1-4113-9197-8849a71fc6f7")

print("=== STEP 1: MASTERING SUNG AUDIO (30.84s, -17.8 LUFS) ===")
raw_sung_mp3 = TEMP_DIR / "minimax_sung_vehicles_full.mp3"
mastered_sung_aac = TEMP_DIR / "vehicles_sung_mastered_audio.aac"

# De-harshing EQ + gentle broadcast compression + soft fade out + loudnorm
audio_filter = (
    "equalizer=f=250:g=2.0:width_type=o:w=1.0,"
    "equalizer=f=3500:g=-3.5:width_type=o:w=1.0,"
    "equalizer=f=7500:g=-3.0:width_type=o:w=1.0,"
    "lowpass=f=12000,"
    "acompressor=threshold=-18dB:ratio=2:attack=20:release=250,"
    "afade=t=in:ss=0:d=0.2,afade=t=out:st=29.3:d=1.5,"
    "loudnorm=I=-17.8:TP=-2.5:LRA=8.0"
)

cmd_audio = [
    "ffmpeg", "-y",
    "-i", str(raw_sung_mp3),
    "-af", audio_filter,
    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
    str(mastered_sung_aac)
]
subprocess.run(cmd_audio, check=True)
print(f"✅ Mastered sung audio: {mastered_sung_aac.name} ({mastered_sung_aac.stat().st_size} bytes)")

print("\n=== STEP 2: RENDERING 2.5D EXTENDED SCENE 4 (AIRPLANE, 13.34s) ===")
# Total duration: 30.84s (Hook 5.5s + Police 6.0s + Train 6.0s + Airplane 13.34s)
plane_seg_long = TEMP_DIR / "vehicle_seg4_long.mp4"
engine = ParallaxMotionEngine(width=1080, height=1920, fps=30)
engine.generate_single_scene_motion(
    str(IMG_DIR / "vehicle_scene4.jpg"),
    duration=13.34,
    effect="beat_pulse",
    output_path=str(plane_seg_long)
)
print(f"✅ Extended Airplane segment: {plane_seg_long.name} ({plane_seg_long.stat().st_size} bytes)")

print("\n=== STEP 3: CONCATENATING 30.84s VIDEO SEGMENTS ===")
concat_txt = TEMP_DIR / "concat_vehicles_sung.txt"
with open(concat_txt, "w", encoding="utf-8") as f:
    f.write(f"file '{(TEMP_DIR / 'scaled_ai_vehicles_scene1.mp4').resolve()}'\n")
    f.write(f"file '{(TEMP_DIR / 'vehicle_seg2.mp4').resolve()}'\n")
    f.write(f"file '{(TEMP_DIR / 'vehicle_seg3.mp4').resolve()}'\n")
    f.write(f"file '{plane_seg_long.resolve()}'\n")

raw_concat = TEMP_DIR / "raw_vehicles_sung_concat.mp4"
subprocess.run([
    "ffmpeg", "-y", "-f", "concat", "-safe", "0",
    "-i", str(concat_txt),
    "-c", "copy",
    str(raw_concat)
], check=True)
print(f"✅ Raw stitched video: {raw_concat.name} ({raw_concat.stat().st_size} bytes)")
