import os
import sys
import time
import urllib.request
import ssl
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

# ----------------------------------------------------------------------
# 1. AUDIO MASTERING
# ----------------------------------------------------------------------
raw_audio = TEMP_DIR / "london_bridge_raw.mp3"
soft_audio = TEMP_DIR / "soft_audio_17.aac"

print("[1] Mastering soft toddler audio (25.0s, -18 LUFS)...")
cmd_audio = [
    "ffmpeg", "-y",
    "-ss", "00:00:02.0",
    "-to", "00:00:27.0",
    "-i", str(raw_audio),
    "-af", "lowpass=f=9200,equalizer=f=350:t=q:w=1.2:g=2.5,equalizer=f=3200:t=q:w=1.5:g=-2.5,afade=t=in:ss=0:d=0.8,afade=t=out:st=23.5:d=1.5,loudnorm=I=-18:TP=-2.0:LRA=10",
    "-c:a", "aac", "-b:a", "192k",
    str(soft_audio)
]
subprocess.run(cmd_audio, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"✅ Soft audio ready: {soft_audio} ({soft_audio.stat().st_size} bytes)")

# ----------------------------------------------------------------------
# 2. FLUX SCHNELL 3D SCENE GENERATION
# ----------------------------------------------------------------------
ctx = ssl._create_unverified_context()
scenes = [
    (
        "london_scene1.jpg",
        "Pixar 3D animation style, adorable toddler princess My Fair Lady with sweet rosy cheeks and sparkling eyes in a cute pastel pink and gold royal gown with tiny golden crown, standing on an enchanting magical castle stone bridge over a sparkling blue river, vibrant storybook flowers, soft warm cinematic lighting, ultra detailed, vertical 9:16 portrait"
    ),
    (
        "london_scene2.jpg",
        "Pixar 3D animation style, friendly cute fairytale animal guards and cheerful smiling children joyfully rebuilding a storybook bridge with shiny golden iron bars and toy blocks, laughing expressions, bright morning sunshine, Disney Pixar 3D aesthetic, vertical 9:16 portrait"
    ),
    (
        "london_scene3.jpg",
        "Pixar 3D animation style, joyful children and cute fluffy royal puppy skipping and dancing across the sturdy restored stone bridge, colorful royal flags fluttering in breeze, sparkling river and castle in background, warm Disney Pixar aesthetic, vertical 9:16 portrait"
    ),
    (
        "london_scene4.jpg",
        "Pixar 3D animation style, breathtaking golden sunset panorama over fairytale castle bridge and kingdom, toddler princess waving cheerfully goodbye with sweet smile, warm magical golden sunset glow, floating glowing sparkles, Disney Pixar 3D aesthetic, vertical 9:16 portrait"
    )
]

print("\n[2] Generating 4 Pixar 3D scenes with Flux Schnell...")
for idx, (filename, prompt) in enumerate(scenes):
    dest = CACHE_DIR / filename
    if dest.exists() and dest.stat().st_size > 50000:
        print(f"[*] Already exists ({idx+1}/4): {filename}")
        continue
    time.sleep(10)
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
    time.sleep(5)

print("\nStep 1 & 2 Completed Successfully!")
