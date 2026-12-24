import os
import subprocess
from pathlib import Path

BASE = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
TEMP = BASE / "temp"
OUTPUT = BASE / "output"
ASSETS = BASE / "assets"
FONTS = (ASSETS / "fonts").as_posix()
LOGO = ASSETS / "logo.jpg"
ARTIFACT_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\brain\db3b089e-3ad1-4113-9197-8849a71fc6f7")

print("=== STEP 1: GENERATING VEHICLES SUNG KARAOKE SUBTITLES ASS ===")

ass_content = """[Script Info]
Title: Vehicles AI Sung Safe Zone Master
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
Dialogue: 0,0:00:00.00,0:00:30.84,TopHook,,0,0,0,,LEARN VEHICLE NAMES!
Dialogue: 0,0:00:00.60,0:00:01.00,Subtitle,,0,0,0,,{\\c&H0000D3FF&}THE{\\c&H00FFFFFF&} FIRE TRUCK IS ROLLING
Dialogue: 0,0:00:01.00,0:00:01.70,Subtitle,,0,0,0,,THE {\\c&H0000D3FF&}FIRE TRUCK{\\c&H00FFFFFF&} IS ROLLING
Dialogue: 0,0:00:01.70,0:00:02.50,Subtitle,,0,0,0,,THE FIRE TRUCK {\\c&H0000D3FF&}IS ROLLING{\\c&H00FFFFFF&}
Dialogue: 0,0:00:02.50,0:00:03.30,Subtitle,,0,0,0,,{\\c&H0000D3FF&}WEE-WOO,{\\c&H00FFFFFF&} WEE-WOO-WEE!
Dialogue: 0,0:00:03.30,0:00:04.20,Subtitle,,0,0,0,,WEE-WOO, {\\c&H0000D3FF&}WEE-WOO-{\\c&H00FFFFFF&}WEE!
Dialogue: 0,0:00:04.20,0:00:05.10,Subtitle,,0,0,0,,WEE-WOO, WEE-WOO-{\\c&H0000D3FF&}WEE!{\\c&H00FFFFFF&}
Dialogue: 0,0:00:05.50,0:00:06.00,Subtitle,,0,0,0,,{\\c&H0000D3FF&}THE{\\c&H00FFFFFF&} POLICE CAR IS ZOOMING
Dialogue: 0,0:00:06.00,0:00:06.90,Subtitle,,0,0,0,,THE {\\c&H0000D3FF&}POLICE CAR{\\c&H00FFFFFF&} IS ZOOMING
Dialogue: 0,0:00:06.90,0:00:07.80,Subtitle,,0,0,0,,THE POLICE CAR {\\c&H0000D3FF&}IS ZOOMING{\\c&H00FFFFFF&}
Dialogue: 0,0:00:08.00,0:00:08.80,Subtitle,,0,0,0,,{\\c&H0000D3FF&}BEEP-BEEP,{\\c&H00FFFFFF&} BEEP-BEEP-BEEP!
Dialogue: 0,0:00:08.80,0:00:09.70,Subtitle,,0,0,0,,BEEP-BEEP, {\\c&H0000D3FF&}BEEP-BEEP-{\\c&H00FFFFFF&}BEEP!
Dialogue: 0,0:00:09.70,0:00:10.80,Subtitle,,0,0,0,,BEEP-BEEP, BEEP-BEEP-{\\c&H0000D3FF&}BEEP!{\\c&H00FFFFFF&}
Dialogue: 0,0:00:11.50,0:00:12.00,Subtitle,,0,0,0,,{\\c&H0000D3FF&}THE{\\c&H00FFFFFF&} STEAM TRAIN IS CHUGGING
Dialogue: 0,0:00:12.00,0:00:12.90,Subtitle,,0,0,0,,THE {\\c&H0000D3FF&}STEAM TRAIN{\\c&H00FFFFFF&} IS CHUGGING
Dialogue: 0,0:00:12.90,0:00:14.00,Subtitle,,0,0,0,,THE STEAM TRAIN {\\c&H0000D3FF&}IS CHUGGING{\\c&H00FFFFFF&}
Dialogue: 0,0:00:14.00,0:00:15.20,Subtitle,,0,0,0,,{\\c&H0000D3FF&}DOWN{\\c&H00FFFFFF&} THE TRACK!
Dialogue: 0,0:00:15.20,0:00:16.60,Subtitle,,0,0,0,,DOWN {\\c&H0000D3FF&}THE TRACK!{\\c&H00FFFFFF&}
Dialogue: 0,0:00:16.80,0:00:17.40,Subtitle,,0,0,0,,{\\c&H0000D3FF&}THE{\\c&H00FFFFFF&} AIRPLANE IS FLYING
Dialogue: 0,0:00:17.40,0:00:18.20,Subtitle,,0,0,0,,THE {\\c&H0000D3FF&}AIRPLANE{\\c&H00FFFFFF&} IS FLYING
Dialogue: 0,0:00:18.20,0:00:18.80,Subtitle,,0,0,0,,THE AIRPLANE {\\c&H0000D3FF&}IS FLYING{\\c&H00FFFFFF&}
Dialogue: 0,0:00:18.80,0:00:19.80,Subtitle,,0,0,0,,{\\c&H0000D3FF&}HIGH{\\c&H00FFFFFF&} AND BACK!
Dialogue: 0,0:00:19.80,0:00:20.80,Subtitle,,0,0,0,,HIGH {\\c&H0000D3FF&}AND BACK!{\\c&H00FFFFFF&}
Dialogue: 0,0:00:21.00,0:00:22.00,Subtitle,,0,0,0,,{\\c&H0000D3FF&}WEE-WOO,{\\c&H00FFFFFF&} BEEP-BEEP
Dialogue: 0,0:00:22.00,0:00:23.20,Subtitle,,0,0,0,,WEE-WOO, {\\c&H0000D3FF&}BEEP-BEEP{\\c&H00FFFFFF&}
Dialogue: 0,0:00:23.20,0:00:24.20,Subtitle,,0,0,0,,{\\c&H0000D3FF&}CHOO-{\\c&H00FFFFFF&}CHOO-CHOO!
Dialogue: 0,0:00:24.20,0:00:25.30,Subtitle,,0,0,0,,CHOO-{\\c&H0000D3FF&}CHOO-CHOO!{\\c&H00FFFFFF&}
Dialogue: 0,0:00:25.50,0:00:26.50,Subtitle,,0,0,0,,{\\c&H0000D3FF&}TINY TUNES{\\c&H00FFFFFF&} WORLD
Dialogue: 0,0:00:26.50,0:00:27.50,Subtitle,,0,0,0,,TINY TUNES {\\c&H0000D3FF&}WORLD{\\c&H00FFFFFF&}
Dialogue: 0,0:00:27.50,0:00:28.40,Subtitle,,0,0,0,,{\\c&H0000D3FF&}IS SINGING{\\c&H00FFFFFF&} WITH YOU!
Dialogue: 0,0:00:28.40,0:00:29.80,Subtitle,,0,0,0,,IS SINGING {\\c&H0000D3FF&}WITH YOU!{\\c&H00FFFFFF&}
"""

