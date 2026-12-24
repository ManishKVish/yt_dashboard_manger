import subprocess
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
FONTS_DIR = BASE_DIR / "assets" / "fonts"
TEMP_DIR = BASE_DIR / "temp"

ass_text = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TopHook,Bebas Neue,66,&H00FFFFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,2,0,1,6,3,8,65,65,320,1
Style: Subtitle,Montserrat ExtraBold,52,&H00FFFFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,6,3,2,65,65,820,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 1,0:00:00.00,0:00:02.00,TopHook,,0,0,0,,HUMPTY DUMPTY GREAT FALL! 🥚
Dialogue: 1,0:00:00.00,0:00:02.00,Subtitle,,0,0,0,,HUMPTY DUMPTY {\\c&H0000D3FF&}SAT{\\c&H00FFFFFF&} ON A WALL
"""

test_ass = TEMP_DIR / "test_fonts.ass"
with open(test_ass, "w", encoding="utf-8") as f:
    f.write(ass_text)

test_out = TEMP_DIR / "test_font_render.jpg"
sub_escaped = str(test_ass).replace("\\", "/").replace(":", "\\:")
fonts_escaped = str(FONTS_DIR).replace("\\", "/").replace(":", "\\:")

cmd = [
    "ffmpeg", "-y",
    "-f", "lavfi", "-i", "color=c=navy:s=1080x1920:d=1",
    "-vf", f"subtitles='{sub_escaped}':fontsdir='{fonts_escaped}'",
    "-frames:v", "1",
    "-update", "1",
    str(test_out)
]

res = subprocess.run(cmd, capture_output=True, text=True)
print("Return code:", res.returncode)
if res.returncode == 0:
    print(f"Rendered successfully: {test_out} ({test_out.stat().st_size} bytes)")
else:
    print("Stderr:", res.stderr)
