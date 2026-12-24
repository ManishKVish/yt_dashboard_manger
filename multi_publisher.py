"""
Tiny Tunes World - Multi-Platform Publisher & History Tracker 🦕🚀

Simultaneously publishes and retries uploads to:
1. YouTube Shorts (via Google YouTube Data API v3)
2. Instagram Reels (via Meta Graph API / Bridge)
3. Facebook Reels (via Meta Graph API)
"""

import os
import json
import time
import datetime
import requests
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(dotenv_path=BASE_DIR / ".env", override=True)

CONFIG_FILE = BASE_DIR / "config.json"
HISTORY_FILE = BASE_DIR / "history.json"
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

META_ACCESS_TOKEN = os.getenv("META_ACCESS_TOKEN", "")
INSTAGRAM_ACCOUNT_ID = os.getenv("INSTAGRAM_ACCOUNT_ID", "")
FACEBOOK_PAGE_ID = os.getenv("FACEBOOK_PAGE_ID", "")

def get_destinations_config():
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                return cfg.get("destinations", {})
        except Exception:
            pass
    return {"youtube": True, "instagram": False, "facebook": False}

def record_multi_platform_history(primary_id: str, title: str, topic: str, video_path: str, platforms_status: dict):
    time_str = datetime.datetime.now(IST).strftime("%Y-%m-%d %I:%M %p IST")
    entry = {
        "id": primary_id,
        "title": title,
        "topic": topic,
        "uploaded_at_ist": time_str,
        "video_path": str(video_path),
        "platforms": platforms_status
    }
    history = []
    if HISTORY_FILE.exists():
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception:
            history = []

    # Update if already exists, else insert at top
    found = False
    for i, h in enumerate(history):
        if h.get("id") == primary_id:
            history[i] = entry
            found = True
            break
    if not found:
        history.insert(0, entry)

    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)
    return entry

def get_or_resolve_instagram_account_id(token: str) -> str:
    """Auto-resolve Instagram Business/Creator Account ID linked to the Facebook Page."""
    cached_id = os.getenv("INSTAGRAM_ACCOUNT_ID", "").strip()
    if cached_id:
        return cached_id
        
    fb_id = os.getenv("FACEBOOK_PAGE_ID", "61596608284130")
    if not token or not fb_id:
        return ""
        
    try:
        url = f"https://graph.facebook.com/v21.0/{fb_id}?fields=instagram_business_account&access_token={token}"
        r = requests.get(url, timeout=15)
        data = r.json()
        ig_obj = data.get("instagram_business_account")
        if ig_obj and "id" in ig_obj:
            resolved_id = str(ig_obj["id"])
            print(f"[+] Successfully resolved linked Instagram Account ID: {resolved_id}")
            # Cache in current process
            os.environ["INSTAGRAM_ACCOUNT_ID"] = resolved_id
            return resolved_id
        else:
            print(f"[!] Could not find linked Instagram Account on Facebook Page {fb_id}: {data}")
    except Exception as e:
        print(f"[-] Error querying linked Instagram ID: {e}")
    return ""

