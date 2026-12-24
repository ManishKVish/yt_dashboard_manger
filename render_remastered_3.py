import os
import sys
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))

from motion_engine import ParallaxMotionEngine

SCRATCH = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch")
BRAIN = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\brain\50d61d0d-c48e-4800-949e-0953ce63aceb")
TEMP = BASE_DIR / "temp"
OUTPUT = BASE_DIR / "output"
THUMBNAILS = OUTPUT / "thumbnails"

logo_path = BASE_DIR / "assets" / "logo.jpg"
engine = ParallaxMotionEngine(width=1080, height=1920, fps=30)

VIDEOS = [
    {
        "id": 5,
        "key": "baa",
        "title": "Baa Baa Black Sheep Have You Any Wool! 🎶🐑 #TinyTunesWorld",
        "audio": TEMP / "baa_final_audio.aac",
        "output": OUTPUT / "tinytunes_5_baa_black_sheep_remastered.mp4",
        "thumb": THUMBNAILS / "thumbnail_topic_5.jpg",
        "storyboard": [
            {"image": str(SCRATCH / "test_sheep.jpg"), "duration": 6.0, "effect": "bounce_dance"},
            {"image": str(SCRATCH / "test_sheep_2.jpg"), "duration": 6.0, "effect": "cinematic_zoom"},
            {"image": str(SCRATCH / "test_sheep.jpg"), "duration": 6.0, "effect": "parallax_dolly"},
            {"image": str(SCRATCH / "test_sheep_2.jpg"), "duration": 6.5, "effect": "beat_pulse"}
        ],
        "ass": """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Header,Arial Black,44,&H00FFFFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,2,0,1,6,3,8,40,40,210,1
Style: Lyric,Arial Black,48,&H0000FFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,6,2,2,60,60,420,1
Style: Footer,Arial Black,34,&H0033FF33,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,4,2,2,40,40,160,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 1,0:00:00.00,0:00:24.50,Header,,0,0,0,,TINY TUNES WORLD
Dialogue: 1,0:00:00.00,0:00:24.50,Footer,,0,0,0,,SUBSCRIBE TO @TINYTUNESWORLD
Dialogue: 1,0:00:00.00,0:00:04.00,Lyric,,0,0,0,,BAA, BAA, BLACK SHEEP!
Dialogue: 1,0:00:04.00,0:00:08.00,Lyric,,0,0,0,,HAVE YOU ANY WOOL?
Dialogue: 1,0:00:08.00,0:00:11.00,Lyric,,0,0,0,,YES SIR, YES SIR, THREE BAGS FULL!
Dialogue: 1,0:00:11.00,0:00:15.00,Lyric,,0,0,0,,ONE FOR THE MASTER, ONE FOR THE DAME!
Dialogue: 1,0:00:15.00,0:00:21.00,Lyric,,0,0,0,,AND ONE FOR THE LITTLE BOY WHO LIVES DOWN THE LANE!
Dialogue: 1,0:00:21.00,0:00:24.50,Lyric,,0,0,0,,SING ALONG WITH TINY TUNES WORLD!
"""
    },
    {
        "id": 4,
        "key": "macdonald",
        "title": "Old MacDonald Had a Farm E-I-E-I-O! 🎶🚜 #TinyTunesWorld",
        "audio": TEMP / "macdonald_final_audio.aac",
        "output": OUTPUT / "tinytunes_4_old_macdonald_remastered.mp4",
        "thumb": THUMBNAILS / "thumbnail_topic_4.jpg",
        "storyboard": [
            {"image": str(SCRATCH / "test_farm.jpg"), "duration": 6.0, "effect": "bounce_dance"},
            {"image": str(SCRATCH / "test_farm_2.jpg"), "duration": 6.0, "effect": "cinematic_zoom"},
            {"image": str(SCRATCH / "test_farm.jpg"), "duration": 6.0, "effect": "parallax_dolly"},
            {"image": str(SCRATCH / "test_farm_2.jpg"), "duration": 6.5, "effect": "beat_pulse"}
        ],
        "ass": """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Header,Arial Black,44,&H00FFFFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,2,0,1,6,3,8,40,40,210,1
Style: Lyric,Arial Black,48,&H0000FFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,6,2,2,60,60,420,1
Style: Footer,Arial Black,34,&H0033FF33,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,4,2,2,40,40,160,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 1,0:00:00.00,0:00:24.50,Header,,0,0,0,,TINY TUNES WORLD
Dialogue: 1,0:00:00.00,0:00:24.50,Footer,,0,0,0,,SUBSCRIBE TO @TINYTUNESWORLD
Dialogue: 1,0:00:00.00,0:00:05.00,Lyric,,0,0,0,,WELCOME TO TINY TUNES WORLD!
Dialogue: 1,0:00:05.00,0:00:10.00,Lyric,,0,0,0,,OLD MACDONALD HAD A FARM! E-I-E-I-O!
Dialogue: 1,0:00:10.00,0:00:15.00,Lyric,,0,0,0,,AND ON THAT FARM HE HAD SOME COWS! E-I-E-I-O!
Dialogue: 1,0:00:15.00,0:00:17.00,Lyric,,0,0,0,,WITH A MOO-MOO HERE & A MOO-MOO THERE!
Dialogue: 1,0:00:17.00,0:00:20.00,Lyric,,0,0,0,,HERE A MOO, THERE A MOO, EVERYWHERE A MOO-MOO!
Dialogue: 1,0:00:20.00,0:00:24.50,Lyric,,0,0,0,,OLD MACDONALD HAD A FARM! E-I-E-I-O!
"""
    },
    {
        "id": 3,
        "key": "twinkle",
        "title": "Twinkle Twinkle Little Star Bedtime Lullaby! 🎶⭐ #TinyTunesWorld",
        "audio": TEMP / "twinkle_final_audio.aac",
        "output": OUTPUT / "tinytunes_3_twinkle_remastered.mp4",
        "thumb": THUMBNAILS / "thumbnail_topic_3.jpg",
        "storyboard": [
            {"image": str(BRAIN / "twinkle_scene1_dino_window_1795082073497.jpg"), "duration": 6.0, "effect": "gentle_float"},
            {"image": str(BRAIN / "twinkle_scene2_golden_star_1795082091553.jpg"), "duration": 6.0, "effect": "cinematic_zoom"},
            {"image": str(BRAIN / "twinkle_scene3_sleeping_animals_moon_1795082108849.jpg"), "duration": 6.0, "effect": "parallax_dolly"},
            {"image": str(BRAIN / "twinkle_scene2_golden_star_1795082091553.jpg"), "duration": 6.5, "effect": "gentle_float"}
        ],
        "ass": """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Header,Arial Black,44,&H00FFFFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,2,0,1,6,3,8,40,40,210,1
Style: Lyric,Arial Black,48,&H0000FFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,6,2,2,60,60,420,1
Style: Footer,Arial Black,34,&H0033FF33,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,4,2,2,40,40,160,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 1,0:00:00.00,0:00:24.50,Header,,0,0,0,,TINY TUNES WORLD
Dialogue: 1,0:00:00.00,0:00:24.50,Footer,,0,0,0,,SUBSCRIBE TO @TINYTUNESWORLD
Dialogue: 1,0:00:00.00,0:00:06.00,Lyric,,0,0,0,,WELCOME TO TINY TUNES WORLD!
Dialogue: 1,0:00:06.00,0:00:10.00,Lyric,,0,0,0,,TWINKLE, TWINKLE, LITTLE STAR!
Dialogue: 1,0:00:10.00,0:00:15.00,Lyric,,0,0,0,,HOW I WONDER WHAT YOU ARE!
Dialogue: 1,0:00:15.00,0:00:20.00,Lyric,,0,0,0,,UP ABOVE THE WORLD SO HIGH!
Dialogue: 1,0:00:20.00,0:00:24.50,Lyric,,0,0,0,,LIKE A DIAMOND IN THE SKY!
"""
    }
]

