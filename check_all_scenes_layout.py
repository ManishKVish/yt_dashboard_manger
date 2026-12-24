import subprocess
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
FONTS_DIR = BASE_DIR / "assets" / "fonts"
TEMP_DIR = BASE_DIR / "temp"

# Let's test on:
# 1. Fire Truck at 3.5s
# 2. Police Car at 9.0s
# 3. Steam Train at 15.0s
# 4. Airplane at 20.0s

test_ass = '''[Script Info]
Title: Test 4 Scenes
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TopHook,Fredoka,66,&H00FFFFFF,&H00000000,&H00000000,&H90000000,-1,0,0,0,100,100,2,0,1,6,3,8,60,60,180,1
Style: Subtitle,Fredoka,60,&H00FFFFFF,&H00000000,&H00000000,&H90000000,-1,0,0,0,100,100,1,0,1,6,3,2,60,60,380,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 1,0:00:00.00,0:00:24.50,TopHook,,0,0,0,,{\\t(0,200,\\fscx106\\fscy106)\\t(200,350,\\fscx100\\fscy100)}LEARN VEHICLE NAMES!
Dialogue: 1,0:00:03.00,0:00:04.20,Subtitle,,0,0,0,,HERE COMES THE
Dialogue: 1,0:00:04.20,0:00:05.50,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,80,\\fscx108\\fscy108)\\t(80,160,\\fscx100\\fscy100)}FIRE TRUCK!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:08.50,0:00:10.00,Subtitle,,0,0,0,,HERE COMES THE
Dialogue: 1,0:00:10.00,0:00:11.50,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,80,\\fscx108\\fscy108)\\t(80,160,\\fscx100\\fscy100)}POLICE CAR!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:14.50,0:00:15.50,Subtitle,,0,0,0,,CHOO-CHOO {\\c&H0000D3FF&\\t(0,80,\\fscx108\\fscy108)\\t(80,160,\\fscx100\\fscy100)}GOES{\\c&H00FFFFFF&}
Dialogue: 1,0:00:15.50,0:00:17.50,Subtitle,,0,0,0,,THE STEAM {\\c&H0000D3FF&\\t(0,80,\\fscx108\\fscy108)\\t(80,160,\\fscx100\\fscy100)}TRAIN!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:19.50,0:00:21.50,Subtitle,,0,0,0,,FLY HIGH {\\c&H0000D3FF&\\t(0,80,\\fscx108\\fscy108)\\t(80,160,\\fscx100\\fscy100)}AIRPLANE!{\\c&H00FFFFFF&}
'''

ass_path = TEMP_DIR / "test_4scenes.ass"
with open(ass_path, "w", encoding="utf-8") as f:
    f.write(test_ass)

sub_esc = str(ass_path).replace("\\", "/").replace(":", "\\:")
fonts_esc = str(FONTS_DIR).replace("\\", "/").replace(":", "\\:")

clips = [
    ("snap_check_truck.jpg", "00:00:04.50"),
    ("snap_check_police.jpg", "00:00:10.50"),
    ("snap_check_train.jpg", "00:00:16.50"),
    ("snap_check_plane.jpg", "00:00:20.50"),
]

for fname, ts in clips:
    out = TEMP_DIR / fname
    subprocess.run([
        "ffmpeg", "-y", "-ss", ts,
        "-i", str(TEMP_DIR / "raw_vehicles_concat.mp4"),
        "-vf", f"subtitles='{sub_esc}':fontsdir='{fonts_esc}'",
        "-vframes", "1", "-q:v", "2",
        str(out)
    ], check=True)
    print(f"Rendered {fname}")