def upload_to_instagram_reels(video_path: str, caption: str):
    """Publish vertical 9:16 video to Instagram Reels via Meta Graph API (Resumable Binary Upload)."""
    token = os.getenv("META_ACCESS_TOKEN", "").strip()
    # Same stop as the hub and the autopilot, on the token used below.
    from preflight import require_meta
    require_meta(where="instagram reels", token=token)
    if not token:
        print("[!] Instagram upload skipped: META_ACCESS_TOKEN not set.")
        return None
        
    ig_id = get_or_resolve_instagram_account_id(token)
    if not ig_id:
        print("[!] Instagram upload skipped: Could not resolve INSTAGRAM_ACCOUNT_ID.")
        return None

    print(f"[*] Initializing Instagram Reels upload for {ig_id}...")
    try:
        # Step 1: Initialize Resumable Container
        init_url = f"https://graph.facebook.com/v21.0/{ig_id}/media"
        init_payload = {
            "upload_type": "resumable",
            "media_type": "REELS",
            "caption": caption,
            "share_to_feed": "true",
            "access_token": token
        }
        res = requests.post(init_url, data=init_payload, timeout=30)
        res_data = res.json()
        if "id" not in res_data:
            print(f"[-] Instagram Media creation failed: {res_data}")
            return None

        creation_id = res_data["id"]
        upload_uri = res_data.get("uri")
        file_size = os.path.getsize(video_path)
        print(f"[+] Instagram container created: {creation_id}. Uploading binary video ({file_size / (1024*1024):.2f} MB)...")

        # Step 2: Upload Binary Bytes to rupload.facebook.com
        if upload_uri:
            with open(video_path, "rb") as f:
                headers = {
                    "Authorization": f"OAuth {token}",
                    "offset": "0",
                    "file_size": str(file_size),
                    "Content-Type": "video/mp4"
                }
                upload_res = requests.post(upload_uri, data=f, headers=headers, timeout=120)
                if upload_res.status_code not in (200, 201):
                    print(f"[-] Instagram binary upload failed: HTTP {upload_res.status_code} - {upload_res.text}")
                    return None

        # Step 3: Wait / Poll for Media Container Processing to Complete
        print("[*] Waiting for Instagram to process video container...")
        for attempt in range(12): # poll up to 60 seconds
            time.sleep(5)
            status_url = f"https://graph.facebook.com/v21.0/{creation_id}?fields=status_code,status&access_token={token}"
            s_res = requests.get(status_url, timeout=15)
            s_data = s_res.json()
            code = s_data.get("status_code", "").upper()
            if code == "FINISHED":
                print("[+] Instagram video processing FINISHED!")
                break
            elif code == "ERROR":
                print(f"[-] Instagram processing ERROR: {s_data}")
                return None
            else:
                print(f"    Container status: {code}... waiting...")

        # Step 4: Publish Container
        publish_url = f"https://graph.facebook.com/v21.0/{ig_id}/media_publish"
        pub_res = requests.post(publish_url, data={
            "creation_id": creation_id,
            "access_token": token
        }, timeout=30)
        pub_data = pub_res.json()

        if "id" in pub_data:
            post_id = pub_data["id"]
            print(f"✅ Published to Instagram Reels! Post ID: {post_id}")
            return post_id
        else:
            print(f"[-] Instagram media_publish failed: {pub_data}")
    except Exception as e:
        print(f"[-] Instagram upload exception: {e}")
    return None

def upload_to_facebook_reels(video_path: str, description: str):
    """Publish vertical 9:16 video to Facebook Page Reels via Meta Graph API."""
    token = os.getenv("META_ACCESS_TOKEN", META_ACCESS_TOKEN)
    fb_id = os.getenv("FACEBOOK_PAGE_ID", FACEBOOK_PAGE_ID)
    # Same stop as the hub and the autopilot, on the token used below.
    from preflight import require_meta
    require_meta(where="facebook reels", token=token)
    if not token or not fb_id:
        print("[!] Facebook Reels upload skipped: META_ACCESS_TOKEN or FACEBOOK_PAGE_ID not set.")
        return None

    print("[*] Uploading to Facebook Reels...")
    try:
        init_url = f"https://graph.facebook.com/v21.0/{fb_id}/video_reels"
        init_payload = {"upload_phase": "start", "access_token": token}
        r = requests.post(init_url, data=init_payload, timeout=30)
        init_data = r.json()

        if "video_id" not in init_data:
            print(f"[-] Facebook Reels start failed: {init_data}")
            return None

        video_id = init_data["video_id"]
        upload_url = init_data.get("upload_url")
        file_size = os.path.getsize(video_path)

        with open(video_path, "rb") as f:
            headers = {
                "Authorization": f"OAuth {token}",
                "offset": "0",
                "file_size": str(file_size)
            }
            requests.post(upload_url, data=f, headers=headers, timeout=60)

        finish_url = f"https://graph.facebook.com/v21.0/{fb_id}/video_reels"
        finish_payload = {
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": description,
            "access_token": token
        }
        finish_res = requests.post(finish_url, data=finish_payload, timeout=30)
        finish_data = finish_res.json()
        if finish_data.get("success"):
            print(f"✅ Published to Facebook Reels! Video ID: {video_id}")
            return video_id
    except Exception as e:
        print(f"[-] Facebook upload exception: {e}")
    return None

