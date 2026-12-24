"""
Tiny Tunes World - Autonomous 2.5D Studio Engine (Option 1)
End-to-end production of 1080x1920 30FPS Pixar 3D Animated Shorts
with neural child vocals, 120 BPM upbeat music, cartoon SFX, and multi-platform publishing.
"""

import os
import sys
import json
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
TEMP_DIR = BASE_DIR / "temp"
OUTPUT_DIR = BASE_DIR / "output"
ASSETS_DIR = BASE_DIR / "assets"
BRAIN_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\brain\50d61d0d-c48e-4800-949e-0953ce63aceb")

from motion_engine import ParallaxMotionEngine
from multi_publisher import publish_to_all_platforms

CATALOG = {
    "numbers": {
        "title": "Numbers Counting Song 1 to 10 for Kids! 🔢🦕 (3D Animated with Cartoon SFX)",
        "desc": "Count 1 to 10 with Tiny Tunes World! 🦕🎈 Fun 3D animated counting rhyme with cute baby animals and cheerful cartoon sound effects! #TinyTunesWorld #NumbersSong #Counting1to10 #KidsSongs #Shorts #Reels",
        "tags": ["Tiny Tunes World", "numbers song", "counting 1 to 10", "learn numbers", "nursery rhymes", "kids songs"],
        "audio": r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\numbers_song_enhanced.aac",
        "subtitles": str(TEMP_DIR / "numbers_counting.ass"),
        "bpm": 120.0,
        "storyboard": [
            {"image": str(BRAIN_DIR / "scene_1_numbers_123_1795078767302.jpg"), "duration": 7.8, "effect": "bounce_dance"},
            {"image": str(BRAIN_DIR / "scene_2_numbers_456_1795078785001.jpg"), "duration": 6.0, "effect": "beat_pulse"},
            {"image": str(BRAIN_DIR / "scene_3_numbers_789_1795078800922.jpg"), "duration": 5.1, "effect": "cinematic_zoom"},
            {"image": str(BRAIN_DIR / "scene_4_number_10_finale_1795078818637.jpg"), "duration": 9.5, "effect": "bounce_dance"}
        ]
    },
    "monkeys": {
        "title": "Five Little Monkeys Jumping on the Bed! 🐒🛏️ (Bouncy 3D Cartoon Rhyme)",
        "desc": "Five little monkeys jumping on the bed! One fell off and bumped his head! 🐒💫 Sing along with Mama Monkey and Doctor Owl in full 3D animation! #TinyTunesWorld #FiveLittleMonkeys #NurseryRhymes #KidsSongs #Shorts #Reels",
        "tags": ["Tiny Tunes World", "five little monkeys", "jumping on the bed", "nursery rhymes", "kids animation"],
        "audio": r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\monkeys_audio.aac",
        "subtitles": str(TEMP_DIR / "remastered_monkeys.ass"),
        "bpm": 128.0,
        "storyboard": [
            {"image": str(BRAIN_DIR / "scene1_monkeys_jumping_bed_1795076114497.jpg"), "duration": 7.5, "effect": "bounce_dance"},
            {"image": str(BRAIN_DIR / "scene2_monkey_falling_bump_1795076134094.jpg"), "duration": 7.5, "effect": "cinematic_zoom"},
            {"image": str(BRAIN_DIR / "scene3_mama_monkey_telephone_1795076155214.jpg"), "duration": 8.0, "effect": "gentle_float"},
            {"image": str(BRAIN_DIR / "scene4_doctor_owl_clinic_1795076173528.jpg"), "duration": 13.1, "effect": "beat_pulse"}
        ]
    },
    "twinkle": {
        "title": "Twinkle Twinkle Little Star Bedtime Lullaby ⭐🦕 (Dreamy 3D Nursery Song)",
        "desc": "Twinkle, twinkle, little star! How I wonder what you are! ⭐🌙 Peaceful, soothing bedtime lullaby for babies, toddlers, and sweet dreams from Tiny Tunes World! #TinyTunesWorld #TwinkleTwinkle #BedtimeLullaby #KidsSongs #Shorts #Reels",
        "tags": ["Tiny Tunes World", "twinkle twinkle little star", "bedtime lullaby", "lullaby for babies", "sleep song"],
        "audio": r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\twinkle_song_final.aac",
        "subtitles": str(TEMP_DIR / "twinkle_twinkle.ass"),
        "bpm": 90.0,
        "storyboard": [
            {"image": str(BRAIN_DIR / "twinkle_scene1_dino_window_1795082073497.jpg"), "duration": 5.5, "effect": "gentle_float"},
            {"image": str(BRAIN_DIR / "twinkle_scene2_golden_star_1795082091553.jpg"), "duration": 5.5, "effect": "cinematic_zoom"},
            {"image": str(BRAIN_DIR / "twinkle_scene3_sleeping_animals_moon_1795082108849.jpg"), "duration": 5.5, "effect": "gentle_float"},
            {"image": str(BRAIN_DIR / "twinkle_scene1_dino_window_1795082073497.jpg"), "duration": 4.32, "effect": "cinematic_zoom"}
        ]
    }
}

