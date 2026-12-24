import subprocess
from pathlib import Path

BASE = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
FONTS = (BASE / "assets" / "fonts").as_posix()
TEMP = BASE / "temp"

ass_test = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TopHook,Poppins,64,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3.5,2,8,30,30,160,1
Style: Subtitle,Poppins,60,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3.5,2,2,40,40,360,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:05.00,TopHook,,0,0,0,,LEARN VEHICLE NAMES!
Dialogue: 0,0:00:00.00,0:00:05.00,Subtitle,,0,0,0,,THE {\\c&H0000D3FF&}STEAM TRAIN{\\c&H00FFFFFF&} IS CHUGGING
"""

ass_path = TEMP / "test_poppins.ass"
with open(ass_path, "w", encoding="utf-8") as f:
    f.write(ass_test)

ass_posix = ass_path.as_posix().replace(":", "\\:")
fonts_posix = FONTS.replace(":", "\\:")
vf = f"subtitles='{ass_posix}':fontsdir='{fonts_posix}'"

cmd = [
    "ffmpeg", "-y",
    "-loop", "1", "-i", (BASE / "cache" / "topic_images" / "vehicle_scene3.jpg").as_posix(),
    "-vf", vf,
    "-frames:v", "1",
    (TEMP / "test_poppins_render.jpg").as_posix()
]
res = subprocess.run(cmd, capture_output=True, text=True)
print("FFmpeg return code:", res.returncode)
if res.returncode != 0:
    print("STDERR:", res.stderr[-500:])
else:
    print("Generated test_poppins_render.jpg successfully!")