ass_file = TEMP / "vehicles_sung_karaoke_subtitles.ass"
with open(ass_file, "w", encoding="utf-8") as f:
    f.write(ass_content)
print(f"✅ Generated ASS file: {ass_file.name} ({ass_file.stat().st_size} bytes)")

print("\n=== STEP 2: ENCODING MASTER VIDEO ===")
concat_video = TEMP / "raw_vehicles_sung_concat.mp4"
mastered_audio = TEMP / "vehicles_sung_mastered_audio.aac"
master_out = OUTPUT / "PREVIEW_ONLY_vehicles_safe_zone_master.mp4"

ass_posix = ass_file.as_posix().replace(":", "\\:")
fonts_posix = FONTS.replace(":", "\\:")

filter_complex = (
    f"[2:v]scale=130:130,format=yuva420p,"
    f"geq=lum='p(X,Y)':a='if(lte((X-65)*(X-65)+(Y-65)*(Y-65),65*65),255,0)'[logo];"
    f"[0:v][logo]overlay=W-w-50:60[vbranded];"
    f"[vbranded]subtitles='{ass_posix}':fontsdir='{fonts_posix}'[vfinal]"
)

cmd = [
    "ffmpeg", "-y",
    "-i", str(concat_video),
    "-i", str(mastered_audio),
    "-i", str(LOGO),
    "-filter_complex", filter_complex,
    "-map", "[vfinal]",
    "-map", "1:a",
    "-c:v", "libx264",
    "-preset", "medium",
    "-crf", "17",
    "-c:a", "aac",
    "-b:a", "192k",
    "-pix_fmt", "yuv420p",
    "-t", "30.83",
    str(master_out)
]

print("Running FFmpeg build command...")
res = subprocess.run(cmd, capture_output=True, text=True)
if res.returncode != 0:
    print("FFmpeg Error:\n", res.stderr[-1000:])
    raise RuntimeError("FFmpeg encode failed!")

print(f"✅ Master Video Built Successfully: {master_out.name} ({master_out.stat().st_size} bytes)")

print("\n=== STEP 3: EXTRACTING 4 VERIFICATION FRAMES FOR USER REVIEW ===")
# Frame 1: Fire truck during line 1 (00:00:01.80)
# Frame 2: Police car during line 4 (00:00:09.00)
# Frame 3: Steam train during line 5 (00:00:12.50)
# Frame 4: Airplane during line 7 (00:00:18.00)
review_points = [
    ("veh_sz_frame1.jpg", "00:00:01.80"),
    ("veh_sz_frame2.jpg", "00:00:09.00"),
    ("veh_sz_frame3.jpg", "00:00:12.50"),
    ("veh_sz_frame4.jpg", "00:00:18.00")
]

for fname, timestamp in review_points:
    out_img = ARTIFACT_DIR / fname
    cmd_frame = [
        "ffmpeg", "-y",
        "-ss", timestamp,
        "-i", str(master_out),
        "-frames:v", "1",
        "-q:v", "2",
        str(out_img)
    ]
    subprocess.run(cmd_frame, check=True)
    print(f"✅ Extracted review frame: {fname} at {timestamp}")

print("\nALL STEPS COMPLETED!")
