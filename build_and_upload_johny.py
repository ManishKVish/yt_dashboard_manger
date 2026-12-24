import os
import sys
import json
import time
import subprocess
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))

load_dotenv(BASE_DIR / ".env", override=True)

from motion_engine import ParallaxMotionEngine
from multi_publisher import publish_to_all_platforms
from topic_queue_manager import mark_topic_as_posted

TEMP_DIR = BASE_DIR / "temp"
OUTPUT_DIR = BASE_DIR / "output"
THUMBNAILS = OUTPUT_DIR / "thumbnails"
IMG_DIR = BASE_DIR / "cache" / "topic_images"

ai_clip = TEMP_DIR / "minimax_johny_hook.mp4"
scaled_ai = TEMP_DIR / "scaled_ai_johny_scene1.mp4"

print("1. Scaling Minimax AI scene to 1080x1920 @ 30 FPS...")
subprocess.run([
    "ffmpeg", "-y", "-i", str(ai_clip),
    "-t", "5.5",
    "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
    "-preset", "fast", "-crf", "18",
    str(scaled_ai)
], capture_output=True, check=True)

print("2. Rendering 2.5D parallax scenes...")
engine = ParallaxMotionEngine(width=1080, height=1920, fps=30)
seg2 = str(TEMP_DIR / "johny_seg2.mp4")
seg3 = str(TEMP_DIR / "johny_seg3.mp4")
seg4 = str(TEMP_DIR / "johny_seg4.mp4")

engine.generate_single_scene_motion(str(IMG_DIR / "johny_scene2.jpg"), duration=5.5, effect="cinematic_zoom", output_path=seg2)
engine.generate_single_scene_motion(str(IMG_DIR / "johny_scene3.jpg"), duration=6.0, effect="parallax_dolly", output_path=seg3)
engine.generate_single_scene_motion(str(IMG_DIR / "johny_scene4.jpg"), duration=7.5, effect="beat_pulse", output_path=seg4)

print("3. Concatenating video segments...")
concat_txt = TEMP_DIR / "johny_concat.txt"
with open(concat_txt, "w", encoding="utf-8") as f:
    f.write(f"file '{scaled_ai.resolve()}'\n")
    f.write(f"file '{Path(seg2).resolve()}'\n")
    f.write(f"file '{Path(seg3).resolve()}'\n")
    f.write(f"file '{Path(seg4).resolve()}'\n")

raw_concat = TEMP_DIR / "raw_johny_concat.mp4"
subprocess.run([
    "ffmpeg", "-y", "-f", "concat", "-safe", "0",
    "-i", str(concat_txt),
    "-c", "copy",
    str(raw_concat)
], capture_output=True, check=True)

print("4. Writing ASS subtitles...")
ass_content = """[Script Info]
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
Dialogue: 1,0:00:00.00,0:00:24.50,Header,,0,0,0,,TINY TUNES WORLD
Dialogue: 1,0:00:00.00,0:00:24.50,Footer,,0,0,0,,SUBSCRIBE TO @TINYTUNESWORLD
Dialogue: 1,0:00:00.00,0:00:03.00,Lyric,,0,0,0,,JOHNY, JOHNY? YES, PAPA?
Dialogue: 1,0:00:03.00,0:00:06.00,Lyric,,0,0,0,,EATING SUGAR? NO, PAPA!
Dialogue: 1,0:00:06.00,0:00:10.00,Lyric,,0,0,0,,TELLING LIES? NO, PAPA!
Dialogue: 1,0:00:10.00,0:00:14.00,Lyric,,0,0,0,,OPEN YOUR MOUTH! HA! HA! HA!
Dialogue: 1,0:00:14.00,0:00:17.00,Lyric,,0,0,0,,JOHNY, JOHNY? YES, PAPA?
Dialogue: 1,0:00:17.00,0:00:20.00,Lyric,,0,0,0,,EATING SUGAR? NO, PAPA!
Dialogue: 1,0:00:20.00,0:00:24.50,Lyric,,0,0,0,,SING ALONG WITH TINY TUNES WORLD!
"""
ass_path = TEMP_DIR / "johny_subtitles.ass"
with open(ass_path, "w", encoding="utf-8") as f:
    f.write(ass_content)

audio_path = TEMP_DIR / "johny_eng_mastered.aac"
logo_path = BASE_DIR / "assets" / "logo.jpg"
out_video = OUTPUT_DIR / "tinytunes_11_johny_johny_hybrid_ai.mp4"

print("5. Mastering final video...")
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
    str(out_video)
]
subprocess.run(cmd, capture_output=True, check=True)
print(f"✅ Video ready: {out_video} ({out_video.stat().st_size} bytes)")

thumb_path = THUMBNAILS / "thumbnail_topic_11.jpg"
subprocess.run([
    "ffmpeg", "-y", "-ss", "00:00:03.00",
    "-i", str(out_video),
    "-vframes", "1", "-q:v", "2",
    str(thumb_path)
], capture_output=True)
print(f"🖼️ Thumbnail saved: {thumb_path}")

# 6. Publish to all 3 platforms
title = "Johny Johny Yes Papa Eating Sugar! 🎶👶 #TinyTunesWorld"
desc = (
    "Johny Johny Yes Papa Eating Sugar! 🎶👶\n\n"
    "Sing and laugh along with Johny and Papa in Tiny Tunes World! 🦕🎶\n"
    "The world's favorite toddler rhyme with cute 3D Disney Pixar animation!\n\n"
    "#TinyTunesWorld #JohnyJohnyYesPapa #NurseryRhymes #KidsSongs #ToddlerLearning #Shorts #Reels"
)
tags = [
    "Tiny Tunes World",
    "Johny Johny Yes Papa",
    "Johny Johny",
    "eating sugar no papa",
    "classic nursery rhymes",
    "kids songs",
    "shorts",
    "reels"
]

print(f"\n🚀 Disagreeing / Publishing #{11} '{title}' to YouTube, Instagram, Facebook...")
res = publish_to_all_platforms(
    video_path=str(out_video),
    title=title,
    description=desc,
    tags=tags,
    topic="Johny Johny Yes Papa Eating Sugar"
)
print("=== PUBLISH RESULTS ===")
print(json.dumps(res, indent=2))

mark_topic_as_posted(
    topic_id=11,
    title=title,
    live_urls=res,
    video_path=str(out_video)
)
print("🎉 ALL DONE!")
