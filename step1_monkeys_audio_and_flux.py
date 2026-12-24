import os
import sys
import time
import ssl
import urllib.request
import subprocess
from pathlib import Path
from dotenv import load_dotenv
import replicate

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
load_dotenv(BASE_DIR / ".env")

TEMP_DIR = BASE_DIR / "temp"
CACHE_DIR = BASE_DIR / "cache" / "topic_images"
TEMP_DIR.mkdir(exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# 1. Master Audio (24.5s, -16 LUFS)
src_audio = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\monkeys_audio.aac")
out_audio = TEMP_DIR / "monkeys_mastered_audio.aac"

print("[1] Mastering Five Little Monkeys audio (24.5s)...")
cmd_audio = [
    "ffmpeg", "-y",
    "-t", "24.5",
    "-i", str(src_audio),
    "-af", "afade=t=in:ss=0:d=0.2,afade=t=out:st=23.5:d=1.0,loudnorm=I=-16:TP=-1.5:LRA=10",
    "-c:a", "aac", "-b:a", "192k",
    str(out_audio)
]
subprocess.run(cmd_audio, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"✅ Audio ready: {out_audio} ({out_audio.stat().st_size} bytes)")

# 2. Generate 4 Pixar 3D Scenes via Flux Schnell
scenes = [
    (
        "monkeys_scene1.jpg",
        "3D Disney Pixar character render of cute joyful toddler monkey jumping high on a colorful bouncy bed, big sparkling brown eyes and cheerful open smile, colorful bedroom, flying soft white feathers, bright sunny cartoon lighting, vertical 9:16 portrait"
    ),
    (
        "monkeys_scene2.jpg",
        "3D Disney Pixar character render of cute silly toddler monkey comically tumbling onto a soft colorful bedroom rug, touching his forehead with funny surprised cartoon face, cozy bedroom, vertical 9:16 portrait"
    ),
    (
        "monkeys_scene3.jpg",
        "3D Disney Pixar character render of loving caring Mama Monkey wearing a cute pink polka-dot dress holding a retro red telephone receiver, expressive concerned facial expression, colorful cartoon living room, vertical 9:16 portrait"
    ),
    (
        "monkeys_scene4.jpg",
        "3D Disney Pixar character render of friendly wise Doctor Owl with round spectacles and stethoscope playfully shaking his feather finger saying no more jumping, colorful playful pediatric clinic, bright happy lighting, vertical 9:16 portrait"
    )
]

ctx = ssl._create_unverified_context()
print("\n[2] Generating 4 Pixar 3D scenes with Flux Schnell...")
for idx, (filename, prompt) in enumerate(scenes):
    dest = CACHE_DIR / filename
    if dest.exists() and dest.stat().st_size > 50000:
        print(f"[*] Already exists ({idx+1}/4): {filename}")
        continue
    time.sleep(8)
    print(f"[*] Generating ({idx+1}/4): {filename}...")
    try:
        output = replicate.run(
            "black-forest-labs/flux-schnell:c846a69991daf4c0e5d016514849d14ee5b2e6846ce6b9d6f21369e564cfe51e",
            input={
                "prompt": prompt,
                "aspect_ratio": "9:16",
                "output_format": "jpg",
                "output_quality": 92
            }
        )
        img_url = str(output[0]) if isinstance(output, list) else str(output)
        req = urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, context=ctx) as resp, open(dest, "wb") as f:
            f.write(resp.read())
        print(f"✅ Saved {filename} ({dest.stat().st_size} bytes)")
    except Exception as e:
        print(f"❌ Error generating {filename}: {e}")

print("Step 1 & 2 Complete!")