print("=== STARTING REMASTERED 3 VIDEO GENERATION ===")
for v in VIDEOS:
    print(f"\n🎬 Rendering: {v['title']}")
    ass_file = TEMP / f"sub_{v['key']}.ass"
    with open(ass_file, "w", encoding="utf-8") as f:
        f.write(v["ass"])
    
    out_path = engine.render_storyboard_to_video(
        storyboard=v["storyboard"],
        audio_path=str(v["audio"]),
        output_path=str(v["output"]),
        subtitles_ass_path=str(ass_file),
        logo_path=str(logo_path) if logo_path.exists() else None,
        mode="2.5d"
    )
    print(f"✅ Video ready: {out_path} ({os.path.getsize(out_path) / (1024*1024):.2f} MB)")

    # Extract custom 1080x1920 thumbnail at 4.0s
    import subprocess
    cmd = [
        "ffmpeg", "-y", "-ss", "00:00:04.00",
        "-i", str(v["output"]),
        "-vframes", "1", "-q:v", "2",
        str(v["thumb"])
    ]
    subprocess.run(cmd, capture_output=True)
    print(f"🖼️ Thumbnail extracted: {v['thumb']}")

print("\n🎉 ALL 3 REMASTERED VIDEOS RENDERED SUCCESSFULLY!")
