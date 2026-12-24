import os
import sys
import json
import time
import asyncio
import subprocess
from pathlib import Path
import edge_tts

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
TEMP_DIR = BASE_DIR / "temp"
OUTPUT_DIR = BASE_DIR / "output"
BRAIN_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\brain\50d61d0d-c48e-4800-949e-0953ce63aceb")
SCRATCH_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch")

TEMP_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

from motion_engine import ParallaxMotionEngine

CATEGORY_IMAGE_MAP = {
    "Classic Nursery Rhymes": [
        str(BRAIN_DIR / "scene1_monkeys_jumping_bed_1795076114497.jpg"),
        str(BRAIN_DIR / "scene2_monkey_falling_bump_1795076134094.jpg"),
        str(BRAIN_DIR / "scene3_mama_monkey_telephone_1795076155214.jpg"),
        str(BRAIN_DIR / "scene4_doctor_owl_clinic_1795076173528.jpg")
    ],
    "Numbers & Counting": [
        str(BRAIN_DIR / "scene_1_numbers_123_1795078767302.jpg"),
        str(BRAIN_DIR / "scene_2_numbers_456_1795078785001.jpg"),
        str(BRAIN_DIR / "scene_3_numbers_789_1795078800922.jpg"),
        str(BRAIN_DIR / "scene_4_number_10_finale_1795078818637.jpg")
    ],
    "ABCs & Phonics": [
        str(BRAIN_DIR / "abc_scene_1_abcd_1795082076636.jpg"),
        str(BRAIN_DIR / "abc_scene_2_efgh_1795082095310.jpg"),
        str(BRAIN_DIR / "numbers_clean_06s.jpg"),
        str(BRAIN_DIR / "numbers_clean_20s.jpg")
    ],
    "Dinosaurs & Animals": [
        str(BRAIN_DIR / "twinkle_scene1_dino_window_1795082073497.jpg"),
        str(BRAIN_DIR / "twinkle_scene2_golden_star_1795082091553.jpg"),
        str(BRAIN_DIR / "twinkle_scene3_sleeping_animals_moon_1795082108849.jpg"),
        str(BRAIN_DIR / "twinkle_scene1_dino_window_1795082073497.jpg")
    ],
    "Vehicles & Construction": [
        str(BRAIN_DIR / "twinkle_scene1_dino_window_1795082073497.jpg"),
        str(BRAIN_DIR / "scene_1_numbers_123_1795078767302.jpg"),
        str(BRAIN_DIR / "scene_3_numbers_789_1795078800922.jpg"),
        str(BRAIN_DIR / "scene_4_number_10_finale_1795078818637.jpg")
    ],
    "Toddler Routines & Healthy Habits": [
        str(BRAIN_DIR / "twinkle_scene3_sleeping_animals_moon_1795082108849.jpg"),
        str(BRAIN_DIR / "scene3_mama_monkey_telephone_1795076155214.jpg"),
        str(BRAIN_DIR / "twinkle_scene1_dino_window_1795082073497.jpg"),
        str(BRAIN_DIR / "scene4_doctor_owl_clinic_1795076173528.jpg")
    ],
    "Movement, Dance & Brain Games": [
        str(BRAIN_DIR / "scene1_monkeys_jumping_bed_1795076114497.jpg"),
        str(BRAIN_DIR / "scene_2_numbers_456_1795078785001.jpg"),
        str(BRAIN_DIR / "scene2_monkey_falling_bump_1795076134094.jpg"),
        str(BRAIN_DIR / "scene_4_number_10_finale_1795078818637.jpg")
    ]
}

def get_script_for_topic(clean_topic: str, category: str, hook: str) -> str:
    """Generate dynamic cheerful child spoken script for any kids topic."""
    # Custom templates tailored to category and topic
    lines = [
        f"Hi little friends! Welcome to Tiny Tunes World!",
        f"{hook}",
        f"Let's sing and dance together for {clean_topic}!",
        f"Clap your hands! One, two, three! Yay!",
        f"You did an amazing job today!",
        f"Subscribe to Tiny Tunes World for more fun songs!"
    ]
    return " ".join(lines)

async def synthesize_child_vocal(script: str, out_wav: Path):
    temp_mp3 = out_wav.with_suffix(".mp3")
    comm = edge_tts.Communicate(script, voice="en-US-AnaNeural", rate="+6%", pitch="+4Hz")
    await comm.save(str(temp_mp3))
    # Convert to standard WAV
    subprocess.run([
        "ffmpeg", "-y", "-i", str(temp_mp3),
        "-ar", "44100", "-ac", "2", str(out_wav)
    ], capture_output=True, check=True)
    if temp_mp3.exists():
        temp_mp3.unlink()

