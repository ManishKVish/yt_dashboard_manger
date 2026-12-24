import os
import sys
import time
import json
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))

load_dotenv(BASE_DIR / ".env", override=True)

from multi_publisher import publish_to_all_platforms
from topic_queue_manager import mark_topic_as_posted

OUTPUT = BASE_DIR / "output"

VIDEOS_TO_PUBLISH = [
    {
        "id": 5,
        "title": "Baa Baa Black Sheep Have You Any Wool! 🎶🐑 #TinyTunesWorld",
        "topic": "Baa Baa Black Sheep",
        "video_path": str(OUTPUT / "tinytunes_5_baa_black_sheep_remastered.mp4"),
        "desc": (
            "Baa Baa Black Sheep Have You Any Wool! 🎶🐑\n\n"
            "Sing along with Tiny Tunes World! 🦕🎶\n"
            "Authentic toddler nursery rhyme song with cute 3D Pixar animated sheep!\n\n"
            "#TinyTunesWorld #BaaBaaBlackSheep #NurseryRhymes #KidsSongs #ToddlerLearning #Shorts #Reels"
        ),
        "tags": ["Tiny Tunes World", "Baa Baa Black Sheep", "nursery rhymes", "kids songs", "toddler learning", "shorts", "reels"]
    },
    {
        "id": 4,
        "title": "Old MacDonald Had a Farm E-I-E-I-O! 🎶🚜 #TinyTunesWorld",
        "topic": "Old MacDonald Had a Farm",
        "video_path": str(OUTPUT / "tinytunes_4_old_macdonald_remastered.mp4"),
        "desc": (
            "Old MacDonald Had a Farm E-I-E-I-O! 🎶🚜\n\n"
            "Sing, dance, and make animal sounds with Tiny Tunes World! 🦕🐮\n"
            "Authentic toddler farm rhyme with cute 3D Pixar cartoon animals!\n\n"
            "#TinyTunesWorld #OldMacDonald #FarmAnimals #NurseryRhymes #KidsSongs #Shorts #Reels"
        ),
        "tags": ["Tiny Tunes World", "Old MacDonald", "Old MacDonald Had a Farm", "farm animal songs", "nursery rhymes", "kids songs", "shorts", "reels"]
    },
    {
        "id": 3,
        "title": "Twinkle Twinkle Little Star Bedtime Lullaby! 🎶⭐ #TinyTunesWorld",
        "topic": "Twinkle Twinkle Little Star",
        "video_path": str(OUTPUT / "tinytunes_3_twinkle_remastered.mp4"),
        "desc": (
            "Twinkle Twinkle Little Star Bedtime Lullaby! 🎶⭐\n\n"
            "Peaceful bedtime lullaby for sweet toddler dreams with Tiny Tunes World! 🦕🌙\n"
            "Authentic gentle singing with dreamy 3D Pixar golden star and cute animals.\n\n"
            "#TinyTunesWorld #TwinkleTwinkle #BedtimeLullaby #NurseryRhymes #KidsSongs #Shorts #Reels"
        ),
        "tags": ["Tiny Tunes World", "Twinkle Twinkle Little Star", "bedtime lullaby", "soothing kids songs", "nursery rhymes", "shorts", "reels"]
    }
]

print("=== STARTING MULTI-PLATFORM PUBLISHING FOR 3 REMASTERED VIDEOS ===")
all_results = {}

for item in VIDEOS_TO_PUBLISH:
    print(f"\n🚀 Disagreeing / Publishing #{item['id']} '{item['title']}'...")
    res = publish_to_all_platforms(
        video_path=item["video_path"],
        title=item["title"],
        description=item["desc"],
        tags=item["tags"],
        topic=item["topic"]
    )
    all_results[item["id"]] = res
    print(f"Results for #{item['id']}: {json.dumps(res, indent=2)}")
    
    # Mark as posted
    mark_topic_as_posted(
        topic_id=item["id"],
        title=item["title"],
        live_urls=res,
        video_path=item["video_path"]
    )
    time.sleep(5)

print("\n🎉 ALL 3 VIDEOS DISPATCHED!")
print(json.dumps(all_results, indent=2))
