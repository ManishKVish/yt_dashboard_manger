import os
import sys
import json
import time
import requests
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))

ENV_PATH = BASE_DIR / ".env"
USER_TOKEN = "EAAYtTjwtTKMBTHQZB8AW7pmmBtr3c2VTGmNQfubFDYgZC8fCwFxfm15CB5ZCC8dYtZCuZCkPYZBZAZBlZAZB0FsyzOmSlMqaD87QDcYEBBgaD3YXBum5kwceNKRRz8Tm4G09FCMNvnqKcrxU2evpbIBnvuY5t6m3POA5kFGoLJ7B8ZAZCToRjQRKz2cI1Mi7jihvL2rZBpA8YeQjx2PVi41ZBJxXcMcD35AQ36nZCuhhpyZBBKh7IXVt0jyehwZDZD"
PAGE_ID = "1441643909035205"
IG_ID = "17841468458303215"

# 1. Fetch fresh Page Access Token
r_page = requests.get(f"https://graph.facebook.com/v21.0/{PAGE_ID}", params={"fields": "name,access_token", "access_token": USER_TOKEN})
page_data = r_page.json()
page_tok = page_data.get("access_token")
print(f"[*] Fetched Page Access Token for '{page_data.get('name')}' (len: {len(page_tok or '')})")

if not page_tok:
    raise RuntimeError("Failed to fetch page token: " + str(page_data))

# 2. Update .env file
with open(ENV_PATH, "r", encoding="utf-8") as f:
    lines = f.readlines()

new_lines = []
for line in lines:
    if line.startswith("META_ACCESS_TOKEN="):
        new_lines.append(f'META_ACCESS_TOKEN="{page_tok}"\n')
    else:
        new_lines.append(line)

with open(ENV_PATH, "w", encoding="utf-8") as f:
    f.writelines(new_lines)
print("[+] Updated .env with fresh Page Access Token!")

os.environ["META_ACCESS_TOKEN"] = page_tok

# 3. Import multi_publisher
from multi_publisher import upload_to_facebook_reels, upload_to_instagram_reels

video_file = str(BASE_DIR / "output" / "PREVIEW_ONLY_row_row_boat_sensory_master.mp4")
title = "Row Row Row Your Boat Gently Down the Stream! 🎶🚣 #TinyTunesWorld"
caption = """The best Row Row Row Your Boat nursery rhyme for toddlers, babies, and kids learning to sing!
Enjoy fun 3D Pixar animation with educational toddler rhymes on Tiny Tunes World.

🚗 Save this for your next car ride or bedtime routine! Tap the bookmark below.

👉 Follow @tiny_tunes_world_official for daily fun learning songs!

#RowRowRowYourBoat #NurseryRhymes #ToddlerSongs #BabyLearning #KidsCartoon #TinyTunesWorld"""

print("\n[*] Publishing Row Row Row Your Boat to Facebook Reels...")
fb_res = upload_to_facebook_reels(video_file, caption)
print(f"[+] Facebook Reels Result: {fb_res}")

print("\n[*] Publishing Row Row Row Your Boat to Instagram Reels...")
ig_res = upload_to_instagram_reels(video_file, caption)
print(f"[+] Instagram Reels Result: {ig_res}")

# 4. Fetch direct permalinks
fb_url = None
ig_url = None

if fb_res:
    fb_url = f"https://www.facebook.com/reel/{fb_res}"
    print(f"✅ Facebook Reels Live: {fb_url}")

if ig_res:
    # Query media permalink
    time.sleep(3)
    r_media = requests.get(f"https://graph.facebook.com/v21.0/{ig_res}", params={"fields": "permalink", "access_token": page_tok})
    ig_url = r_media.json().get("permalink", f"https://www.instagram.com/reel/{ig_res}/")
    print(f"✅ Instagram Reels Live: {ig_url}")

print("\n=== SUMMARY OF META PUBLISHING ===")
print("Facebook URL:", fb_url)
print("Instagram URL:", ig_url)