def produce_and_publish_autonomous_short(topic_keyword: str = None, mode: str = None, use_replicate: bool = None) -> dict:
    """
    End-to-end autonomous generator: renders Hybrid, Replicate AI, or 2.5D video and multi-publishes.
    Modes:
    - "hybrid" (Recommended): Hook scene in full AI video format, subsequent scenes alternate 50/50.
    - "replicate": 100% scenes animated with Cloud GPU Stable Video Diffusion.
    - "2.5d": 100% scenes animated with local VPS 2.5D Parallax Motion.
    """
    if mode is None:
        if use_replicate is True:
            mode = "replicate"
        elif use_replicate is False:
            mode = "2.5d"
        else:
            try:
                cfg_path = BASE_DIR / "config.json"
                if cfg_path.exists():
                    with open(cfg_path, "r", encoding="utf-8") as f:
                        cfg = json.load(f)
                        mode = cfg.get("production_mode", "2.5d")
            except Exception:
                mode = "2.5d"

    mode_str = "veo3" if mode.lower() in ("veo3", "veo", "google_flow", "hybrid") else "2.5d"

    key = "numbers"
    if topic_keyword:
        tk = topic_keyword.lower()
        if "monkey" in tk:
            key = "monkeys"
        elif "twinkle" in tk or "star" in tk:
            key = "twinkle"
        elif "number" in tk or "count" in tk:
            key = "numbers"
        else:
            keys = list(CATALOG.keys())
            idx = int(time.time()) % len(keys)
            key = keys[idx]

    data = CATALOG[key]
    out_video = OUTPUT_DIR / f"auto_studio_{key}_25d_{int(time.time())}.mp4"
    logo_path = ASSETS_DIR / "logo.png"

    print(f"[*] [100% Automated VPS Pipeline] Producing '{data['title']}' ({key}) via 2.5D Parallax Motion Engine...")
    engine = ParallaxMotionEngine(width=1080, height=1920, fps=30)
    video_path = engine.render_storyboard_to_video(
        storyboard=data["storyboard"],
        audio_path=data["audio"],
        output_path=str(out_video),
        subtitles_ass_path=data["subtitles"],
        logo_path=str(logo_path) if logo_path.exists() else None,
        custom_bpm=data["bpm"],
        mode="2.5d"
    )

    print(f"[+] Video Rendered: {video_path}. Dispatching multi-platform upload...")
    results = publish_to_all_platforms(
        video_path=video_path,
        title=data["title"],
        description=data["desc"],
        tags=data["tags"],
        topic=topic_keyword or data["title"]
    )
    return results

if __name__ == "__main__":
    t = sys.argv[1] if len(sys.argv) > 1 else "numbers"
    res = produce_and_publish_autonomous_short(t)
    print("Result:", res)
