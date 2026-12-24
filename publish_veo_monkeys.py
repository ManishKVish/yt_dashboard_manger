import os
import sys
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.append(str(BASE_DIR))

from multi_publisher import publish_to_all_platforms

video_path = str(BASE_DIR / "output" / "short_veo_monkeys_broadcast_ready.mp4")
title = "Five Little Monkeys Jumping on the Bed! 🐒🛏️ (Bouncy 3D Cartoon Rhyme)"
desc = (
    "Five little monkeys jumping on the bed! One fell off and bumped his head! 🐒💫 "
    "Sing along with Mama Monkey and Doctor Owl in full 3D animation with Google Flow Veo 3.1! "
    "#TinyTunesWorld #FiveLittleMonkeys #NurseryRhymes #KidsSongs #Shorts #Reels"
)
tags = ["Tiny Tunes World", "five little monkeys", "jumping on the bed", "nursery rhymes", "kids songs", "3d cartoon", "toddler songs"]
topic = "five little monkeys jumping on the bed"

print(f"[*] Dispatching upload for: {video_path}")
res = publish_to_all_platforms(
    video_path=video_path,
    title=title,
    description=desc,
    tags=tags,
    topic=topic
)

print("=== PUBLISH SUMMARY ===")
for platform, info in res.items():
    print(f"Platform: {platform} -> {info}")
