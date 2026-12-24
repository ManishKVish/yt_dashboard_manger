import os
import sys
import json
import time
from pathlib import Path
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")

def get_youtube_service():
    token_path = BASE_DIR / "token.json"
    creds = Credentials.from_authorized_user_file(str(token_path))
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        with open(token_path, "w") as f:
            f.write(creds.to_json())
    return build("youtube", "v3", credentials=creds)

def upload_short(video_path: str, title: str, desc: str, tags: list):
    yt = get_youtube_service()
    body = {
        "snippet": {
            "title": title[:100],
            "description": desc,
            "tags": tags,
            "categoryId": "27"
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": True
        }
    }
    media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import youtube_quota
    youtube_quota.require_or_exit(Path(video_path).name)
    req = yt.videos().insert(part=",".join(body.keys()), body=body, media_body=media)
    res = None
    while res is None:
        _, res = req.next_chunk()
    vid_id = res["id"]
    url = f"https://youtube.com/shorts/{vid_id}"
    print(f"✅ Published to YouTube: {title} -> {url}")
    return vid_id, url

VIDEOS_TO_UPLOAD = [
    {
        "file": BASE_DIR / "output" / "PREVIEW_ONLY_vehicles_safe_zone_master.mp4",
        "title": "Learn Vehicle Names! 🚒🚔🚂✈️ | AI Kids Song | Tiny Tunes World #Shorts",
        "desc": (
            "Learn vehicle names with Tiny Tunes World! 🚒 Fire Truck, 🚔 Police Car, 🚂 Steam Train, and ✈️ Airplane!\n\n"
            "Sing along with our high-energy catchy nursery rhyme. Beautiful 3D animations and karaoke subtitles designed for toddlers & preschoolers!\n\n"
            "🔔 Subscribe to Tiny Tunes World for fun educational songs every week!\n\n"
            "#TinyTunesWorld #VehicleNames #LearnVehicles #KidsSongs #NurseryRhymes #ToddlerLearning #Shorts"
        ),
        "tags": ["vehicle names", "learn vehicles", "kids songs", "nursery rhymes", "toddler learning", "tiny tunes world", "fire truck", "police car", "steam train", "airplane", "shorts"]
    },
    {
        "file": BASE_DIR / "output" / "PREVIEW_ONLY_abc_phonics_safe_zone_master.mp4",
        "title": "ABC Phonics Song for Kids! 🔤🌟 | A for Apple | Tiny Tunes World #Shorts",
        "desc": (
            "Learn alphabet phonics with Tiny Tunes World! 🔤 A for Apple, B for Ball, C for Cat, D for Dog!\n\n"
            "Cute 3D Pixar-style animations and bouncy music to help toddlers master early phonics!\n\n"
            "🔔 Subscribe to Tiny Tunes World for daily educational rhymes!\n\n"
            "#TinyTunesWorld #ABCSong #PhonicsForKids #AlphabetSong #KidsSongs #ToddlerLearning #Shorts"
        ),
        "tags": ["abc song", "phonics for kids", "alphabet song", "nursery rhymes", "toddler learning", "tiny tunes world", "shorts"]
    },
    {
        "file": BASE_DIR / "output" / "PREVIEW_ONLY_fruits_safe_zone_master.mp4",
        "title": "Learn Fruit Names! 🍌🍊🍓🍉 | Fun Toddler Song | Tiny Tunes World #Shorts",
        "desc": (
            "Learn delicious fruit names with Tiny Tunes World! 🍌 Banana, 🍊 Orange, 🍓 Strawberry, and 🍉 Watermelon!\n\n"
            "Healthy eating habits and fun vocabulary for toddlers & preschoolers in cute 3D animation!\n\n"
            "🔔 Subscribe to Tiny Tunes World for more fun learning songs!\n\n"
            "#TinyTunesWorld #FruitNames #LearnFruits #KidsSongs #ToddlerLearning #HealthyEating #Shorts"
        ),
        "tags": ["fruit names", "learn fruits", "kids songs", "healthy eating for kids", "toddler learning", "tiny tunes world", "shorts"]
    },
    {
        "file": BASE_DIR / "output" / "PREVIEW_ONLY_numbers_safe_zone_master.mp4",
        "title": "Count 1 to 5 Song for Kids! 🔢🦕 | Fun Number Learning | Tiny Tunes World #Shorts",
        "desc": (
            "Count 1 to 5 with cute baby animals and balloons! 🔢🦕 One, Two, Three, Four, Five!\n\n"
            "The easiest and most engaging way for toddlers to learn counting. Sing and count along!\n\n"
            "🔔 Subscribe to Tiny Tunes World for daily toddler tunes!\n\n"
            "#TinyTunesWorld #NumbersSong #Counting1to5 #LearnNumbers #KidsSongs #ToddlerLearning #Shorts"
        ),
        "tags": ["numbers song", "counting 1 to 5", "learn numbers", "kids songs", "preschool math", "tiny tunes world", "shorts"]
    }
]

results = {}
for item in VIDEOS_TO_UPLOAD:
    fpath = item["file"]
    if not fpath.exists():
        print(f"⚠️ File missing: {fpath.name}")
        continue
    print(f"\n[*] Uploading {fpath.name} to YouTube Shorts...")
    try:
        vid_id, url = upload_short(str(fpath), item["title"], item["desc"], item["tags"])
        results[fpath.name] = {"id": vid_id, "url": url}
    except Exception as e:
        print(f"✗ Failed {fpath.name}: {e}")
    time.sleep(5)

log_path = BASE_DIR / "output" / "yt_published_educational_masters.json"
with open(log_path, "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2)

print("\n🎉 Completed YouTube Shorts Uploads! Summary written to:", log_path)