def publish_to_all_platforms(video_path: str, title: str, description: str, tags: list, topic: str):
    """Dispatch video simultaneously to all enabled platforms and track per-platform status."""
    destinations = get_destinations_config()
    results = {}
    platforms_status = {
        "youtube": {"status": "pending", "url": None, "id": None},
        "instagram": {"status": "pending", "url": None, "id": None},
        "facebook": {"status": "pending", "url": None, "id": None}
    }

    # 1. YouTube Shorts
    if destinations.get("youtube", True):
        from pipeline import upload_to_youtube
        try:
            yt_res = upload_to_youtube(video_path, title, description, tags)
            vid_id = yt_res.get("id")
            results["youtube"] = {"id": vid_id, "url": f"https://youtube.com/shorts/{vid_id}"}
            platforms_status["youtube"] = {"status": "uploaded", "url": f"https://youtube.com/shorts/{vid_id}", "id": vid_id}
        except Exception as e:
            platforms_status["youtube"] = {"status": "failed", "error": str(e), "url": None, "id": None}

    # 2. Instagram Reels
    if destinations.get("instagram", False):
        caption = f"{title}\n\n{description}\n\n#TinyTunesWorld #KidsSongs #Reels #NurseryRhymes"
        ig_id = upload_to_instagram_reels(video_path, caption)
        if ig_id:
            results["instagram"] = {"id": ig_id, "url": f"https://www.instagram.com/reel/{ig_id}"}
            platforms_status["instagram"] = {"status": "uploaded", "url": f"https://www.instagram.com/reel/{ig_id}", "id": ig_id}
        else:
            platforms_status["instagram"] = {"status": "failed", "url": None, "id": None}

    # 3. Facebook Reels
    if destinations.get("facebook", False):
        fb_desc = f"{title}\n\n{description}"
        fb_id = upload_to_facebook_reels(video_path, fb_desc)
        if fb_id:
            results["facebook"] = {"id": fb_id, "url": f"https://www.facebook.com/reel/{fb_id}"}
            platforms_status["facebook"] = {"status": "uploaded", "url": f"https://www.facebook.com/reel/{fb_id}", "id": fb_id}
        else:
            platforms_status["facebook"] = {"status": "failed", "url": None, "id": None}

    primary_id = results.get("youtube", {}).get("id") or f"short_{int(time.time())}"
    record_multi_platform_history(primary_id, title, topic, video_path, platforms_status)
    return results

def retry_single_platform_upload(history_id: str, platform: str):
    """Retry uploading an existing processed Short to a specific platform."""
    if not HISTORY_FILE.exists():
        return False, "History file not found"

    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        history = json.load(f)

    target_entry = None
    target_idx = -1
    for i, h in enumerate(history):
        if h.get("id") == history_id:
            target_entry = h
            target_idx = i
            break

    if not target_entry:
        return False, f"Video {history_id} not found in history"

    video_path = target_entry.get("video_path")
    if not video_path or not os.path.exists(video_path):
        # Search output directory fallback
        matched = list(Path(video_path).parent.glob(f"*{history_id}*.mp4")) if video_path else []
        if matched:
            video_path = str(matched[0])
        else:
            return False, f"Video file no longer on VPS disk at: {video_path}"

    title = target_entry.get("title", "Tiny Tunes World Rhyme")
    desc = f"{title}\n\nSing and dance along with Tiny Tunes World! 🦕🎶 #TinyTunesWorld #Shorts #KidsSongs"
    target_entry.setdefault("platforms", {})

    if platform == "youtube":
        from pipeline import upload_to_youtube
        try:
            res = upload_to_youtube(video_path, title, desc, ["Tiny Tunes World", "nursery rhymes"])
            vid_id = res.get("id")
            target_entry["platforms"]["youtube"] = {"status": "uploaded", "url": f"https://youtube.com/shorts/{vid_id}", "id": vid_id}
        except Exception as e:
            return False, str(e)

    elif platform == "instagram":
        caption = f"{title}\n\n{desc}\n\n#TinyTunesWorld #KidsSongs #Reels"
        ig_id = upload_to_instagram_reels(video_path, caption)
        if ig_id:
            target_entry["platforms"]["instagram"] = {"status": "uploaded", "url": f"https://www.instagram.com/reel/{ig_id}", "id": ig_id}
        else:
            return False, "Instagram upload failed. Check Meta credentials."

    elif platform == "facebook":
        fb_id = upload_to_facebook_reels(video_path, desc)
        if fb_id:
            target_entry["platforms"]["facebook"] = {"status": "uploaded", "url": f"https://www.facebook.com/reel/{fb_id}", "id": fb_id}
        else:
            return False, "Facebook upload failed. Check Meta credentials."

    history[target_idx] = target_entry
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)

    return True, f"Successfully uploaded to {platform.capitalize()}!"
