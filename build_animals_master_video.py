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
FONTS_DIR = (BASE_DIR / "assets" / "fonts").as_posix().replace(":", "\\:")
LOGO_FILE = BASE_DIR / "assets" / "logo.jpg"
ARTIFACT_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\brain\db3b089e-3ad1-4113-9197-8849a71fc6f7")

print("=== STEP 1: PARALLAX SCENE RENDERING (BEAT-SYNCED) ===")
# Total: 28.04s -> Scene 1: 5.0s, Scene 2: 5.5s, Scene 3: 5.5s, Scene 4: 12.04s
durations = [5.0, 5.5, 5.5, 12.04]
scenes = [
    (IMG_DIR / "animals_scene1.jpg", 5.0, "zoom_in", TEMP_DIR / "animals_beat_seg1.mp4"),
    (IMG_DIR / "animals_scene2.jpg", 5.5, "pan_right", TEMP_DIR / "animals_beat_seg2.mp4"),
    (IMG_DIR / "animals_scene3.jpg", 5.5, "zoom_out", TEMP_DIR / "animals_beat_seg3.mp4"),
    (IMG_DIR / "animals_scene4.jpg", 12.04, "beat_pulse", TEMP_DIR / "animals_beat_seg4.mp4"),
]

engine = ParallaxMotionEngine(width=1080, height=1920, fps=30)
for img_path, dur, eff, out_seg in scenes:
    print(f"  Rendering {out_seg.name} ({dur}s, {eff})...")
    engine.generate_single_scene_motion(str(img_path), duration=dur, effect=eff, output_path=str(out_seg))

print("\n=== STEP 2: STITCHING SCENE SEGMENTS ===")
concat_txt = TEMP_DIR / "concat_animals_beat.txt"
with open(concat_txt, "w", encoding="utf-8") as f:
    for _, _, _, out_seg in scenes:
        f.write(f"file '{out_seg.resolve()}'\n")

raw_concat = TEMP_DIR / "raw_animals_beat_concat.mp4"
subprocess.run([
    "ffmpeg", "-y", "-f", "concat", "-safe", "0",
    "-i", str(concat_txt),
    "-c", "copy",
    str(raw_concat)
], check=True)
print(f"✅ Stitched video: {raw_concat.name}")

print("\n=== STEP 3: CREATING SAFE-ZONE KARAOKE SUBTITLES ASS ===")
ass_content = """[Script Info]
Title: Animals Safe Zone Master
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TopHook,Poppins,64,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3.5,2,8,30,30,160,1
Style: Subtitle,Poppins,58,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3.5,2,2,40,40,280,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:28.04,TopHook,,0,0,0,,LEARN ANIMAL SOUNDS!
Dialogue: 0,0:00:00.60,0:00:02.50,Subtitle,,0,0,0,,THE {\\c&H0000D3FF&}PUPPY DOG{\\c&H00FFFFFF&} IS BARKING
Dialogue: 0,0:00:02.50,0:00:05.00,Subtitle,,0,0,0,,{\\c&H0000D3FF&}WOOF-WOOF,{\\c&H00FFFFFF&} WOOF-WOOF-WOOF!
Dialogue: 0,0:00:05.00,0:00:07.80,Subtitle,,0,0,0,,THE {\\c&H0000D3FF&}FLUFFY CAT{\\c&H00FFFFFF&} IS PURRING
Dialogue: 0,0:00:07.80,0:00:10.50,Subtitle,,0,0,0,,{\\c&H0000D3FF&}MEOW-MEOW,{\\c&H00FFFFFF&} MEOW-MEOW-MEOW!
Dialogue: 0,0:00:10.50,0:00:13.20,Subtitle,,0,0,0,,THE {\\c&H0000D3FF&}BIG ELEPHANT{\\c&H00FFFFFF&} TRUMPETS
Dialogue: 0,0:00:13.20,0:00:16.00,Subtitle,,0,0,0,,LOUD AND {\\c&H0000D3FF&}CLEAR!{\\c&H00FFFFFF&}
Dialogue: 0,0:00:16.00,0:00:18.50,Subtitle,,0,0,0,,THE {\\c&H0000D3FF&}BABY LION{\\c&H00FFFFFF&} ROARS
Dialogue: 0,0:00:18.50,0:00:21.00,Subtitle,,0,0,0,,WITH A BIG {\\c&H0000D3FF&}CHEER!{\\c&H00FFFFFF&}
Dialogue: 0,0:00:21.00,0:00:24.00,Subtitle,,0,0,0,,{\\c&H0000D3FF&}WOOF! MEOW! TRUMPET! ROAR!{\\c&H00FFFFFF&}
Dialogue: 0,0:00:24.00,0:00:27.50,Subtitle,,0,0,0,,{\\c&H0000D3FF&}TINY TUNES WORLD{\\c&H00FFFFFF&} LOVES ANIMALS MORE!
"""

ass_file = TEMP_DIR / "animals_beat_subtitles.ass"
with open(ass_file, "w", encoding="utf-8") as f:
    f.write(ass_content)

print("\n=== STEP 4: MUXING FINAL MASTER WITH BRANDING ===")
master_out = OUTPUT_DIR / "PREVIEW_ONLY_animals_safe_zone_master.mp4"
mastered_audio = TEMP_DIR / "animals_sung_mastered.aac"

ass_posix = ass_file.as_posix().replace(":", "\\:")
filter_complex = (
    f"[2:v]scale=130:130,format=yuva420p,"
    f"geq=lum='p(X,Y)':a='if(lte((X-65)*(X-65)+(Y-65)*(Y-65),65*65),255,0)'[logo];"
    f"[0:v][logo]overlay=W-w-50:60[vbranded];"
    f"[vbranded]subtitles='{ass_posix}':fontsdir='{FONTS_DIR}'[vfinal]"
)

cmd = [
    "ffmpeg", "-y",
    "-i", str(raw_concat),
    "-i", str(mastered_audio),
    "-i", str(LOGO_FILE),
    "-filter_complex", filter_complex,
    "-map", "[vfinal]",
    "-map", "1:a",
    "-c:v", "libx264", "-preset", "medium", "-crf", "17",
    "-c:a", "aac", "-b:a", "192k",
    "-pix_fmt", "yuv420p",
    "-t", "28.04",
    str(master_out)
]
subprocess.run(cmd, check=True)
print(f"✅ Master Video Built: {master_out.name} ({master_out.stat().st_size/1024/1024:.2f} MB)")

print("\n=== STEP 5: EXTRACTING REVIEW FRAMES ===")
frames = [
    ("animal_sz_frame1.jpg", "00:00:02.00"),
    ("animal_sz_frame2.jpg", "00:00:07.00"),
    ("animal_sz_frame3.jpg", "00:00:12.00"),
    ("animal_sz_frame4.jpg", "00:00:17.50"),
]
for fname, ts in frames:
    out_f = ARTIFACT_DIR / fname
    subprocess.run([
        "ffmpeg", "-y", "-ss", ts, "-i", str(master_out),
        "-frames:v", "1", "-q:v", "2", str(out_f)
    ], check=True)
    print(f"  ✓ Frame extracted: {fname} at {ts}")

print("\n🎉 ALL MASTER VIDEO STEPS COMPLETE!")
