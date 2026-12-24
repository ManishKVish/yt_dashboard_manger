import os
import sys
import subprocess
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))
load_dotenv(BASE_DIR / ".env")

from motion_engine import ParallaxMotionEngine

TEMP_DIR = BASE_DIR / "temp"
OUTPUT_DIR = BASE_DIR / "output"
CACHE_DIR = BASE_DIR / "cache" / "topic_images"
LOGO_FILE = BASE_DIR / "assets" / "logo.jpg"

# 1. Scale Minimax AI Hook (Scene 1: 5.5s) to exact 1080x1920 @ 30 FPS
ai_clip = TEMP_DIR / "minimax_london_hook.mp4"
scaled_ai = TEMP_DIR / "scaled_ai_london_johny_style.mp4"

print("[1] Scaling Minimax AI Hook to 1080x1920 @ 30 FPS (5.5s)...")
subprocess.run([
    "ffmpeg", "-y", "-i", str(ai_clip),
    "-t", "5.5",
    "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
    "-preset", "fast", "-crf", "18",
    str(scaled_ai)
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"✅ Scaled AI Hook ready: {scaled_ai.stat().st_size} bytes")

# 2. Render 2.5D Parallax scenes using ParallaxMotionEngine (Exact Johny Recipe!)
print("[2] Rendering 2.5D Parallax scenes (cinematic_zoom, parallax_dolly, beat_pulse)...")
engine = ParallaxMotionEngine(width=1080, height=1920, fps=30)

seg2 = TEMP_DIR / "london_johny_seg2.mp4"
seg3 = TEMP_DIR / "london_johny_seg3.mp4"
seg4 = TEMP_DIR / "london_johny_seg4.mp4"

# Audio is ~120 BPM
bpm = 120.0
engine.generate_single_scene_motion(str(CACHE_DIR / "london_scene2.jpg"), duration=6.5, effect="cinematic_zoom", bpm=bpm, output_path=str(seg2))
print("✅ Scene 2 rendered: cinematic_zoom")

engine.generate_single_scene_motion(str(CACHE_DIR / "london_scene3.jpg"), duration=6.5, effect="parallax_dolly", bpm=bpm, output_path=str(seg3))
print("✅ Scene 3 rendered: parallax_dolly")

engine.generate_single_scene_motion(str(CACHE_DIR / "london_scene4.jpg"), duration=6.5, effect="beat_pulse", bpm=bpm, output_path=str(seg4))
print("✅ Scene 4 rendered: beat_pulse")

# 3. Concatenate video segments
concat_txt = TEMP_DIR / "concat_london_johny.txt"
with open(concat_txt, "w", encoding="utf-8") as f:
    f.write(f"file '{scaled_ai.resolve()}'\n")
    f.write(f"file '{seg2.resolve()}'\n")
    f.write(f"file '{seg3.resolve()}'\n")
    f.write(f"file '{seg4.resolve()}'\n")

raw_concat = TEMP_DIR / "raw_london_johny_concat.mp4"
subprocess.run([
    "ffmpeg", "-y", "-f", "concat", "-safe", "0",
    "-i", str(concat_txt),
    "-c", "copy",
    str(raw_concat)
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"✅ Stitched full video: {raw_concat.stat().st_size} bytes")

# 4. Generate Johny-style ASS Subtitles (Top Banner, Bold Center Lyrics, Bottom Green Subscribe)
sub_content = """[Script Info]
Title: London Bridge Johny Style
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Header,Arial Black,44,&H00FFFFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,2,0,1,6,3,8,40,40,210,1
Style: Lyric,Arial Black,48,&H0000FFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,6,2,2,60,60,420,1
Style: Footer,Arial Black,34,&H0033FF33,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,4,2,2,40,40,160,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 1,0:00:00.00,0:00:25.00,Header,,0,0,0,,TINY TUNES WORLD
Dialogue: 1,0:00:00.00,0:00:25.00,Footer,,0,0,0,,SUBSCRIBE TO @TINYTUNESWORLD
Dialogue: 1,0:00:00.04,0:00:02.34,Lyric,,0,0,0,,LONDON BRIDGE IS FALLING DOWN!
Dialogue: 1,0:00:02.34,0:00:04.12,Lyric,,0,0,0,,FALLING DOWN, FALLING DOWN!
Dialogue: 1,0:00:04.12,0:00:06.51,Lyric,,0,0,0,,LONDON BRIDGE IS FALLING DOWN!
Dialogue: 1,0:00:06.51,0:00:08.27,Lyric,,0,0,0,,MY FAIR LADY!
Dialogue: 1,0:00:08.27,0:00:11.12,Lyric,,0,0,0,,BUILD IT UP WITH IRON BARS!
Dialogue: 1,0:00:11.12,0:00:12.80,Lyric,,0,0,0,,IRON BARS, IRON BARS!
Dialogue: 1,0:00:12.80,0:00:15.31,Lyric,,0,0,0,,BUILD IT UP WITH IRON BARS!
Dialogue: 1,0:00:15.31,0:00:16.99,Lyric,,0,0,0,,MY FAIR LADY!
Dialogue: 1,0:00:16.99,0:00:19.90,Lyric,,0,0,0,,IRON BARS WILL BEND AND BREAK!
Dialogue: 1,0:00:19.90,0:00:21.70,Lyric,,0,0,0,,BEND AND BREAK, BEND AND BREAK!
Dialogue: 1,0:00:21.70,0:00:24.15,Lyric,,0,0,0,,IRON BARS WILL BEND AND BREAK!
Dialogue: 1,0:00:24.15,0:00:25.00,Lyric,,0,0,0,,SING ALONG WITH TINY TUNES WORLD!
"""

sub_file = TEMP_DIR / "london_johny_subtitles.ass"
with open(sub_file, "w", encoding="utf-8") as f:
    f.write(sub_content.strip())
print(f"✅ Subtitles generated: {sub_file.name}")

# 5. Master Final Video (Clean, crisp Pixar 3D, NO blurry particle blend!)
audio_path = TEMP_DIR / "soft_audio_17.aac"
out_video = OUTPUT_DIR / "PREVIEW_ONLY_london_bridge_johny_style.mp4"

sub_escaped = str(sub_file).replace("\\", "/").replace(":", "\\:")
filter_str = (
    f"[2:v]scale=150:150,format=yuva420p,geq=lum='p(X,Y)':a='if(lte((X-75)*(X-75)+(Y-75)*(Y-75),75*75),255,0)'[logo];"
    f"[0:v][logo]overlay=W-w-50:60[vbranded];"
    f"[vbranded]subtitles='{sub_escaped}'[vfinal]"
)

cmd = [
    "ffmpeg", "-y",
    "-i", str(raw_concat),
    "-i", str(audio_path),
    "-i", str(LOGO_FILE),
    "-filter_complex", filter_str,
    "-map", "[vfinal]",
    "-map", "1:a",
    "-c:v", "libx264", "-preset", "medium", "-crf", "17",
    "-c:a", "aac", "-b:a", "192k",
    "-pix_fmt", "yuv420p",
    "-shortest",
    str(out_video)
]

print("[5] Mastering final video with exact Johny Johny pipeline...")
subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"🎉 SUCCESS! London Bridge Johny-Style Master created at: {out_video}")
print(f"Size: {out_video.stat().st_size} bytes ({out_video.stat().st_size / (1024*1024):.2f} MB)")
