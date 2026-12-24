from pathlib import Path

TEMP_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\temp")

# 1. VEHICLES ASS
veh_ass = """[Script Info]
Title: Vehicles Safe Zone Master - Dynamic Karaoke
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TopHook,Poppins,66,&H00FFFFFF,&H00000000,&H00000000,&H90000000,-1,0,0,0,100,100,2,0,1,5,3,8,60,60,160,1
Style: Subtitle,Poppins,60,&H00FFFFFF,&H00000000,&H00000000,&H90000000,-1,0,0,0,100,100,1,0,1,5,3,2,60,60,360,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 1,0:00:00.00,0:00:24.50,TopHook,,0,0,0,,{\\t(0,250,\\fscx106\\fscy106)\\t(250,400,\\fscx100\\fscy100)}LEARN VEHICLE NAMES!
Dialogue: 1,0:00:00.40,0:00:00.90,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}WELCOME{\\c&H00FFFFFF&} TO
Dialogue: 1,0:00:00.90,0:00:01.30,Subtitle,,0,0,0,,WELCOME {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}TO{\\c&H00FFFFFF&}
Dialogue: 1,0:00:01.30,0:00:02.00,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}TINY{\\c&H00FFFFFF&} TUNES!
Dialogue: 1,0:00:02.00,0:00:02.80,Subtitle,,0,0,0,,TINY {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}TUNES!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:03.00,0:00:03.40,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}HERE{\\c&H00FFFFFF&} COMES THE
Dialogue: 1,0:00:03.40,0:00:03.80,Subtitle,,0,0,0,,HERE {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}COMES{\\c&H00FFFFFF&} THE
Dialogue: 1,0:00:03.80,0:00:04.20,Subtitle,,0,0,0,,HERE COMES {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}THE{\\c&H00FFFFFF&}
Dialogue: 1,0:00:04.20,0:00:04.80,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}FIRE{\\c&H00FFFFFF&} TRUCK!
Dialogue: 1,0:00:04.80,0:00:05.50,Subtitle,,0,0,0,,FIRE {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}TRUCK!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:05.50,0:00:06.40,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}WEE-WOO,{\\c&H00FFFFFF&} WEE-WOO!
Dialogue: 1,0:00:06.40,0:00:07.50,Subtitle,,0,0,0,,WEE-WOO, {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}WEE-WOO!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:08.00,0:00:08.40,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}HERE{\\c&H00FFFFFF&} COMES THE
Dialogue: 1,0:00:08.40,0:00:08.80,Subtitle,,0,0,0,,HERE {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}COMES{\\c&H00FFFFFF&} THE
Dialogue: 1,0:00:08.80,0:00:09.20,Subtitle,,0,0,0,,HERE COMES {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}THE{\\c&H00FFFFFF&}
Dialogue: 1,0:00:09.20,0:00:09.80,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}POLICE{\\c&H00FFFFFF&} CAR!
Dialogue: 1,0:00:09.80,0:00:10.50,Subtitle,,0,0,0,,POLICE {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}CAR!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:10.50,0:00:11.20,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}BEEP,{\\c&H00FFFFFF&} BEEP!
Dialogue: 1,0:00:11.20,0:00:12.40,Subtitle,,0,0,0,,BEEP, {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}BEEP!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:13.50,0:00:14.20,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}CHOO-CHOO{\\c&H00FFFFFF&} GOES
Dialogue: 1,0:00:14.20,0:00:14.60,Subtitle,,0,0,0,,CHOO-CHOO {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}GOES{\\c&H00FFFFFF&}
Dialogue: 1,0:00:14.60,0:00:14.90,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}THE{\\c&H00FFFFFF&} STEAM TRAIN!
Dialogue: 1,0:00:14.90,0:00:15.40,Subtitle,,0,0,0,,THE {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}STEAM{\\c&H00FFFFFF&} TRAIN!
Dialogue: 1,0:00:15.40,0:00:16.00,Subtitle,,0,0,0,,THE STEAM {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}TRAIN!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:16.00,0:00:16.70,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}CHUGGA CHUGGA{\\c&H00FFFFFF&} CHOO-CHOO!
Dialogue: 1,0:00:16.70,0:00:17.50,Subtitle,,0,0,0,,CHUGGA CHUGGA {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}CHOO-CHOO!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:18.80,0:00:19.40,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}FLY{\\c&H00FFFFFF&} HIGH
Dialogue: 1,0:00:19.40,0:00:20.00,Subtitle,,0,0,0,,FLY {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}HIGH{\\c&H00FFFFFF&}
Dialogue: 1,0:00:20.00,0:00:21.50,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}AIRPLANE!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:21.50,0:00:22.50,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}SING WITH{\\c&H00FFFFFF&} TINY TUNES!
Dialogue: 1,0:00:22.50,0:00:23.20,Subtitle,,0,0,0,,SING WITH {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}TINY{\\c&H00FFFFFF&} TUNES!
Dialogue: 1,0:00:23.20,0:00:24.50,Subtitle,,0,0,0,,SING WITH TINY {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}TUNES!{\\c&H00FFFFFF&}
"""