def mix_audio(vocal_wav: Path, out_aac: Path, duration: float = 25.0):
    bg_music = SCRATCH_DIR / "numbers_music.wav"
    if not bg_music.exists():
        bg_music = SCRATCH_DIR / "twinkle_music.wav"
        
    cmd = [
        "ffmpeg", "-y",
        "-i", str(vocal_wav),
        "-stream_loop", "-1", "-i", str(bg_music),
        "-filter_complex",
        "[0:a]volume=1.3[v];[1:a]volume=0.25[m];[v][m]amix=inputs=2:duration=first[a]",
        "-map", "[a]",
        "-c:a", "aac", "-b:a", "192k",
        str(out_aac)
    ]
    subprocess.run(cmd, capture_output=True, check=True)

def generate_topic_subtitles(clean_topic: str, duration: float, out_ass: Path):
    ass_content = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Header,Arial Black,44,&H00FFFFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,2,0,1,6,3,8,40,40,210,1
Style: Lyric,Arial Black,50,&H0000FFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,5,2,2,60,60,420,1
Style: Footer,Arial Black,34,&H0033FF33,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,4,2,2,40,40,160,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 1,0:00:00.00,0:00:30.00,Header,,0,0,0,,TINY TUNES WORLD
Dialogue: 1,0:00:00.00,0:00:05.00,Lyric,,0,0,0,,WELCOME TO TINY TUNES WORLD!
Dialogue: 1,0:00:05.00,0:00:10.00,Lyric,,0,0,0,,LET'S SING AND DANCE TOGETHER!
Dialogue: 1,0:00:10.00,0:00:16.00,Lyric,,0,0,0,,{clean_topic.upper()}!
Dialogue: 1,0:00:16.00,0:00:22.00,Lyric,,0,0,0,,CLAP YOUR HANDS! ONE, TWO, THREE!
Dialogue: 1,0:00:22.00,0:00:30.00,Lyric,,0,0,0,,YOU DID AN AMAZING JOB!
Dialogue: 1,0:00:00.00,0:00:30.00,Footer,,0,0,0,,SUBSCRIBE TO @TINYTUNESWORLD
"""
    with open(out_ass, "w", encoding="utf-8") as f:
        f.write(ass_content)

def produce_video_for_topic(topic: dict) -> str:
    tid = topic["id"]
    clean_topic = topic["clean_topic"]
    category = topic.get("category", "Classic Nursery Rhymes")
    hook = topic.get("hook", "Let's sing along!")
    
    print(f"[*] Producing dynamic Short for #{tid}: '{clean_topic}' ({category})...")
    
    script = get_script_for_topic(clean_topic, category, hook)
    vocal_wav = TEMP_DIR / f"vocal_topic_{tid}.wav"
    audio_aac = TEMP_DIR / f"audio_topic_{tid}.aac"
    ass_path = TEMP_DIR / f"sub_topic_{tid}.ass"
    out_video = OUTPUT_DIR / f"tinytunes_{tid}_{int(time.time())}.mp4"
    
    # 1. Synthesize child vocals
    asyncio.run(synthesize_child_vocal(script, vocal_wav))
    
    # 2. Mix with music
    mix_audio(vocal_wav, audio_aac)
    
    # 3. Subtitles
    generate_topic_subtitles(clean_topic, 25.0, ass_path)
    
    # 4. Images & Storyboard
    imgs = CATEGORY_IMAGE_MAP.get(category, CATEGORY_IMAGE_MAP["Classic Nursery Rhymes"])
    # Verify image paths exist
    valid_imgs = [p for p in imgs if Path(p).exists()]
    if not valid_imgs:
        valid_imgs = [str(BASE_DIR / "assets" / "logo.jpg")]
        
    dur = 24.0 / len(valid_imgs)
    effects = ["bounce_dance", "cinematic_zoom", "beat_pulse", "parallax_dolly"]
    storyboard = []
    for i, img in enumerate(valid_imgs):
        storyboard.append({
            "image": img,
            "duration": dur,
            "effect": effects[i % len(effects)]
        })
        
    # 5. Render
    engine = ParallaxMotionEngine(width=1080, height=1920, fps=30)
    logo_path = BASE_DIR / "assets" / "logo.jpg"
    final_video = engine.render_storyboard_to_video(
        storyboard=storyboard,
        audio_path=str(audio_aac),
        output_path=str(out_video),
        subtitles_ass_path=str(ass_path),
        logo_path=str(logo_path) if logo_path.exists() else None,
        custom_bpm=120.0,
        mode="2.5d"
    )
    print(f"[+] Successfully generated video: {final_video}")
    return final_video

if __name__ == "__main__":
    test_topic = {
        "id": 1,
        "clean_topic": "Wheels on the Bus Go Round and Round",
        "category": "Classic Nursery Rhymes",
        "hook": "Can you sing along to Wheels? Let's go!"
    }
    vid = produce_video_for_topic(test_topic)
    print("Test video generated successfully:", vid)
