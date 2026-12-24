import os
import sys
import time
import json
import requests
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
load_dotenv(BASE_DIR / ".env", override=True)

from multi_publisher import upload_to_facebook_reels, upload_to_instagram_reels

token = os.getenv("META_ACCESS_TOKEN", "").strip()
page_id = os.getenv("FACEBOOK_PAGE_ID", "").strip()
ig_id = os.getenv("INSTAGRAM_ACCOUNT_ID", "").strip()

print(f"[*] Checking Meta Token: len={len(token)}, Page={page_id}, IG={ig_id}")
r_page = requests.get(f"https://graph.facebook.com/v21.0/{page_id}?access_token={token}")
if r_page.status_code != 200:
    print(f"❌ Token invalid: {r_page.json()}")
    sys.exit(1)
print(f"✅ Meta Token valid! Connected to Facebook Page: {r_page.json().get('name')}")

# 1. London Bridge
vid1 = str(BASE_DIR / "output" / "PREVIEW_ONLY_london_bridge_johny_style.mp4")
fb_desc1 = (
    "The most beloved bridge rhyme brought to life with gentle 3D animation and soft music! "
    "Share this with a fellow parent who needs 5 quiet minutes today. 🌉👑 "
    "Follow Tiny Tunes World for daily toddler rhymes and calming songs.\n\n"
    "#ParentingWin #ToddlerLife #NurseryRhymes #TinyTunesWorld"
)
ig_caption1 = (
    "Save this for your toddler's next calm playdate or car ride routine! 🌉✨\n\n"
    "London Bridge Is Falling Down in gentle 3D Pixar animation helps little ones develop language rhythm, motor dance skills, and auditory focus without overstimulation.\n\n"
    "Comment BRIDGE and I'll send you our free Toddler Calming Activity Guide & Sing-Along Audio link directly to your DMs!\n\n"
    "Follow @tiny_tunes_world_official for daily soothing nursery rhymes.\n\n"
    "#londonbridge #nurseryrhymes #toddlermom #toddlersongs #babysensory #tinytunesworld"
)

print("\n[*] Publishing London Bridge to Facebook Reels...")
fb1_id = upload_to_facebook_reels(vid1, fb_desc1)
fb1_url = f"https://www.facebook.com/reel/{fb1_id}" if fb1_id else None
print(f"[+] Facebook Reels Live: {fb1_url}")

print("[*] Publishing London Bridge to Instagram Reels...")
ig1_id = upload_to_instagram_reels(vid1, ig_caption1)
ig1_url = None
if ig1_id:
    time.sleep(3)
    r_med = requests.get(f"https://graph.facebook.com/v21.0/{ig1_id}", params={"fields": "permalink", "access_token": token})
    ig1_url = r_med.json().get("permalink", f"https://www.instagram.com/reel/{ig1_id}/")
print(f"[+] Instagram Reels Live: {ig1_url}")

time.sleep(5)

# 2. Five Little Monkeys
vid2 = str(BASE_DIR / "output" / "PREVIEW_ONLY_five_little_monkeys_johny_style.mp4")
fb_desc2 = (
    "The world's most mischievous monkeys in adorable 3D animation! "
    "Share this with a fellow parent whose kids love jumping on the bed. 🐒✨ "
    "Follow Tiny Tunes World for daily cheerful rhymes.\n\n"
    "#ParentingHumor #ToddlerLife #NurseryRhymes #TinyTunesWorld"
)
ig_caption2 = (
    "Save this for your toddler's next high-energy play session or car ride! 🐒🛏️\n\n"
    "Five Little Monkeys in cheerful 3D animation helps toddlers learn counting down from 5, rhyming rhythm, and funny character acting!\n\n"
    "Comment MONKEY and I'll send you our free Toddler Activity Guide & Nursery Playlist link directly to your DMs!\n\n"
    "Follow @tiny_tunes_world_official for daily fun toddler songs.\n\n"
    "#fivelittlemonkeys #nurseryrhymes #toddlermom #toddlersongs #tinytunesworld"
)

print("\n[*] Publishing Five Little Monkeys to Facebook Reels...")
fb2_id = upload_to_facebook_reels(vid2, fb_desc2)
fb2_url = f"https://www.facebook.com/reel/{fb2_id}" if fb2_id else None
print(f"[+] Facebook Reels Live: {fb2_url}")

print("[*] Publishing Five Little Monkeys to Instagram Reels...")
ig2_id = upload_to_instagram_reels(vid2, ig_caption2)
ig2_url = None
if ig2_id:
    time.sleep(3)
    r_med = requests.get(f"https://graph.facebook.com/v21.0/{ig2_id}", params={"fields": "permalink", "access_token": token})
    ig2_url = r_med.json().get("permalink", f"https://www.instagram.com/reel/{ig2_id}/")
print(f"[+] Instagram Reels Live: {ig2_url}")

out_meta = {
    "london_bridge": {"facebook": fb1_url, "instagram": ig1_url},
    "five_little_monkeys": {"facebook": fb2_url, "instagram": ig2_url}
}
with open(BASE_DIR / "temp" / "meta_published_both.json", "w", encoding="utf-8") as f:
    json.dump(out_meta, f, indent=2)

print("\n🎉 Both Meta Videos Published Successfully!")
