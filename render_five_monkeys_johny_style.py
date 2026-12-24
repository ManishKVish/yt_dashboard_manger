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
THUMB_DIR = OUTPUT_DIR / "thumbnails"
LOGO_FILE = BASE_DIR / "assets" / "logo.jpg"
ASSET_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\brain\50d61d0d-c48e-4800-949e-0953ce63aceb")

TEMP_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
THUMB_DIR.mkdir(exist_ok=True)

# 1. Master Audio (0.0s - 24.5s, -16 LUFS)
src_audio = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\monkeys_audio.aac")
soft_audio = TEMP_DIR / "monkeys_mastered_audio.aac"

print("[1] Mastering Five Little Monkeys audio (24.5s, -16 LUFS)...")
cmd_audio = [
    "ffmpeg", "-y",
    "-t", "24.5",
    "-i", str(src_audio),
    "-af", "afade=t=in:ss=0:d=0.2,afade=t=out:st=23.5:d=1.0,loudnorm=I=-16:TP=-1.5:LRA=10",
    "-c:a", "aac", "-b:a", "192k",
    str(soft_audio)
]
subprocess.run(cmd_audio, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"✅ Audio ready: {soft_audio} ({soft_audio.stat().st_size} bytes)")

# 2. Scale AI Video Hook (Scene 1: 5.5s) to 1080x1920 @ 30 FPS
ai_raw = ASSET_DIR / "veo_monkeys_jumping_scene.mp4"
scaled_ai = TEMP_DIR / "scaled_ai_monkeys_scene1.mp4"

print("[2] Scaling AI Video Hook to 1080x1920 @ 30 FPS (5.5s)...")
subprocess.run([
    "ffmpeg", "-y", "-i", str(ai_raw),
    "-t", "5.5",
    "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
    "-preset", "fast", "-crf", "18",
    str(scaled_ai)
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"✅ Scaled AI Hook ready: {scaled_ai} ({scaled_ai.stat().st_size} bytes)")

# 3. Render Scenes 2, 3, 4 with ParallaxMotionEngine (Exact Johny Recipe!)
print("[3] Rendering 2.5D Parallax scenes (cinematic_zoom, parallax_dolly, beat_pulse)...")
engine = ParallaxMotionEngine(width=1080, height=1920, fps=30)

img2 = ASSET_DIR / "scene2_monkey_falling_bump_1795076134094.jpg"
img3 = ASSET_DIR / "scene3_mama_monkey_telephone_1795076155214.jpg"
img4 = ASSET_DIR / "scene4_doctor_owl_clinic_1795076173528.jpg"

seg2 = TEMP_DIR / "monkeys_seg2.mp4"
seg3 = TEMP_DIR / "monkeys_seg3.mp4"
seg4 = TEMP_DIR / "monkeys_seg4.mp4"

bpm = 128.0
engine.generate_single_scene_motion(str(img2), duration=6.0, effect="cinematic_zoom", bpm=bpm, output_path=str(seg2))
print("✅ Scene 2 rendered: cinematic_zoom (6.0s)")

engine.generate_single_scene_motion(str(img3), duration=6.0, effect="parallax_dolly", bpm=bpm, output_path=str(seg3))
print("✅ Scene 3 rendered: parallax_dolly (6.0s)")

engine.generate_single_scene_motion(str(img4), duration=7.0, effect="beat_pulse", bpm=bpm, output_path=str(seg4))
print("✅ Scene 4 rendered: beat_pulse (7.0s)")

# 4. Concatenate Segments
concat_txt = TEMP_DIR / "concat_monkeys.txt"
with open(concat_txt, "w", encoding="utf-8") as f:
    f.write(f"file '{scaled_ai.resolve()}'\n")
    f.write(f"file '{seg2.resolve()}'\n")
    f.write(f"file '{seg3.resolve()}'\n")
    f.write(f"file '{seg4.resolve()}'\n")

raw_concat = TEMP_DIR / "raw_monkeys_concat.mp4"
subprocess.run([
    "ffmpeg", "-y", "-f", "concat", "-safe", "0",
    "-i", str(concat_txt),
    "-c", "copy",
    str(raw_concat)
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"✅ Stitched full video (24.5s): {raw_concat.stat().st_size} bytes")

# 5. Generate Johny-style ASS Subtitles (Top Banner, Bold Center Yellow Lyrics, Bottom Green Subscribe)
sub_content = """[Script Info]
Title: Five Little Monkeys Johny Style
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
Dialogue: 1,0:00:00.00,0:00:02.16,Lyric,,0,0,0,,FIVE LITTLE MONKEYS
Dialogue: 1,0:00:02.16,0:00:04.03,Lyric,,0,0,0,,JUMPING ON THE BED!
Dialogue: 1,0:00:04.03,0:00:06.10,Lyric,,0,0,0,,ONE FELL OFF
Dialogue: 1,0:00:06.10,0:00:07.16,Lyric,,0,0,0,,AND BUMPED HIS HEAD!
Dialogue: 1,0:00:07.16,0:00:09.13,Lyric,,0,0,0,,MAMA CALLED THE DOCTOR
Dialogue: 1,0:00:09.13,0:00:11.16,Lyric,,0,0,0,,AND THE DOCTOR SAID,
Dialogue: 1,0:00:11.16,0:00:15.50,Lyric,,0,0,0,,NO MORE MONKEYS JUMPING ON THE BED!
Dialogue: 1,0:00:15.50,0:00:19.50,Lyric,,0,0,0,,SING ALONG WITH TINY TUNES!
Dialogue: 1,0:00:19.50,0:00:22.20,Lyric,,0,0,0,,FOUR LITTLE MONKEYS
Dialogue: 1,0:00:22.20,0:00:24.50,Lyric,,0,0,0,,JUMPING ON THE BED!
"""

sub_file = TEMP_DIR / "monkeys_johny_subtitles.ass"
with open(sub_file, "w", encoding="utf-8") as f:
    f.write(sub_content.strip())
print(f"✅ Subtitles generated: {sub_file.name}")

# 6. Master Final Video (Clean, crisp Pixar 3D, NO blurry particle blend!)
out_video = OUTPUT_DIR / "PREVIEW_ONLY_five_little_monkeys_johny_style.mp4"

sub_escaped = str(sub_file).replace("\\", "/").replace(":", "\\:")
filter_str = (
    f"[2:v]scale=150:150,format=yuva420p,geq=lum='p(X,Y)':a='if(lte((X-75)*(X-75)+(Y-75)*(Y-75),75*75),255,0)'[logo];"
    f"[0:v][logo]overlay=W-w-50:60[vbranded];"
    f"[vbranded]subtitles='{sub_escaped}'[vfinal]"
)

cmd = [
    "ffmpeg", "-y",
    "-i", str(raw_concat),
    "-i", str(soft_audio),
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

print("[6] Mastering final Five Little Monkeys video...")
subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"🎉 SUCCESS! Five Little Monkeys Master created at: {out_video}")
print(f"Size: {out_video.stat().st_size} bytes ({out_video.stat().st_size / (1024*1024):.2f} MB)")

# 7. Extract Thumbnail
thumb_dest = THUMB_DIR / "thumbnail_monkeys_johny_style.jpg"
subprocess.run([
    "ffmpeg", "-y", "-ss", "00:00:03.00",
    "-i", str(out_video),
    "-vframes", "1", "-q:v", "2",
    str(thumb_dest)
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"✅ Thumbnail saved to: {thumb_dest}")
