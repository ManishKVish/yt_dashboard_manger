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
            "title": title,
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
    print(f"✅ Published: {title} -> {url}")
    return vid_id, url

# 1. London Bridge
vid1_path = str(BASE_DIR / "output" / "PREVIEW_ONLY_london_bridge_johny_style.mp4")
title1 = "London Bridge Is Falling Down Toddler Song 🌉 #Shorts"
desc1 = "Sing along to London Bridge Is Falling Down in delightful 3D Pixar animation! Soft sensory music and cheerful characters designed to soothe, entertain, and teach toddlers and babies. Subscribe to @tinytunesworld for daily gentle nursery rhymes!"
tags1 = ["london bridge is falling down", "nursery rhymes for toddlers", "baby sensory songs", "kids learning rhymes", "tiny tunes world"]

print("[*] Uploading London Bridge to YouTube Shorts...")
id1, url1 = upload_short(vid1_path, title1, desc1, tags1)

time.sleep(5)

# 2. Five Little Monkeys
vid2_path = str(BASE_DIR / "output" / "PREVIEW_ONLY_five_little_monkeys_johny_style.mp4")
title2 = "Five Little Monkeys Jumping on the Bed! 🐒🛏️ #Shorts"
desc2 = "Five little monkeys jumping on the bed! One fell off and bumped his head! 🐒💫 Sing and laugh along with Mama Monkey and Doctor Owl in 3D Pixar animation! Subscribe to @tinytunesworld for daily funny toddler rhymes!"
tags2 = ["five little monkeys", "nursery rhymes for toddlers", "kids funny songs", "jumping on the bed", "tiny tunes world"]

print("[*] Uploading Five Little Monkeys to YouTube Shorts...")
id2, url2 = upload_short(vid2_path, title2, desc2, tags2)

out_res = {
    "london_bridge": {"id": id1, "url": url1},
    "five_little_monkeys": {"id": id2, "url": url2}
}
with open(BASE_DIR / "temp" / "yt_published_both.json", "w", encoding="utf-8") as f:
    json.dump(out_res, f, indent=2)

print("\n🎉 Both YouTube Shorts Published Successfully!")
