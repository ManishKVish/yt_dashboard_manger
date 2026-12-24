import os
import sys
import time
import requests
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
load_dotenv(BASE_DIR / ".env")

TEMP_DIR = BASE_DIR / "temp"
REPLICATE_TOKEN = os.getenv("REPLICATE_API_TOKEN")

lyrics = """##
The puppy dog is barking, woof-woof-woof!
The fluffy cat is purring, meow-meow-meow!
The big gray elephant trumpets loud and clear!
The golden baby lion roars with cheer!

Woof-woof, meow-meow, trumpet, roar!
Tiny Tunes World loves animals more!
##"""

ref_file = TEMP_DIR / "minimax_sung_vehicles_full.mp3"
if not ref_file.exists():
    ref_file = BASE_DIR / "output" / "tinytunes_5_baa_black_sheep_remastered.mp4"

headers = {"Authorization": f"Token {REPLICATE_TOKEN}", "Content-Type": "application/json"}

print(f"Uploading style reference {ref_file.name} to Replicate...")
with open(ref_file, "rb") as f:
    up_r = requests.post(
        "https://api.replicate.com/v1/files",
        headers={"Authorization": f"Token {REPLICATE_TOKEN}"},
        files={"content": (ref_file.name, f, "audio/mpeg")}
    ).json()

ref_url = up_r.get("urls", {}).get("get") or up_r.get("url")
print(f"Uploaded ref URL: {ref_url[:60]}...")

print("Calling Minimax Music-01...")
pred_r = requests.post(
    "https://api.replicate.com/v1/models/minimax/music-01/predictions",
    headers=headers,
    json={"input": {"lyrics": lyrics, "song_file": ref_url}}
).json()

pred_id = pred_r.get("id")
print(f"Job ID: {pred_id}")

out_mp3 = TEMP_DIR / "minimax_sung_animals_master.mp3"
for attempt in range(40):
    time.sleep(5)
    st = requests.get(f"https://api.replicate.com/v1/predictions/{pred_id}", headers=headers).json()
    status = st.get("status")
    print(f"Status [{attempt+1}/40]: {status}")
    if status == "succeeded":
        audio_url = st["output"]
        if isinstance(audio_url, list):
            audio_url = audio_url[0]
        audio_bytes = requests.get(audio_url, timeout=60).content
        with open(out_mp3, "wb") as f:
            f.write(audio_bytes)
        print(f"✅ Success! Saved {out_mp3.name} ({len(audio_bytes)} bytes)")
        break
    if status in ["failed", "canceled"]:
        print(f"✗ Failed: {st.get('error')}")
        break
