import os
import sys
import time
import requests
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))

env = {}
for line in (BASE_DIR / ".env").read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"')

token = env["META_ACCESS_TOKEN"]
ig_id = env["INSTAGRAM_ACCOUNT_ID"].strip('"')
fb_id = env["FACEBOOK_PAGE_ID"].strip('"')

# The same Meta stop as the hub and the autopilot, on the exact token used below.
from preflight import require_meta_or_exit
require_meta_or_exit(where="publish_all_to_instagram", token=token)

# Get Page Token as well
page_r = requests.get(f"https://graph.facebook.com/v21.0/{fb_id}", params={"access_token": token, "fields": "access_token"}).json()
page_token = page_r.get("access_token", token)

OUTPUT_DIR = BASE_DIR / "output"

VIDEOS_FOR_IG = [
    {
        "file": OUTPUT_DIR / "PREVIEW_ONLY_vehicles_safe_zone_master.mp4",
        "caption": (
            "🚒 LEARN VEHICLE NAMES! 🚔🚂✈️\n\n"
            "Fire truck, police car, steam train & airplane — sing along with Tiny Tunes World! 🎵\n\n"
            "Does your toddler love trains or fire trucks? Comment below! 👇❤️\n\n"
            "#TinyTunesWorld #VehicleNames #LearnVehicles #KidsSongs #NurseryRhymes #ToddlerLearning "
            "#EducationalKids #KidsCartoon #BabyLearning #Shorts #Reels #KidsReels #PreschoolFun"
        )
    },
    {
        "file": OUTPUT_DIR / "PREVIEW_ONLY_abc_phonics_safe_zone_master.mp4",
        "caption": (
            "🔤 ABC PHONICS SONG for Toddlers! 🌟\n\n"
            "A for Apple, B for Ball, C for Cat, D for Dog! Sing and learn the alphabet with Tiny Tunes World! 🎵\n\n"
            "#TinyTunesWorld #ABCSong #PhonicsForKids #AlphabetSong #KidsSongs #NurseryRhymes "
            "#ToddlerLearning #KidsReels #Reels #BabySongs"
        )
    },
    {
        "file": OUTPUT_DIR / "PREVIEW_ONLY_fruits_safe_zone_master.mp4",
        "caption": (
            "🍌 LEARN FRUIT NAMES with Tiny Tunes World! 🍊🍓🍉\n\n"
            "Banana, Orange, Strawberry, Watermelon — teach healthy eating habits with fun 3D animation! 🎵\n\n"
            "#TinyTunesWorld #FruitNames #LearnFruits #KidsSongs #ToddlerLearning "
            "#EducationalKids #Shorts #KidsReels #Reels #HealthyHabits"
        )
    },
    {
        "file": OUTPUT_DIR / "PREVIEW_ONLY_numbers_safe_zone_master.mp4",
        "caption": (
            "🔢 COUNT 1 to 5 with Tiny Tunes World! 🦕🎈\n\n"
            "One, two, three, four, five! Count along with adorable 3D baby dinos and balloons! 🎵\n\n"
            "#TinyTunesWorld #NumbersSong #Counting #LearnNumbers #KidsSongs #NurseryRhymes "
            "#ToddlerLearning #KidsReels #Reels #BabyMath"
        )
    }
]

def upload_ig_reel(video_path: Path, caption: str):
    file_size = video_path.stat().st_size
    print(f"\n{'='*60}")
    print(f"📤 Uploading {video_path.name} to Instagram Reels ({file_size/1024/1024:.1f} MB)...")
    print(f"{'='*60}")
    
    # 1. Initialize container
    init_url = f"https://graph.facebook.com/v21.0/{ig_id}/media"
    init_payload = {
        "upload_type": "resumable",
        "media_type": "REELS",
        "caption": caption,
        "share_to_feed": "true",
        "access_token": token
    }
    
    r_init = requests.post(init_url, data=init_payload, timeout=30).json()
    cid = r_init.get("id")
    upload_uri = r_init.get("uri")
    
    if not upload_uri:
        print(f"  ✗ Init failed: {r_init}")
        return None
    
    print(f"  ✓ Container created (ID: {cid})")
    print(f"  → Uploading video stream to rupload...")
    
    # 2. Upload binary video stream
    with open(video_path, "rb") as f:
        headers = {
            "Authorization": f"OAuth {token}",
            "offset": "0",
            "file_size": str(file_size),
            "Content-Type": "video/mp4"
        }
        r_up = requests.post(upload_uri, data=f, headers=headers, timeout=240)
    
    print(f"  ✓ Stream upload status: {r_up.status_code}")
    
    # 3. Wait for video processing
    print(f"  ⏳ Waiting for Instagram to process video...")
    for attempt in range(25):
        time.sleep(6)
        st_res = requests.get(
            f"https://graph.facebook.com/v21.0/{cid}",
            params={"fields": "status_code", "access_token": token},
            timeout=15
        ).json()
        code = st_res.get("status_code", "IN_PROGRESS")
        print(f"     Status check [{attempt+1}/25]: {code}")
        if code == "FINISHED":
            break
        if code == "ERROR":
            print(f"  ✗ Processing error: {st_res}")
            return None
    
    # 4. Publish container
    print(f"  → Publishing container {cid} to Instagram feed/reels...")
    pub_res = requests.post(
        f"https://graph.facebook.com/v21.0/{ig_id}/media_publish",
        data={"creation_id": cid, "access_token": token},
        timeout=30
    ).json()
    
    post_id = pub_res.get("id")
    if post_id:
        print(f"  🎉 SUCCESS! Published to Instagram! Post ID: {post_id}")
        return post_id
    else:
        print(f"  ✗ Publish failed: {pub_res}")
        return None

results = {}
for item in VIDEOS_FOR_IG:
    fpath = item["file"]
    if not fpath.exists():
        print(f"⚠️ File missing: {fpath.name}")
        continue
    
    post_id = upload_ig_reel(fpath, item["caption"])
    results[fpath.name] = post_id
    
    # Instagram anti-spam delay between reels
    print("  ⏳ Pausing 25s before next upload to stay well within Instagram safety limits...")
    time.sleep(25)

print("\n" + "="*60)
print("INSTAGRAM PUBLISHING SUMMARY")
print("="*60)
for k, v in results.items():
    status = f"✅ Published (ID: {v})" if v else "✗ Failed"
    print(f"{k}: {status}")

with open(BASE_DIR / "output" / "ig_published_results.json", "w", encoding="utf-8") as f:
    import json
    json.dump(results, f, indent=2)
