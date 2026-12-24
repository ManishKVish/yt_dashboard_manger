import os
import sys
import time
import urllib.request
from pathlib import Path
from dotenv import load_dotenv
import replicate

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
load_dotenv(BASE_DIR / ".env")

TEMP_DIR = BASE_DIR / "temp"
CACHE_DIR = BASE_DIR / "cache" / "topic_images"

token = os.getenv("REPLICATE_API_TOKEN", "")
client = replicate.Client(api_token=token)

scene1_img = CACHE_DIR / "london_scene1.jpg"
out_video = TEMP_DIR / "minimax_london_hook.mp4"

if out_video.exists() and out_video.stat().st_size > 500000:
    print(f"[*] Minimax video already exists: {out_video} ({out_video.stat().st_size} bytes)")
    sys.exit(0)

if not scene1_img.exists():
    print(f"❌ Error: {scene1_img} does not exist yet!")
    sys.exit(1)

print(f"[*] Submitting {scene1_img.name} to Minimax Video-01 on Replicate...")
prompt = (
    "Pixar 3D animation style, adorable toddler princess My Fair Lady smiling warmly and dancing cheerfully on a magical castle bridge, "
    "waving both her cute hands happily at the camera, glowing golden crown, dress swaying gently in the river breeze, sparkling river reflections, "
    "flawless Pixar character animation, vibrant Disney aesthetic, smooth cinematic motion, high quality"
)

print(f"[*] Uploading {scene1_img.name} to Replicate...")
uploaded_file = client.files.create(scene1_img)
img_url = uploaded_file.urls["get"]
print(f"[*] File uploaded: {img_url}")

prediction = client.predictions.create(
    model="minimax/video-01",
    input={
        "prompt": prompt,
        "first_frame_image": img_url,
        "prompt_optimizer": True
    }
)

print(f"[*] Minimax Prediction created! ID: {prediction.id}")
print("[*] Polling prediction status (usually takes 1.5 - 2.5 minutes)...")

for attempt in range(40):
    time.sleep(8)
    prediction.reload()
    print(f"[{attempt+1}] Status: {prediction.status}")
    if prediction.status == "succeeded":
        out = prediction.output
        url = out[0] if isinstance(out, list) else str(out)
        print(f"🎉 Minimax Video generation succeeded! Downloading: {url}")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req) as resp, open(out_video, "wb") as vf:
            vf.write(resp.read())
        print(f"✅ Downloaded Minimax Hook Video: {out_video} ({out_video.stat().st_size} bytes)")
        break
    elif prediction.status in ("failed", "canceled"):
        print(f"❌ Minimax prediction failed: {prediction.error}")
        sys.exit(1)

if not out_video.exists() or out_video.stat().st_size < 50000:
    print("❌ Failed: Output video was not created.")
    sys.exit(1)

print("Minimax Hook Video Generation Complete!")
