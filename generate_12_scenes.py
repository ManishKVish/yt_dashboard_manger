import os
import time
import urllib.request
import ssl
import replicate
from dotenv import load_dotenv

load_dotenv(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\.env")
ctx = ssl._create_unverified_context()
out_dir = r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\cache\topic_images"

all_scenes = [
    # Topic 14: Mary Had a Little Lamb
    ("mary_scene1.jpg", "Pixar 3D animation style, adorable toddler girl Mary with rosy cheeks and sweet smile in a cute pink dress, hugging an ultra-cute fluffy white baby lamb with big sparkling black eyes, standing on a sunny vibrant green meadow with yellow daisies, warm soft cinematic sunlight, vertical 9:16 portrait"),
    ("mary_scene2.jpg", "Pixar 3D animation style, joyful toddler girl Mary and her fluffy white baby lamb skipping happily along a picturesque countryside dirt path, butterflies fluttering, blooming wildflowers, bright morning light, 3d render, vertical 9:16 portrait"),
    ("mary_scene3.jpg", "Pixar 3D animation style, the fluffy cute baby lamb playfully peeking inside a charming wooden red schoolhouse doorway, school desks, warm ambient lighting, expressive funny cute facial expression, vertical 9:16 portrait"),
    ("mary_scene4.jpg", "Pixar 3D animation style, wide fairytale golden sunset meadow, Mary and her white lamb sitting together peacefully in the golden grass, soft pastel pink sunset clouds, magical dreamy atmosphere, vertical 9:16 portrait"),

    # Topic 15: Jack and Jill
    ("jack_scene1.jpg", "Pixar 3D animation style, two adorable toddler siblings Jack and Jill in cute blue and yellow overalls climbing up a gentle lush green hill holding a shiny silver water bucket, cheerful smiling faces, blue sky, vertical 9:16 portrait"),
    ("jack_scene2.jpg", "Pixar 3D animation style, Jack and Jill at the top of the green hill beside a charming stone wishing well, splashing crystal water into their bucket, joyful laughter, warm morning sunbeams, vertical 9:16 portrait"),
    ("jack_scene3.jpg", "Pixar 3D animation style, cute cartoon gentle tumble down the soft clover grassy hill, water splashing in sparkling rainbow drops, playful laughing expressions, safe and cheerful, vertical 9:16 portrait"),
    ("jack_scene4.jpg", "Pixar 3D animation style, Jack and Jill sitting happily together at the bottom of the sunny hill holding hands, smiling cheerfully at the camera with cute band-aid on forehead, vibrant Disney Pixar aesthetic, vertical 9:16 portrait"),

    # Topic 16: Rain Rain Go Away
    ("rain_scene1.jpg", "Pixar 3D animation style, adorable toddler boy in a bright yellow raincoat and cute green frog boots holding a big colorful rainbow umbrella in gentle spring rain, sparkling raindrops splashing, vibrant colors, vertical 9:16 portrait"),
    ("rain_scene2.jpg", "Pixar 3D animation style, toddler in raincoat looking up at soft grey rainclouds, waving his little hand politely saying go away, cute robin bird under a leaf, charming cozy atmosphere, vertical 9:16 portrait"),
    ("rain_scene3.jpg", "Pixar 3D animation style, radiant golden sunbeams breaking through parting rainclouds, a breathtaking vibrant rainbow appearing across the clear blue sky, sparkling water reflections, vertical 9:16 portrait"),
    ("rain_scene4.jpg", "Pixar 3D animation style, joyful toddler boy jumping happily in a shallow sunny puddle without umbrella, bright sunshine, blooming spring flowers, warm golden happiness, vertical 9:16 portrait")
]

for idx, (filename, prompt) in enumerate(all_scenes):
    dest = os.path.join(out_dir, filename)
    if os.path.exists(dest) and os.path.getsize(dest) > 50000:
        print(f"[*] Already exists ({idx+1}/{len(all_scenes)}): {filename}", flush=True)
        continue
    print(f"[*] Generating ({idx+1}/{len(all_scenes)}): {filename}...", flush=True)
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
        print(f"[+] Saved {filename} ({os.path.getsize(dest)} bytes)", flush=True)
    except Exception as e:
        print(f"[!] Error on {filename}: {e}", flush=True)
    time.sleep(10)

print("All 12 scenes processed!", flush=True)
