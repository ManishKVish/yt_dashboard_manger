import os
import sys
import time
import urllib.request
from pathlib import Path
from dotenv import load_dotenv
import replicate

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
load_dotenv(BASE_DIR / ".env")

CACHE_DIR = BASE_DIR / "cache" / "topic_images"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

token = os.getenv("REPLICATE_API_TOKEN", "")
client = replicate.Client(api_token=token)

all_scenes = [
    # 1. VEHICLES
    {
        "file": CACHE_DIR / "vehicle_scene1.jpg",
        "prompt": "Pixar 3D Disney animation, cute cheerful cartoon Fire Truck with big friendly eyes on windshield and a happy smile, shining red paint, bright cobblestone fairytale town street, sunny morning light, 3D character design, flawless Disney Pixar aesthetic, 9:16 vertical"
    },
    {
        "file": CACHE_DIR / "vehicle_scene2.jpg",
        "prompt": "Pixar 3D Disney animation, cute cartoon Police Car with big expressive smiling eyes, friendly wave, glossy blue and white paint, fairytale town road with lush green trees, sunny day, 3D Disney Pixar aesthetic, 9:16 vertical"
    },
    {
        "file": CACHE_DIR / "vehicle_scene3.jpg",
        "prompt": "Pixar 3D Disney animation, cute cartoon Steam Train with cheerful happy face, puffing fluffy cotton-candy smoke, rolling on a magical rainbow track across lush fairytale hills, 3D Disney Pixar aesthetic, 9:16 vertical"
    },
    {
        "file": CACHE_DIR / "vehicle_scene4.jpg",
        "prompt": "Pixar 3D Disney animation, cute cartoon Airplane with friendly eyes, flying happily through fluffy golden and pink clouds over a magical fairytale castle, sunny sky, 3D Disney Pixar aesthetic, 9:16 vertical"
    },
    # 2. FRUITS
    {
        "file": CACHE_DIR / "fruit_scene1.jpg",
        "prompt": "Pixar 3D Disney animation, cute cheerful cartoon Yellow Banana character with big shiny eyes and rosy cheeks, smiling warmly and waving happily on a sunny wooden picnic table, 3D character design, flawless Disney Pixar aesthetic, 9:16 vertical"
    },
    {
        "file": CACHE_DIR / "fruit_scene2.jpg",
        "prompt": "Pixar 3D Disney animation, cute cheerful cartoon Orange character, round and juicy with friendly smiling eyes and a cute green leaf cap, lush green fairytale orchard, warm morning sunlight, 3D Disney Pixar aesthetic, 9:16 vertical"
    },
    {
        "file": CACHE_DIR / "fruit_scene3.jpg",
        "prompt": "Pixar 3D Disney animation, cute cheerful cartoon Strawberry character with rosy cheeks, smiling warmly with tiny green leaf crown, sunny fairytale garden with blooming flowers, 3D Disney Pixar aesthetic, 9:16 vertical"
    },
    {
        "file": CACHE_DIR / "fruit_scene4.jpg",
        "prompt": "Pixar 3D Disney animation, cute cheerful cartoon Watermelon slice character with a big joyful smile, celebrating with colorful falling confetti and sunny blue sky, 3D Disney Pixar aesthetic, 9:16 vertical"
    },
    # 3. NUMBERS
    {
        "file": CACHE_DIR / "number_scene1.jpg",
        "prompt": "Pixar 3D Disney animation, cute cheerful cartoon Number 1 character shaped like a friendly smiling toy, standing happily next to 1 adorable little baby green dinosaur mascot, magical sunny nursery, 3D character design, flawless Disney Pixar aesthetic, 9:16 vertical"
    },
    {
        "file": CACHE_DIR / "number_scene2.jpg",
        "prompt": "Pixar 3D Disney animation, cute cheerful cartoon Number 2 character waving happily next to 2 fluffy cute bouncing toy bunnies, sunny whimsical playroom, pastel colors, 3D Disney Pixar aesthetic, 9:16 vertical"
    },
    {
        "file": CACHE_DIR / "number_scene3.jpg",
        "prompt": "Pixar 3D Disney animation, cute cheerful cartoon Number 3 character smiling warmly next to 3 colorful floating star balloons, sunny fairytale kindergarten, 3D Disney Pixar aesthetic, 9:16 vertical"
    },
    {
        "file": CACHE_DIR / "number_scene4.jpg",
        "prompt": "Pixar 3D Disney animation, cute cheerful cartoon Numbers 4 and 5 characters celebrating together with falling confetti and sparkling magic stars, joyful kindergarten celebration, 3D Disney Pixar aesthetic, 9:16 vertical"
    }
]

model_str = "black-forest-labs/flux-schnell:c846a69991daf4c0e5d016514849d14ee5b2e6846ce6b9d6f21369e564cfe51e"

print(f"Total scenes to verify/generate: {len(all_scenes)}")
for i, sc in enumerate(all_scenes, 1):
    dest = sc["file"]
    if dest.exists() and dest.stat().st_size > 50000:
        print(f"[{i}/{len(all_scenes)}] Already exists: {dest.name}")
        continue
    
    print(f"[{i}/{len(all_scenes)}] Generating {dest.name}...")
    for retry in range(3):
        try:
            output = client.run(
                model_str,
                input={
                    "prompt": sc["prompt"],
                    "aspect_ratio": "9:16",
                    "output_format": "jpg",
                    "output_quality": 95
                }
            )
            url = output[0].url if hasattr(output[0], "url") else str(output[0])
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req) as resp, open(dest, "wb") as f:
                f.write(resp.read())
            print(f"✅ Downloaded {dest.name} ({dest.stat().st_size} bytes)")
            time.sleep(11) # Respect Replicate rate limit
            break
        except Exception as e:
            print(f"⚠️ Rate limit or error on {dest.name}: {e}. Retrying in 12s...")
            time.sleep(12)

print("All batch scenes generated successfully!")
