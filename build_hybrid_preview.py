import os
import sys
import subprocess
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))

TEMP_DIR = BASE_DIR / "temp"
OUTPUT_DIR = BASE_DIR / "output"
IMG_DIR = BASE_DIR / "cache" / "topic_images"

# 1. Scale Minimax AI Video (Hook scene: 5.5s) to exact 1080x1920 @ 30 FPS
ai_clip = TEMP_DIR / "minimax_humpty_hook.mp4"
scaled_ai = TEMP_DIR / "scaled_ai_scene1.mp4"

print("Scaling Minimax AI scene to 1080x1920...")
subprocess.run([
    "ffmpeg", "-y", "-i", str(ai_clip),
    "-t", "5.5",
    "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
    "-preset", "fast", "-crf", "18",
    str(scaled_ai)
], capture_output=True, check=True)

# 2. Render scenes 2, 3, 4 with 2.5D Parallax
from motion_engine import ParallaxMotionEngine
engine = ParallaxMotionEngine(width=1080, height=1920, fps=30)

seg2 = str(TEMP_DIR / "hybrid_seg2.mp4")
seg3 = str(TEMP_DIR / "hybrid_seg3.mp4")
seg4 = str(TEMP_DIR / "hybrid_seg4.mp4")

print("Rendering 2.5D parallax scenes...")
engine.generate_single_scene_motion(str(IMG_DIR / "humpty_scene2.jpg"), duration=5.0, effect="cinematic_zoom", output_path=seg2)
engine.generate_single_scene_motion(str(IMG_DIR / "humpty_scene3.jpg"), duration=6.5, effect="parallax_dolly", output_path=seg3)
engine.generate_single_scene_motion(str(IMG_DIR / "humpty_scene4.jpg"), duration=7.5, effect="beat_pulse", output_path=seg4)

# 3. Concatenate video segments
concat_txt = TEMP_DIR / "hybrid_concat.txt"
with open(concat_txt, "w", encoding="utf-8") as f:
    f.write(f"file '{scaled_ai.resolve()}'\n")
    f.write(f"file '{Path(seg2).resolve()}'\n")
    f.write(f"file '{Path(seg3).resolve()}'\n")
    f.write(f"file '{Path(seg4).resolve()}'\n")

raw_concat = TEMP_DIR / "raw_hybrid.mp4"
subprocess.run([
    "ffmpeg", "-y", "-f", "concat", "-safe", "0",
    "-i", str(concat_txt),
    "-c", "copy",
    str(raw_concat)
], capture_output=True, check=True)

# 4. Master with Sung Audio + Dynamic Subtitles + Logo
audio_path = TEMP_DIR / "humpty_final_sung_audio.aac"
ass_path = TEMP_DIR / "humpty_sung_subtitles.ass"
logo_path = BASE_DIR / "assets" / "logo.jpg"
out_hybrid_video = OUTPUT_DIR / "PREVIEW_ONLY_humpty_dumpty_hybrid_ai.mp4"

sub_escaped = str(ass_path).replace("\\", "/").replace(":", "\\:")
filter_str = (
    f"[2:v]scale=150:150,format=yuva420p,geq=lum='p(X,Y)':a='if(lte((X-75)*(X-75)+(Y-75)*(Y-75),75*75),255,0)'[logo];"
    f"[0:v][logo]overlay=W-w-50:60[vbranded];"
    f"[vbranded]subtitles='{sub_escaped}'[vfinal]"
)

cmd = [
    "ffmpeg", "-y",
    "-i", str(raw_concat),
    "-i", str(audio_path),
    "-i", str(logo_path),
    "-filter_complex", filter_str,
    "-map", "[vfinal]",
    "-map", "1:a",
    "-c:v", "libx264", "-preset", "medium", "-crf", "17",
    "-c:a", "aac", "-b:a", "192k",
    "-pix_fmt", "yuv420p",
    "-shortest",
    str(out_hybrid_video)
]

print("Mastering final hybrid preview video...")
res = subprocess.run(cmd, capture_output=True, text=True)
if res.returncode == 0:
    print(f"🎉 SUCCESS! Hybrid preview video created at: {out_hybrid_video}")
    print(f"Size: {out_hybrid_video.stat().st_size} bytes ({out_hybrid_video.stat().st_size / (1024*1024):.2f} MB)")
else:
    print(f"FFmpeg error:\n{res.stderr}")
