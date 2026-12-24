import os
import sys
import subprocess
from pathlib import Path
from dotenv import load_dotenv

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

# 1. Master Audio with soft fade in/out and broadcast normalization (-16 LUFS)
src_audio = TEMP_DIR / "humpty_mastered_audio.aac"
final_audio = TEMP_DIR / "humpty_broadcast_audio.aac"

print("[1] Mastering Humpty audio with soft fade in/out & loudnorm (-16 LUFS)...")
cmd_audio = [
    "ffmpeg", "-y",
    "-t", "24.5",
    "-i", str(src_audio),
    "-af", "afade=t=in:ss=0:d=0.2,afade=t=out:st=23.5:d=1.0,loudnorm=I=-16:TP=-1.5:LRA=10",
    "-c:a", "aac", "-b:a", "192k",
    str(final_audio)
]
subprocess.run(cmd_audio, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"✅ Mastered Audio: {final_audio} ({final_audio.stat().st_size} bytes)")

# 2. Build Safe-Zone ASS Subtitles
# Rules implemented:
# - Canvas: 1080x1920
# - Safe margins: Top 14% clear (>268px), Bottom 35% empty (>1248px)
# - Subtitles: Centered at 57% down screen (marginV=820 on bottom-align 2 -> y=1100px)
# - 2 Fonts: Hook = Bebas Neue, Subtitles = Montserrat ExtraBold
# - 2-4 words per cue with pop scale
# - Keyword highlight in #FFD300 Golden Yellow (&H0000D3FF)
# - Solid 3px black outline (&H00000000)

ass_content = """[Script Info]
Title: Humpty Dumpty Safe Zone Master
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TopHook,Bebas Neue,70,&H00FFFFFF,&H00000000,&H00000000,&H90000000,-1,0,0,0,100,100,2,0,1,6,3,8,65,65,320,1
Style: Subtitle,Montserrat ExtraBold,56,&H00FFFFFF,&H00000000,&H00000000,&H90000000,-1,0,0,0,100,100,1,0,1,6,3,2,65,65,820,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 1,0:00:00.00,0:00:24.50,TopHook,,0,0,0,,{\\t(0,200,\\fscx108\\fscy108)\\t(200,350,\\fscx100\\fscy100)}HUMPTY DUMPTY GREAT FALL!
Dialogue: 1,0:00:00.00,0:00:01.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}WELCOME TO
Dialogue: 1,0:00:01.50,0:00:03.00,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}TINY TUNES!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:03.00,0:00:04.25,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}HUMPTY DUMPTY
Dialogue: 1,0:00:04.25,0:00:05.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}SAT ON A WALL{\\c&H00FFFFFF&}
Dialogue: 1,0:00:05.50,0:00:06.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}HUMPTY DUMPTY
Dialogue: 1,0:00:06.50,0:00:07.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}HAD A {\\c&H0000D3FF&}GREAT FALL!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:07.50,0:00:10.20,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}ALL THE {\\c&H0000D3FF&}KING'S HORSES{\\c&H00FFFFFF&}
Dialogue: 1,0:00:10.20,0:00:13.00,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}AND ALL THE {\\c&H0000D3FF&}KING'S MEN{\\c&H00FFFFFF&}
Dialogue: 1,0:00:13.00,0:00:14.25,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}COULDN'T PUT {\\c&H0000D3FF&}HUMPTY{\\c&H00FFFFFF&}
Dialogue: 1,0:00:14.25,0:00:15.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}TOGETHER {\\c&H0000D3FF&}AGAIN!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:15.50,0:00:16.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}HUMPTY DUMPTY
Dialogue: 1,0:00:16.50,0:00:17.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}SAT ON A WALL{\\c&H00FFFFFF&}
Dialogue: 1,0:00:17.50,0:00:18.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}HUMPTY DUMPTY
Dialogue: 1,0:00:18.50,0:00:19.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}HAD A {\\c&H0000D3FF&}GREAT FALL!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:19.50,0:00:22.00,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}SING ALONG WITH
Dialogue: 1,0:00:22.00,0:00:24.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}TINY TUNES WORLD!{\\c&H00FFFFFF&}
"""

ass_file = TEMP_DIR / "humpty_safe_zone_subtitles.ass"
with open(ass_file, "w", encoding="utf-8") as f:
    f.write(ass_content.strip())
print(f"✅ Safe Zone ASS Subtitles generated: {ass_file}")

# 3. Master Final Video
raw_video = TEMP_DIR / "raw_humpty_concat.mp4"
out_video = OUTPUT_DIR / "PREVIEW_ONLY_humpty_dumpty_safe_zone_master.mp4"

sub_escaped = str(ass_file).replace("\\", "/").replace(":", "\\:")
fonts_escaped = str(FONTS_DIR).replace("\\", "/").replace(":", "\\:")

filter_str = (
    f"[2:v]scale=130:130,format=yuva420p,geq=lum='p(X,Y)':a='if(lte((X-65)*(X-65)+(Y-65)*(Y-65),65*65),255,0)'[logo];"
    f"[0:v][logo]overlay=W-w-50:60[vbranded];"
    f"[vbranded]subtitles='{sub_escaped}':fontsdir='{fonts_escaped}'[vfinal]"
)

cmd = [
    "ffmpeg", "-y",
    "-i", str(raw_video),
    "-i", str(final_audio),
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

print(f"[3] Mastering final video with FFmpeg to {out_video.name}...")
subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"🎉 MASTER VIDEO CREATED: {out_video}")
print(f"File Size: {out_video.stat().st_size / (1024*1024):.2f} MB")

# 4. Extract Preview Snapshot Frames for Review
print("[4] Extracting review snapshots...")
snapshot_times = [("00:00:03.50", "humpty_sz_frame1.jpg"),
                  ("00:00:07.00", "humpty_sz_frame2.jpg"),
                  ("00:00:12.00", "humpty_sz_frame3.jpg"),
                  ("00:00:18.00", "humpty_sz_frame4.jpg")]

for ts, fname in snapshot_times:
    dest_path = ARTIFACT_DIR / fname
    subprocess.run([
        "ffmpeg", "-y", "-ss", ts,
        "-i", str(out_video),
        "-vframes", "1", "-q:v", "2",
        str(dest_path)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    print(f"✅ Saved snapshot {fname} at {ts} -> {dest_path}")

print("All tasks finished successfully!")
