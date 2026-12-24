from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
TEMP_DIR = BASE_DIR / "temp"

header = """[Script Info]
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
"""

# 1. Vehicles
v_subs = header + """Dialogue: 1,0:00:00.00,0:00:24.50,TopHook,,0,0,0,,{\\t(0,200,\\fscx108\\fscy108)\\t(200,350,\\fscx100\\fscy100)}LEARN VEHICLE NAMES!
Dialogue: 1,0:00:00.00,0:00:01.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}WELCOME TO
Dialogue: 1,0:00:01.50,0:00:03.00,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}TINY TUNES!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:03.00,0:00:05.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}HERE COMES THE
Dialogue: 1,0:00:05.50,0:00:08.00,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}FIRE TRUCK!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:08.00,0:00:10.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}HERE COMES THE
Dialogue: 1,0:00:10.50,0:00:13.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}POLICE CAR!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:13.50,0:00:16.00,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}CHOO-CHOO GOES
Dialogue: 1,0:00:16.00,0:00:18.80,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}THE {\\c&H0000D3FF&}STEAM TRAIN!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:18.80,0:00:21.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}FLY HIGH
Dialogue: 1,0:00:21.50,0:00:23.00,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}AIRPLANE!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:23.00,0:00:24.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}TINY TUNES WORLD!{\\c&H00FFFFFF&}
"""

with open(TEMP_DIR / "vehicles_safe_zone_subtitles.ass", "w", encoding="utf-8") as f:
    f.write(v_subs.strip())

# 2. Fruits
f_subs = header + """Dialogue: 1,0:00:00.00,0:00:24.50,TopHook,,0,0,0,,{\\t(0,200,\\fscx108\\fscy108)\\t(200,350,\\fscx100\\fscy100)}LEARN FRUIT NAMES!
Dialogue: 1,0:00:00.00,0:00:01.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}WELCOME TO
Dialogue: 1,0:00:01.50,0:00:03.00,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}TINY TUNES!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:03.00,0:00:05.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}LOOK AT THE
Dialogue: 1,0:00:05.50,0:00:08.00,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}SWEET {\\c&H0000D3FF&}BANANA!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:08.00,0:00:10.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}JUICY ROUND
Dialogue: 1,0:00:10.50,0:00:13.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}YUMMY {\\c&H0000D3FF&}ORANGE!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:13.50,0:00:16.00,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}SWEET RED
Dialogue: 1,0:00:16.00,0:00:18.80,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}ROSY {\\c&H0000D3FF&}STRAWBERRY!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:18.80,0:00:21.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}BIG SLICE OF
Dialogue: 1,0:00:21.50,0:00:23.00,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}WATERMELON!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:23.00,0:00:24.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}TINY TUNES WORLD!{\\c&H00FFFFFF&}
"""

with open(TEMP_DIR / "fruits_safe_zone_subtitles.ass", "w", encoding="utf-8") as f:
    f.write(f_subs.strip())

# 3. Numbers
n_subs = header + """Dialogue: 1,0:00:00.00,0:00:24.50,TopHook,,0,0,0,,{\\t(0,200,\\fscx108\\fscy108)\\t(200,350,\\fscx100\\fscy100)}LET'S COUNT NUMBERS!
Dialogue: 1,0:00:00.00,0:00:01.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}LET'S COUNT
Dialogue: 1,0:00:01.50,0:00:03.00,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}TOGETHER!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:03.00,0:00:05.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}NUMBER {\\c&H0000D3FF&}ONE!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:05.50,0:00:08.00,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}ONE BABY DINO
Dialogue: 1,0:00:08.00,0:00:10.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}NUMBER {\\c&H0000D3FF&}TWO!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:10.50,0:00:13.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}TWO BOUNCING BUNNIES
Dialogue: 1,0:00:13.50,0:00:16.00,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}NUMBER {\\c&H0000D3FF&}THREE!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:16.00,0:00:18.80,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}THREE STAR BALLOONS
Dialogue: 1,0:00:18.80,0:00:21.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}NUMBERS {\\c&H0000D3FF&}FOUR AND FIVE!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:21.50,0:00:23.00,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}GREAT JOB!
Dialogue: 1,0:00:23.00,0:00:24.50,Subtitle,,0,0,0,,{\\t(0,100,\\fscx106\\fscy106)\\t(100,200,\\fscx100\\fscy100)}{\\c&H0000D3FF&}TINY TUNES WORLD!{\\c&H00FFFFFF&}
"""

with open(TEMP_DIR / "numbers_safe_zone_subtitles.ass", "w", encoding="utf-8") as f:
    f.write(n_subs.strip())

print("All 3 ASS subtitle files created successfully!")