with open(TEMP_DIR / "vehicles_safe_zone_subtitles.ass", "w", encoding="utf-8") as f:
    f.write(veh_ass)

# 2. FRUITS ASS
fruit_ass = """[Script Info]
Title: Fruits Safe Zone Master - Dynamic Karaoke
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TopHook,Poppins,66,&H00FFFFFF,&H00000000,&H00000000,&H90000000,-1,0,0,0,100,100,2,0,1,5,3,8,60,60,160,1
Style: Subtitle,Poppins,60,&H00FFFFFF,&H00000000,&H00000000,&H90000000,-1,0,0,0,100,100,1,0,1,5,3,2,60,60,360,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 1,0:00:00.00,0:00:24.50,TopHook,,0,0,0,,{\\t(0,250,\\fscx106\\fscy106)\\t(250,400,\\fscx100\\fscy100)}LEARN FRUIT NAMES!
Dialogue: 1,0:00:00.40,0:00:00.90,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}WELCOME{\\c&H00FFFFFF&} TO
Dialogue: 1,0:00:00.90,0:00:01.30,Subtitle,,0,0,0,,WELCOME {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}TO{\\c&H00FFFFFF&}
Dialogue: 1,0:00:01.30,0:00:02.00,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}TINY{\\c&H00FFFFFF&} TUNES!
Dialogue: 1,0:00:02.00,0:00:02.80,Subtitle,,0,0,0,,TINY {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}TUNES!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:03.00,0:00:03.50,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}LOOK{\\c&H00FFFFFF&} AT THE
Dialogue: 1,0:00:03.50,0:00:04.20,Subtitle,,0,0,0,,LOOK AT {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}THE{\\c&H00FFFFFF&}
Dialogue: 1,0:00:04.20,0:00:05.50,Subtitle,,0,0,0,,SWEET {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}BANANA!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:05.50,0:00:06.50,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}SWEET{\\c&H00FFFFFF&} AND YELLOW!
Dialogue: 1,0:00:06.50,0:00:07.50,Subtitle,,0,0,0,,SWEET AND {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}YELLOW!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:08.00,0:00:08.80,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}JUICY{\\c&H00FFFFFF&} ROUND
Dialogue: 1,0:00:08.80,0:00:09.50,Subtitle,,0,0,0,,JUICY {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}ROUND{\\c&H00FFFFFF&}
Dialogue: 1,0:00:09.50,0:00:10.50,Subtitle,,0,0,0,,YUMMY {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}ORANGE!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:10.50,0:00:12.00,Subtitle,,0,0,0,,SO {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}YUMMY!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:13.50,0:00:14.20,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}SWEET{\\c&H00FFFFFF&} RED
Dialogue: 1,0:00:14.20,0:00:15.00,Subtitle,,0,0,0,,SWEET {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}RED{\\c&H00FFFFFF&}
Dialogue: 1,0:00:15.00,0:00:16.20,Subtitle,,0,0,0,,ROSY {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}STRAWBERRY!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:16.20,0:00:17.50,Subtitle,,0,0,0,,ROSY AND {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}SWEET!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:18.80,0:00:19.50,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}BIG{\\c&H00FFFFFF&} SLICE OF
Dialogue: 1,0:00:19.50,0:00:20.20,Subtitle,,0,0,0,,BIG {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}SLICE OF{\\c&H00FFFFFF&}
Dialogue: 1,0:00:20.20,0:00:21.50,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}WATERMELON!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:21.50,0:00:22.50,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}SING WITH{\\c&H00FFFFFF&} TINY TUNES!
Dialogue: 1,0:00:22.50,0:00:23.20,Subtitle,,0,0,0,,SING WITH {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}TINY{\\c&H00FFFFFF&} TUNES!
Dialogue: 1,0:00:23.20,0:00:24.50,Subtitle,,0,0,0,,SING WITH TINY {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}TUNES!{\\c&H00FFFFFF&}
"""

