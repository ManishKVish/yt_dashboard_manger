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
TEMP_DIR.mkdir(exist_ok=True)

token = os.getenv("REPLICATE_API_TOKEN", "")
client = replicate.Client(api_token=token)

scene1_img = CACHE_DIR / "abc_scene1.jpg"
out_video = TEMP_DIR / "minimax_abc_hook.mp4"

print(f"Uploading {scene1_img.name} to Replicate...")
uploaded_file = client.files.create(scene1_img)
img_url = uploaded_file.urls["get"]
print(f"Uploaded scene1 image: {img_url}")

prompt = (
    "Pixar 3D Disney character animation, cute cheerful cartoon apple smiling warmly and blinking happily with big expressive eyes, "
    "gently swaying and bouncing cheerfully with cute little leaf, sunny morning fairytale kindergarten, sparkling soft light, "
    "flawless Disney Pixar character motion, smooth cinematic animation"
)

prediction = client.predictions.create(
    model="minimax/video-01",
    input={
        "prompt": prompt,
        "first_frame_image": img_url,
        "prompt_optimizer": True
    }
)
print(f"Created prediction ID: {prediction.id}")

for attempt in range(40):
    time.sleep(8)
    prediction.reload()
    print(f"[{attempt+1}] Status: {prediction.status}")
    if prediction.status == "succeeded":
        out = prediction.output
        url = out[0] if isinstance(out, list) else str(out)
        print(f"Succeeded! Downloading: {url}")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req) as resp, open(out_video, "wb") as vf:
            vf.write(resp.read())
        print(f"Downloaded Minimax Hook Video: {out_video} ({out_video.stat().st_size} bytes)")
        break
    elif prediction.status in ("failed", "canceled"):
        print(f"Failed: {prediction.error}")
        sys.exit(1)

print("Minimax hook generation complete!")
