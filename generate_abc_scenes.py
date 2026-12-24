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

scenes = [
    {
        "file": CACHE_DIR / "abc_scene1.jpg",
        "prompt": (
            "Pixar 3D Disney animation, cute cheerful cartoon letter A character smiling with big shiny eyes, "
            "standing next to a glossy red apple with cute eyes and a friendly smile, inside a magical colorful fairytale kindergarten, "
            "vibrant soft morning lighting, magical sparkles, 3D character design, flawless Disney Pixar aesthetic, 9:16 vertical"
        )
    },
    {
        "file": CACHE_DIR / "abc_scene2.jpg",
        "prompt": (
            "Pixar 3D Disney animation, cute cartoon letter B character waving happily with big expressive eyes, "
            "standing next to a colorful bouncy beach ball with yellow stars, whimsical sunny playroom, vibrant pastel colors, "
            "3D character design, flawless Disney Pixar aesthetic, 9:16 vertical"
        )
    },
    {
        "file": CACHE_DIR / "abc_scene3.jpg",
        "prompt": (
            "Pixar 3D Disney animation, cute cartoon letter C character smiling warmly, "
            "sitting next to an adorable fluffy little cartoon kitten with big blue eyes wearing a tiny red ribbon, "
            "lush green sunny fairytale garden with blooming flowers, glowing warm sunlight, 3D Disney Pixar aesthetic, 9:16 vertical"
        )
    },
    {
        "file": CACHE_DIR / "abc_scene4.jpg",
        "prompt": (
            "Pixar 3D Disney animation, cute cartoon letter D character celebrating happily with an adorable smiling puppy dog, "
            "colorful falling confetti, cheerful magical fairytale playground with castle towers, sunny joyful atmosphere, "
            "3D Disney Pixar aesthetic, 9:16 vertical"
        )
    }
]

model_str = "black-forest-labs/flux-schnell:c846a69991daf4c0e5d016514849d14ee5b2e6846ce6b9d6f21369e564cfe51e"

print("Starting generation of 4 ABC Pixar scenes with Flux Schnell...")
for i, sc in enumerate(scenes, 1):
    dest = sc["file"]
    if dest.exists() and dest.stat().st_size > 50000:
        print(f"[{i}/4] Scene already exists: {dest.name}")
        continue
    time.sleep(10)
    print(f"[{i}/4] Generating {dest.name}...")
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

print("All 4 ABC scenes generated successfully!")