with open(TEMP_DIR / "fruits_safe_zone_subtitles.ass", "w", encoding="utf-8") as f:
    f.write(fruit_ass)

# 3. NUMBERS ASS
num_ass = """[Script Info]
Title: Numbers Safe Zone Master - Dynamic Karaoke
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TopHook,Poppins,66,&H00FFFFFF,&H00000000,&H00000000,&H90000000,-1,0,0,0,100,100,2,0,1,5,3,8,60,60,160,1
Style: Subtitle,Poppins,60,&H00FFFFFF,&H00000000,&H00000000,&H90000000,-1,0,0,0,100,100,1,0,1,5,3,2,60,60,360,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 1,0:00:00.00,0:00:24.50,TopHook,,0,0,0,,{\\t(0,250,\\fscx106\\fscy106)\\t(250,400,\\fscx100\\fscy100)}LET'S COUNT NUMBERS!
Dialogue: 1,0:00:00.40,0:00:01.20,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}LET'S{\\c&H00FFFFFF&} COUNT
Dialogue: 1,0:00:01.20,0:00:01.80,Subtitle,,0,0,0,,LET'S {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}COUNT{\\c&H00FFFFFF&}
Dialogue: 1,0:00:01.80,0:00:02.80,Subtitle,,0,0,0,,COUNT {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}TOGETHER!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:03.00,0:00:03.60,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}NUMBER{\\c&H00FFFFFF&} ONE!
Dialogue: 1,0:00:03.60,0:00:04.50,Subtitle,,0,0,0,,NUMBER {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}ONE!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:04.50,0:00:05.50,Subtitle,,0,0,0,,ONE LITTLE {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}BABY DINO!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:08.00,0:00:08.60,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}NUMBER{\\c&H00FFFFFF&} TWO!
Dialogue: 1,0:00:08.60,0:00:09.50,Subtitle,,0,0,0,,NUMBER {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}TWO!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:09.50,0:00:11.50,Subtitle,,0,0,0,,TWO BOUNCING {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}BUNNIES!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:13.50,0:00:14.20,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}NUMBER{\\c&H00FFFFFF&} THREE!
Dialogue: 1,0:00:14.20,0:00:15.00,Subtitle,,0,0,0,,NUMBER {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}THREE!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:15.00,0:00:17.50,Subtitle,,0,0,0,,THREE SHINY {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}STAR BALLOONS!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:18.80,0:00:19.50,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}FOUR{\\c&H00FFFFFF&} AND FIVE!
Dialogue: 1,0:00:19.50,0:00:20.50,Subtitle,,0,0,0,,FOUR AND {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}FIVE!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:20.50,0:00:21.80,Subtitle,,0,0,0,,GREAT {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}JOB!{\\c&H00FFFFFF&}
Dialogue: 1,0:00:21.80,0:00:22.80,Subtitle,,0,0,0,,{\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}SING WITH{\\c&H00FFFFFF&} TINY TUNES!
Dialogue: 1,0:00:22.80,0:00:23.50,Subtitle,,0,0,0,,SING WITH {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}TINY{\\c&H00FFFFFF&} TUNES!
Dialogue: 1,0:00:23.50,0:00:24.50,Subtitle,,0,0,0,,SING WITH TINY {\\c&H0000D3FF&\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}TUNES!{\\c&H00FFFFFF&}
"""

with open(TEMP_DIR / "numbers_safe_zone_subtitles.ass", "w", encoding="utf-8") as f:
    f.write(num_ass)

print("All 3 ASS files updated successfully!")
