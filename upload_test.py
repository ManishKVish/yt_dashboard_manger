import os
import sys
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from pipeline import upload_to_youtube

load_dotenv()

video_file = str(BASE_DIR / "output" / "short_Xjzzu4ZwCe8.mp4")
title = "If You're Happy and You Know It! 👏😊 #TinyTunesWorld"
description = """Sing and clap along with us! 🦕🎶

Welcome to Tiny Tunes World, where learning and nursery rhymes come to life!
#TinyTunesWorld #KidsSongs #NurseryRhymes #Shorts #BabySongs #ToddlerTunes
"""
tags = ["Tiny Tunes World", "nursery rhymes", "kids songs", "baby songs", "toddler tunes", "shorts"]

print("[*] Starting YouTube Upload Test...")
print(f"[*] Target Video: {video_file}")
print(f"[*] Title: {title}")
print("\n" + "="*60)
print("A browser window will open shortly.")
print("Please select your '@tinytunesworld' account and click 'Allow' / 'Continue'.")
print("="*60 + "\n")

response = upload_to_youtube(video_file, title, description, tags)
print(f"[+] SUCCESS! Uploaded to YouTube with ID: {response.get('id')}")
print(f"[+] Watch URL: https://youtube.com/shorts/{response.get('id')}")
