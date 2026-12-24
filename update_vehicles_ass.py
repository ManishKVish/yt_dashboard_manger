import os
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
TEMP_DIR = BASE_DIR / "temp"

ass_content = """[Script Info]
Title: Vehicles Safe Zone Master - Dynamic Color & Lower Subtitles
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

out_ass = TEMP_DIR / "vehicles_safe_zone_subtitles.ass"
with open(out_ass, "w", encoding="utf-8") as f:
    f.write(ass_content)

print(f"Updated {out_ass.name} with dynamic color karaoke subtitles!")
