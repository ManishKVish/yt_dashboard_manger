import os
import sys
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))

from motion_engine import ParallaxMotionEngine

IMG_DIR = BASE_DIR / "cache" / "topic_images"
TEMP_DIR = BASE_DIR / "temp"
OUTPUT_DIR = BASE_DIR / "output"

audio_path = TEMP_DIR / "humpty_final_sung_audio.aac"
ass_path = TEMP_DIR / "humpty_sung_subtitles.ass"
out_video = OUTPUT_DIR / "tinytunes_6_humpty_dumpty_sung.mp4"

ass_content = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Header,Arial Black,44,&H00FFFFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,2,0,1,6,3,8,40,40,210,1
Style: Lyric,Arial Black,50,&H0000FFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,6,2,2,60,60,420,1
Style: Footer,Arial Black,34,&H0033FF33,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,4,2,2,40,40,160,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 1,0:00:00.00,0:00:24.50,Header,,0,0,0,,TINY TUNES WORLD
Dialogue: 1,0:00:00.00,0:00:24.50,Footer,,0,0,0,,SUBSCRIBE TO @TINYTUNESWORLD
Dialogue: 1,0:00:00.00,0:00:03.00,Lyric,,0,0,0,,WELCOME TO TINY TUNES WORLD!
Dialogue: 1,0:00:03.00,0:00:05.50,Lyric,,0,0,0,,HUMPTY DUMPTY SAT ON A WALL
Dialogue: 1,0:00:05.50,0:00:07.50,Lyric,,0,0,0,,HUMPTY DUMPTY HAD A GREAT FALL!
Dialogue: 1,0:00:07.50,0:00:13.00,Lyric,,0,0,0,,ALL THE KING'S HORSES & ALL THE KING'S MEN
Dialogue: 1,0:00:13.00,0:00:15.50,Lyric,,0,0,0,,COULDN'T PUT HUMPTY TOGETHER AGAIN!
Dialogue: 1,0:00:15.50,0:00:17.50,Lyric,,0,0,0,,HUMPTY DUMPTY SAT ON A WALL
Dialogue: 1,0:00:17.50,0:00:19.50,Lyric,,0,0,0,,HUMPTY DUMPTY HAD A GREAT FALL!
Dialogue: 1,0:00:19.50,0:00:24.50,Lyric,,0,0,0,,SING ALONG WITH TINY TUNES WORLD!
"""

with open(ass_path, "w", encoding="utf-8") as f:
    f.write(ass_content)

storyboard = [
    {"image": str(IMG_DIR / "humpty_scene1.jpg"), "duration": 5.5, "effect": "bounce_dance"},
    {"image": str(IMG_DIR / "humpty_scene2.jpg"), "duration": 5.0, "effect": "cinematic_zoom"},
    {"image": str(IMG_DIR / "humpty_scene3.jpg"), "duration": 6.5, "effect": "parallax_dolly"},
    {"image": str(IMG_DIR / "humpty_scene4.jpg"), "duration": 7.5, "effect": "beat_pulse"}
]

engine = ParallaxMotionEngine(width=1080, height=1920, fps=30)
logo_path = BASE_DIR / "assets" / "logo.jpg"

print("Starting rendering...")
final_vid = engine.render_storyboard_to_video(
    storyboard=storyboard,
    audio_path=str(audio_path),
    output_path=str(out_video),
    subtitles_ass_path=str(ass_path),
    logo_path=str(logo_path) if logo_path.exists() else None,
    mode="2.5d"
)
print("Done rendering! Path:", final_vid, "Size:", os.path.getsize(final_vid))
