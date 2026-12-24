import os
import sys
import time
import requests
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))
load_dotenv(BASE_DIR / ".env", override=True)

token = os.getenv("META_ACCESS_TOKEN", "").strip()
ig_id = os.getenv("INSTAGRAM_ACCOUNT_ID", "17841468458303215").strip()
fb_id = os.getenv("FACEBOOK_PAGE_ID", "1441643909035205").strip()

# The same Meta stop as the hub and the autopilot, on the exact token used below.
from preflight import require_meta_or_exit
require_meta_or_exit(where="publish_kids_meta", token=token)

out_dir = BASE_DIR / "output"

VIDEOS = [
    ("faststart_short_numbers_counting_enhanced.mp4", "Numbers Counting Song 1 to 10 for Kids! 🔢🦕 (3D Animated Nursery Rhyme)", "Count 1 to 10 with Tiny Tunes World! 🦕🎈 Fun 3D animated counting rhyme with cute baby animals! #TinyTunesWorld #NumbersSong #Counting1to10 #KidsSongs #Shorts #Reels"),
    ("faststart_short_twinkle_storybook_style.mp4", "Twinkle Twinkle Little Star Bedtime Lullaby ⭐🦕 (Dreamy 3D Nursery Song)", "Twinkle, twinkle, little star! Peaceful bedtime lullaby for sweet dreams! #TinyTunesWorld #TwinkleTwinkle #BedtimeLullaby #KidsSongs #Shorts #Reels"),
    ("faststart_short_monkeys_action_style.mp4", "Five Little Monkeys Jumping on the Bed! 🐒🛏️ (Bouncy 3D Cartoon Rhyme)", "Five little monkeys jumping on the bed! One fell off and bumped his head! 🐒💫 Sing along with Mama Monkey and Doctor Owl! #TinyTunesWorld #FiveLittleMonkeys #NurseryRhymes #KidsSongs #Shorts #Reels"),
    ("faststart_short_branded.mp4", "Tidy-Up Time Song! 🧸 Clean With Us! 🎶 #KidsRhymes", "Pick up the toys, 1 2 3! Clean up time is fun with Tiny Tunes World! #TinyTunesWorld #TidyUp #KidsRhymes #Shorts #Reels"),
    ("faststart_short_improved.mp4", "Five Little Monkeys 3D Remastered! 🐒🍌 #TinyTunesWorld", "Sing and dance along to the classic nursery rhyme with Tiny Tunes World! #TinyTunesWorld #FiveLittleMonkeys #Shorts #Reels")
]

def upload_ig(vpath, caption):
    file_size = os.path.getsize(vpath)
    init_url = f"https://graph.facebook.com/v21.0/{ig_id}/media"
    payload = {
        "upload_type": "resumable",
        "media_type": "REELS",
        "caption": caption,
        "share_to_feed": "true",
        "access_token": token
    }
    r = requests.post(init_url, data=payload, timeout=30).json()
    cid = r.get("id")
    uri = r.get("uri")
    if not uri:
        print(f"[-] IG Init failed: {r}")
        return None
    with open(vpath, "rb") as f:
        headers = {"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(file_size), "Content-Type": "video/mp4"}
        requests.post(uri, data=f, headers=headers, timeout=120)
    for _ in range(12):
        time.sleep(4)
        s = requests.get(f"https://graph.facebook.com/v21.0/{cid}", params={"fields": "status_code", "access_token": token}, timeout=15).json()
        if s.get("status_code") == "FINISHED":
            break
    pub = requests.post(f"https://graph.facebook.com/v21.0/{ig_id}/media_publish", data={"creation_id": cid, "access_token": token}, timeout=30).json()
    return pub.get("id")

def upload_fb(vpath, desc):
    file_size = os.path.getsize(vpath)
    init = requests.post(f"https://graph.facebook.com/v21.0/{fb_id}/video_reels", data={"upload_phase": "start", "access_token": token}, timeout=30).json()
    vid = init.get("video_id")
    uurl = init.get("upload_url")
    if not uurl:
        print(f"[-] FB Init failed: {init}")
        return None
    with open(vpath, "rb") as f:
        headers = {"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(file_size)}
        requests.post(uurl, data=f, headers=headers, timeout=60)
    fin = requests.post(f"https://graph.facebook.com/v21.0/{fb_id}/video_reels", data={
        "upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED", "description": desc, "access_token": token
    }, timeout=30).json()
    return vid if fin.get("success") else None

print("=== STARTING TINY TUNES META REELS PUBLISH ===", flush=True)
for i, (fname, title, desc) in enumerate(VIDEOS, 1):
    vpath = str(out_dir / fname)
    if not os.path.exists(vpath):
        continue
    print(f"\n[{i}/5] Uploading {fname} to Tiny Tunes Instagram & Facebook...")
    ig_post = upload_ig(vpath, desc)
    print(f"  [+] IG Reel: https://www.instagram.com/reel/{ig_post}" if ig_post else "  [-] IG Reel failed")
    fb_post = upload_fb(vpath, desc)
    print(f"  [+] FB Reel: https://www.facebook.com/reel/{fb_post}" if fb_post else "  [-] FB Reel failed")
    time.sleep(3)
print("=== FINISHED TINY TUNES META PUBLISH ===", flush=True)
