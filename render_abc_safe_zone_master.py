import os
import sys
import subprocess
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
FONTS_DIR = BASE_DIR / "assets" / "fonts"
TEMP_DIR = BASE_DIR / "temp"
OUTPUT_DIR = BASE_DIR / "output"
THUMB_DIR = OUTPUT_DIR / "thumbnails"
LOGO_FILE = BASE_DIR / "assets" / "logo.jpg"
ARTIFACT_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\brain\db3b089e-3ad1-4113-9197-8849a71fc6f7")

TEMP_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
THUMB_DIR.mkdir(exist_ok=True)

ai_raw = TEMP_DIR / "minimax_abc_hook.mp4"
scaled_ai = TEMP_DIR / "scaled_ai_abc_scene1.mp4"

if not ai_raw.exists() or ai_raw.stat().st_size < 50000:
    print(f"Waiting for {ai_raw.name}...")
    sys.exit(1)

# 1. Scale Minimax AI Video to 1080x1920 @ 30 FPS (5.5s)
print("[1] Scaling Minimax AI Hook to 1080x1920 @ 30 FPS (5.5s)...")
subprocess.run([
    "ffmpeg", "-y", "-i", str(ai_raw),
    "-t", "5.5",
    "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
    "-preset", "fast", "-crf", "18",
    str(scaled_ai)
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"✅ Scaled AI Hook: {scaled_ai} ({scaled_ai.stat().st_size} bytes)")

# 2. Concatenate 4 Scenes (Total 24.5s)
seg2 = TEMP_DIR / "abc_seg2.mp4"
seg3 = TEMP_DIR / "abc_seg3.mp4"
seg4 = TEMP_DIR / "abc_seg4.mp4"

concat_txt = TEMP_DIR / "concat_abc.txt"
with open(concat_txt, "w", encoding="utf-8") as f:
    f.write(f"file '{scaled_ai.resolve()}'\n")
    f.write(f"file '{seg2.resolve()}'\n")
    f.write(f"file '{seg3.resolve()}'\n")
    f.write(f"file '{seg4.resolve()}'\n")

raw_concat = TEMP_DIR / "raw_abc_concat.mp4"
subprocess.run([
    "ffmpeg", "-y", "-f", "concat", "-safe", "0",
    "-i", str(concat_txt),
    "-c", "copy",
    str(raw_concat)
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"✅ Stitched full video (24.5s): {raw_concat.stat().st_size} bytes")

# 3. Build Safe-Zone ASS Subtitles
# - Hook: Bebas Neue, 72pt, ALL CAPS, y=320px safe zone
# - Subtitles: Montserrat ExtraBold, 56pt, 57% down screen (y=1100px)
# - 2-4 words per cue with pop scale
# - Golden Yellow #FFD300 accent on operative keywords
# - Bottom 35% completely empty

ass_content = """[Script Info]
Title: ABC Phonics Safe Zone Master
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TopHook,Bebas Neue,72,&H00FFFFFF,&H00000000,&H00000000,&H90000000,-1,0,0,0,100,100,2,0,1,6,3,8,65,65,320,1
Style: Subtitle,Montserrat ExtraBold,56,&H00FFFFFF,&H00000000,&H00000000,&H90000000,-1,0,0,0,100,100,1,0,1,6,3,2,65,65,820,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 1,0:00:00.00,0:00:24.50,TopHook,,0,0,0,,{\\t(0,200,\\fscx108\\fscy108)\\t(200,350,\\fscx100\\fscy100)}LEARN ABC PHONICS!
Dialogue: 1,0:00:00.00,0:00:01.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}WELCOME TO
Dialogue: 1,0:00:01.50,0:00:03.00,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}TINY TUNES!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:03.00,0:00:04.25,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}A{\\c&H00FFFFFF&} IS FOR APPLE
Dialogue: 1,0:00:04.25,0:00:05.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}AH, AH, {\\c&H0000D3FF&}APPLE!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:05.50,0:00:08.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}B{\\c&H00FFFFFF&} IS FOR BALL
Dialogue: 1,0:00:08.50,0:00:11.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}BUH, BUH, {\\c&H0000D3FF&}BALL!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:11.50,0:00:14.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}C{\\c&H00FFFFFF&} IS FOR CAT
Dialogue: 1,0:00:14.50,0:00:17.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}KUH, KUH, {\\c&H0000D3FF&}CAT!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:17.50,0:00:20.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}D{\\c&H00FFFFFF&} IS FOR DOG
Dialogue: 1,0:00:20.50,0:00:22.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}SING ALONG WITH
Dialogue: 1,0:00:22.50,0:00:24.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}TINY TUNES WORLD!{\\c&H00FFFFFF&}
"""

ass_file = TEMP_DIR / "abc_safe_zone_subtitles.ass"
with open(ass_file, "w", encoding="utf-8") as f:
    f.write(ass_content.strip())
print(f"✅ Safe Zone ASS Subtitles: {ass_file}")

# 4. Master Final Video
audio_file = TEMP_DIR / "abc_mastered_audio.aac"
out_video = OUTPUT_DIR / "PREVIEW_ONLY_abc_phonics_safe_zone_master.mp4"

sub_escaped = str(ass_file).replace("\\", "/").replace(":", "\\:")
fonts_escaped = str(FONTS_DIR).replace("\\", "/").replace(":", "\\:")

filter_str = (
    f"[2:v]scale=130:130,format=yuva420p,geq=lum='p(X,Y)':a='if(lte((X-65)*(X-65)+(Y-65)*(Y-65),65*65),255,0)'[logo];"
    f"[0:v][logo]overlay=W-w-50:60[vbranded];"
    f"[vbranded]subtitles='{sub_escaped}':fontsdir='{fonts_escaped}'[vfinal]"
)

cmd = [
    "ffmpeg", "-y",
    "-i", str(raw_concat),
    "-i", str(audio_file),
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

print("[4] Mastering final ABC Phonics video...")
subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"🎉 MASTER VIDEO CREATED: {out_video}")
print(f"File Size: {out_video.stat().st_size / (1024*1024):.2f} MB")

# 5. Extract Review Snapshots
print("[5] Extracting review snapshots...")
snapshot_times = [("00:00:03.50", "abc_sz_frame1.jpg"),
                  ("00:00:07.50", "abc_sz_frame2.jpg"),
                  ("00:00:13.00", "abc_sz_frame3.jpg"),
                  ("00:00:19.00", "abc_sz_frame4.jpg")]

for ts, fname in snapshot_times:
    dest_path = ARTIFACT_DIR / fname
    subprocess.run([
        "ffmpeg", "-y", "-ss", ts,
        "-i", str(out_video),
        "-vframes", "1", "-q:v", "2",
        str(dest_path)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    print(f"✅ Saved snapshot {fname} at {ts} -> {dest_path}")

print("ABC Phonics production complete!")
