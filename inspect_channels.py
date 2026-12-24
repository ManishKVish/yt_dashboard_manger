import os
import sys
import json
import urllib.request
import ssl
import re
import requests
from dotenv import load_dotenv

BASE_DIR = r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"
load_dotenv(os.path.join(BASE_DIR, ".env"))

ctx = ssl._create_unverified_context()

print("="*60)
print("1. INSPECTING YOUTUBE CHANNEL (@tinytunesworld)")
print("="*60)
try:
    req = urllib.request.Request("https://www.youtube.com/@tinytunesworld", headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, context=ctx).read().decode("utf-8")
    
    title_m = re.search(r"<title>(.*?)</title>", html)
    desc_m = re.search(r'"description":"(.*?)"', html)
    sub_m = re.search(r'"subscriberCountText":{"accessibility":{"accessibilityData":{"label":"(.*?)"}}', html)
    vid_count_m = re.search(r'"videosCountText":{"runs":\[{"text":"(.*?)"}', html)
    
    print("Channel Name / Title:", title_m.group(1) if title_m else "N/A")
    print("Subscriber Count:", sub_m.group(1) if sub_m else "Hidden/Zero")
    print("Video Count:", vid_count_m.group(1) if vid_count_m else "N/A")
    if desc_m:
        print("Channel Description:", desc_m.group(1).encode('utf-8').decode('unicode_escape')[:250])
    else:
        print("Channel Description: None / Empty")
except Exception as e:
    print("Error querying YouTube:", e)

print("\n" + "="*60)
print("2. INSPECTING INSTAGRAM ACCOUNT (tiny_tunes_world_official)")
print("="*60)
try:
    meta_tok = os.environ.get("META_ACCESS_TOKEN", "")
    ig_id = os.environ.get("INSTAGRAM_ACCOUNT_ID", "17841468458303215")
    
    url = f"https://graph.facebook.com/v21.0/{ig_id}"
    params = {
        "fields": "id,username,name,biography,website,followers_count,follows_count,media_count,profile_picture_url",
        "access_token": meta_tok
    }
    r = requests.get(url, params=params)
    ig_data = r.json()
    print("Username:", ig_data.get("username"))
    print("Display Name:", ig_data.get("name"))
    print("Followers Count:", ig_data.get("followers_count"))
    print("Following Count:", ig_data.get("follows_count"))
    print("Media Count:", ig_data.get("media_count"))
    print("Biography:\n", ig_data.get("biography"))
    print("Website Link:", ig_data.get("website"))
except Exception as e:
    print("Error querying Instagram:", e)

print("\n" + "="*60)
print("3. INSPECTING FACEBOOK PAGE (Tiny Tunes World)")
print("="*60)
try:
    meta_tok = os.environ.get("META_ACCESS_TOKEN", "")
    page_id = os.environ.get("FACEBOOK_PAGE_ID", "1441643909035205")
    
    url = f"https://graph.facebook.com/v21.0/{page_id}"
    params = {
        "fields": "id,name,username,about,description,category,followers_count,fan_count,link,website,phone,emails",
        "access_token": meta_tok
    }
    r = requests.get(url, params=params)
    fb_data = r.json()
    print("Page Name:", fb_data.get("name"))
    print("Username / Handle:", fb_data.get("username"))
    print("Category:", fb_data.get("category"))
    print("Followers (followers_count):", fb_data.get("followers_count"))
    print("Likes (fan_count):", fb_data.get("fan_count"))
    print("About Section:\n", fb_data.get("about"))
    print("Description:\n", fb_data.get("description"))
    print("Website Link:", fb_data.get("website"))
    print("Page Link:", fb_data.get("link"))
except Exception as e:
    print("Error querying Facebook:", e)
