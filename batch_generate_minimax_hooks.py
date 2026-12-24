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

jobs = [
    {
        "name": "Vehicles",
        "img": CACHE_DIR / "vehicle_scene1.jpg",
        "out": TEMP_DIR / "minimax_vehicle_hook.mp4",
        "prompt": (
            "Pixar 3D Disney animation, cute cheerful cartoon Fire Truck smiling warmly and blinking happily with big friendly eyes on windshield, "
            "flashing soft cheerful yellow and red lights, driving smoothly forward on a sunny cobblestone fairytale street, "
            "flawless Disney Pixar character motion, smooth cinematic animation"
        )
    },
    {
        "name": "Fruits",
        "img": CACHE_DIR / "fruit_scene1.jpg",
        "out": TEMP_DIR / "minimax_fruit_hook.mp4",
        "prompt": (
            "Pixar 3D Disney animation, cute cheerful cartoon Yellow Banana smiling warmly with rosy cheeks, "
            "waving happily with both cartoon hands, gently bouncing and swaying cheerfully on a sunny wooden picnic table, "
            "sparkling sunlight, flawless Disney Pixar character motion, smooth cinematic animation"
        )
    },
    {
        "name": "Numbers",
        "img": CACHE_DIR / "number_scene1.jpg",
        "out": TEMP_DIR / "minimax_number_hook.mp4",
        "prompt": (
            "Pixar 3D Disney animation, cute cheerful cartoon Number One character smiling and dancing happily with big expressive eyes, "
            "waving cheerful hands next to a cute smiling baby dinosaur mascot, sunny morning nursery, "
            "flawless Disney Pixar character motion, smooth cinematic animation"
        )
    }
]

print("=== STARTING SEQUENTIAL MINIMAX VIDEO-01 GENERATION ===")
for j in jobs:
    dest = j["out"]
    img_path = j["img"]
    name = j["name"]
    
    if dest.exists() and dest.stat().st_size > 100000:
        print(f"[*] {name} hook already exists: {dest.name} ({dest.stat().st_size} bytes)")
        continue
    
    while not img_path.exists():
        print(f"Waiting for {img_path.name} to finish generating...")
        time.sleep(10)

    print(f"\n[*] Uploading {img_path.name} to Replicate for {name}...")
    uploaded_file = client.files.create(img_path)
    img_url = uploaded_file.urls["get"]
    print(f"  Uploaded: {img_url}")

    print(f"[*] Submitting {name} to Minimax Video-01...")
    prediction = client.predictions.create(
        model="minimax/video-01",
        input={
            "prompt": j["prompt"],
            "first_frame_image": img_url,
            "prompt_optimizer": True
        }
    )
    print(f"  Created prediction ID: {prediction.id}")

    for attempt in range(40):
        time.sleep(8)
        prediction.reload()
        print(f"  [{attempt+1}] Status: {prediction.status}")
        if prediction.status == "succeeded":
            out = prediction.output
            url = out[0] if isinstance(out, list) else str(out)
            print(f"  🎉 Succeeded! Downloading {dest.name}...")
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req) as resp, open(dest, "wb") as vf:
                vf.write(resp.read())
            print(f"  ✅ Downloaded {dest.name} ({dest.stat().st_size} bytes)")
            time.sleep(10) # Brief pause before next job
            break
        elif prediction.status in ("failed", "canceled"):
            print(f"  ❌ Prediction failed for {name}: {prediction.error}")
            sys.exit(1)

print("\n🎉 ALL 3 MINIMAX HOOKS GENERATED SUCCESSFULLY!")
