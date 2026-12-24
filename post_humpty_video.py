import os
import sys
import json
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))

load_dotenv(BASE_DIR / ".env", override=True)

from multi_publisher import publish_to_all_platforms
from topic_queue_manager import mark_topic_as_posted

video_path = str(BASE_DIR / "output" / "tinytunes_6_humpty_dumpty_sung.mp4")
title = "Humpty Dumpty Sat on a Wall! 🎶🥚 #TinyTunesWorld"
topic_name = "Humpty Dumpty Sat on a Wall"
description = (
    "Humpty Dumpty Sat on a Wall! 🎶🥚\n\n"
    "Sing, dance, and learn with Tiny Tunes World! 🦕🎶\n"
    "Classic toddler nursery rhymes with cute 3D Pixar animation.\n\n"
    "#TinyTunesWorld #HumptyDumpty #NurseryRhymes #KidsSongs #ToddlerLearning #Shorts #Reels"
)
tags = [
    "Tiny Tunes World",
    "Humpty Dumpty",
    "Humpty Dumpty Sat on a Wall",
    "classic nursery rhymes",
    "nursery rhymes for toddlers",
    "kids songs",
    "shorts",
    "reels"
]

print(f"[*] Starting multi-platform upload for: {title}")
results = publish_to_all_platforms(
    video_path=video_path,
    title=title,
    description=description,
    tags=tags,
    topic=topic_name
)

print("\n=== PUBLISH RESULTS ===")
print(json.dumps(results, indent=2))

# Update queue memory
mark_topic_as_posted(
    topic_id=6,
    title=title,
    live_urls=results,
    video_path=video_path
)

print("[+] Successfully updated topic queue database and config memory!")
