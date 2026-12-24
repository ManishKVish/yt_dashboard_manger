import os
import sys
import json
import time
import requests
from pathlib import Path

# Paths
AUTOMATOR_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(AUTOMATOR_DIR))

from pipeline_engine import KidsShortsPipeline

channel_dir = AUTOMATOR_DIR / "channels" / "sharper_daily"
env_file = channel_dir / ".env"
token_file = channel_dir / "token.json"

video_path = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\motion_puzzles\six_card_monte_black_60fps.mp4")

# Metadata for Sharper Daily Short
title = "Find the Golden Crown! 👑 (98% of Viewers Lose Track) #Shorts"
description = (
    "Can your brain track 3 cards moving at the exact same time?\n\n"
    "Watch the Golden Crown carefully as 6 cards execute simultaneous crossover swaps. "
    "Lock in your letter [A, B, C, D, E, or F] before the timer hits 0!\n\n"
    "Comment your answer below! 👇\n\n"
    "#BrainTeaser #IQTest #OpticalIllusion #VisualTracking #Puzzle #BrainGym #Shorts #Reels"
)
tags = [
    "brain teaser", "iq test", "puzzle", "card monte", "optical illusion",
    "visual tracking", "brain gym", "shorts", "reels"
]

print("=" * 65)
print(f"🚀 PUBLISHING 6-CARD MONTE PUZZLE TO [sharper_daily]")
print(f"📁 Video: {video_path}")
print(f"🔑 Env: {env_file}")
print("=" * 65)

pipeline = KidsShortsPipeline(env_file=env_file, token_file=token_file)

# Explicitly ensure pipeline uses sharper_daily credentials
with open(env_file, "r", encoding="utf-8") as f:
    for line in f:
        if "=" in line and not line.startswith("#"):
            k, v = line.strip().split("=", 1)
            v = v.strip('"\'')
            if k == "META_ACCESS_TOKEN" or k == "META_PAGE_ACCESS_TOKEN":
                pipeline.meta_token = v
            elif k == "FACEBOOK_PAGE_ID":
                pipeline.fb_page_id = v
            elif k == "INSTAGRAM_ACCOUNT_ID":
                pipeline.ig_account_id = v
            elif k == "TELEGRAM_BOT_TOKEN":
                pipeline.telegram_bot_token = v
            elif k == "TELEGRAM_CHAT_ID":
                pipeline.telegram_chat_id = v

print(f"Target FB Page ID: {pipeline.fb_page_id}")
print(f"Target IG Account ID: {pipeline.ig_account_id}")
print(f"Target TG Chat ID: {pipeline.telegram_chat_id}")

results = pipeline.publish_video(
    video_path=video_path,
    title=title,
    description=description,
    tags=tags,
    platforms={"youtube": True, "facebook": True, "instagram": True, "telegram": True}
)

print("\n" + "=" * 65)
print("📊 PUBLISHING RESULTS:")
print(json.dumps(results, indent=2))
print("=" * 65)
