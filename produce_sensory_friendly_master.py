import os
import sys
import math
import random
import time
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
TEMP_DIR = BASE_DIR / "temp"
CACHE_DIR = BASE_DIR / "cache" / "topic_images"
OUTPUT_DIR = BASE_DIR / "output"
ASSETS_DIR = BASE_DIR / "assets"

TEMP_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

RAW_AUDIO = TEMP_DIR / "row_boat_raw.mp3"
SOFT_AUDIO = TEMP_DIR / "row_boat_soft_soothing.aac"
LOGO_FILE = ASSETS_DIR / "logo.jpg"
OUTPUT_VIDEO = OUTPUT_DIR / "PREVIEW_ONLY_row_row_boat_sensory_master.mp4"

print("[*] Starting Sensory-Friendly Master Pipeline (Soft Audio, Pure Smooth Zooms, Beautiful Pixar Visuals)...")
start_time = time.time()

# ==========================================
# 1. SOFT, SOOTHING AUDIO MASTERING
# ==========================================
print("[*] 1. Mastering soothing, velvet-soft toddler audio...")
af_filter = (
    "lowpass=f=9200,"
    "equalizer=f=350:t=q:w=1.2:g=2.5,"
    "equalizer=f=3200:t=q:w=1.5:g=-2.5,"
    "afade=t=in:ss=0:d=0.8,afade=t=out:st=24.5:d=1.5,"
    "loudnorm=I=-18:TP=-2.0:LRA=10"
)

cmd_audio = [
    "ffmpeg", "-y",
    "-ss", "00:00:01.5", "-to", "00:00:27.5",
    "-i", str(RAW_AUDIO),
    "-af", af_filter,
    "-c:a", "aac", "-b:a", "192k",
    str(SOFT_AUDIO)
]
subprocess.run(cmd_audio, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"[+] Soft soothing audio ready ({SOFT_AUDIO.stat().st_size} bytes)")

# ==========================================
# 2. PIXAR VISUAL POLISH & BLOOM
# ==========================================
print("[*] 2. Applying Pixar theatrical bloom & soft color grading to all 4 scenes...")
scene_names = ["row_scene1.jpg", "row_scene2.jpg", "row_scene3.jpg", "row_scene4.jpg"]
polished_scenes = []

for idx, name in enumerate(scene_names):
    src_file = CACHE_DIR / name
    out_file = TEMP_DIR / f"polished_scene_{idx+1}.jpg"

    img = Image.open(src_file).convert("RGB")
    # Soft diffuse bloom for magical fairy-tale lighting
    bloom = img.filter(ImageFilter.GaussianBlur(radius=10))
    polished = Image.blend(img, bloom, 0.12)

    # Velvet warm color harmony & gentle contrast
    polished = ImageEnhance.Color(polished).enhance(1.08)
    polished = ImageEnhance.Contrast(polished).enhance(1.04)

    polished.save(out_file, quality=96)
    polished_scenes.append(out_file)
    print(f"[+] Polished Scene {idx+1}: {out_file.name}")

# ==========================================
# 3. CLEAN, SOFT KARAOKE SUBTITLES
# ==========================================
ass_path = TEMP_DIR / "row_boat_soft_karaoke.ass"
ass_content = """[Script Info]
Title: Row Row Row Your Boat Sensory Soft
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: MainLyrics,Arial Black,72,&H0000F5FF,&H000000FF,&H00661100,&H80000000,-1,0,0,0,100,100,0,0,1,8,4,2,40,40,280,1
Style: AccentLyrics,Arial Black,76,&H0000FFFF,&H00FFFFFF,&H00802000,&H90000000,-1,0,0,0,103,103,0,0,1,10,5,2,40,40,280,1
Style: SoftHeader,Arial Black,50,&H00FFFFFF,&H0000FFFF,&H00802000,&H80000000,-1,0,0,0,100,100,0,0,1,6,3,8,40,40,240,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
; --- Gentle Header Cue ---
Dialogue: 1,0:00:01.20,0:00:03.80,SoftHeader,,0,0,0,,{\\fad(250,250)}⭐ Sing Along With Us ⭐
Dialogue: 1,0:00:22.50,0:00:25.50,SoftHeader,,0,0,0,,{\\fad(250,300)}🚗 Save For Bedtime & Car Rides 🌙

; --- Soft Sing-Along Lyrics ---
Dialogue: 0,0:00:02.30,0:00:04.10,AccentLyrics,,0,0,0,,{\\fad(150,150)}Row, row, row your boat 🚣‍♂️
Dialogue: 0,0:00:04.10,0:00:05.80,MainLyrics,,0,0,0,,{\\fad(150,150)}Gently down the stream 🌊
Dialogue: 0,0:00:05.80,0:00:09.10,AccentLyrics,,0,0,0,,{\\fad(150,150)}Merrily, merrily, merrily, merrily 🎶
Dialogue: 0,0:00:09.10,0:00:12.50,MainLyrics,,0,0,0,,{\\fad(150,200)}Life is but a dream ✨
Dialogue: 0,0:00:15.10,0:00:16.80,AccentLyrics,,0,0,0,,{\\fad(150,150)}Row, row, row your boat 🚣‍♂️
Dialogue: 0,0:00:16.80,0:00:18.50,MainLyrics,,0,0,0,,{\\fad(150,150)}Gently down the stream 🌸
Dialogue: 0,0:00:18.50,0:00:21.80,AccentLyrics,,0,0,0,,{\\fad(150,150)}Merrily, merrily, merrily, merrily 🎶
Dialogue: 0,0:00:21.80,0:00:25.50,MainLyrics,,0,0,0,,{\\fad(150,350)}Life is but a dream 🌟
"""
with open(ass_path, "w", encoding="utf-8") as f:
    f.write(ass_content)

# ==========================================
# 4. GENTLE DREAMY PARTICLE SYSTEM
# ==========================================
particle_mp4 = TEMP_DIR / "particles_dreamy.mp4"
print("[*] 3. Generating gentle dreamy particle loop (soft twinkling stars & floating bubbles)...")
W, H = 1080, 1920
fps = 30
p_frames = int(fps * 5.0)

ffmpeg_pipe = [
    "ffmpeg", "-y",
    "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps),
    "-i", "-",
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "20",
    "-movflags", "+faststart",
    str(particle_mp4)
]
proc = subprocess.Popen(ffmpeg_pipe, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

random.seed(777)
p_list = []
soft_colors = [
    (255, 240, 140),  # Soft Buttercup Gold
    (140, 230, 255),  # Soft Sky Blue
    (255, 180, 230),  # Soft Lavender Pink
    (255, 255, 255),  # Soft Pearl White
    (170, 255, 200)   # Soft Seafoam Mint
]

for _ in range(35):
    p_list.append({
        "x0": random.randint(50, W - 50),
        "y0": random.randint(0, H),
        "speed_y": random.uniform(50, 110),  # Gentle slow rise
        "amp_x": random.uniform(15, 45),     # Soft horizontal sway
        "freq_x": random.uniform(0.3, 0.6),
        "phase": random.uniform(0, math.pi * 2),
        "size": random.uniform(12, 26),
        "color": random.choice(soft_colors),
        "kind": random.choice(["star", "bubble", "note"])
    })

for f in range(p_frames):
    t = f / fps
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    draw = ImageDraw.Draw(img)

    for p in p_list:
        cy = (p["y0"] - p["speed_y"] * t) % H
        cx = p["x0"] + p["amp_x"] * math.sin(2 * math.pi * p["freq_x"] * t + p["phase"])
        twinkle = 0.4 + 0.6 * math.sin(2 * math.pi * 1.2 * t + p["phase"])
        r, g, b = p["color"]
        alpha = int(190 * twinkle)
        rad = p["size"] * (0.85 + 0.25 * twinkle)

        if p["kind"] == "star":
            draw.ellipse([cx - rad * 0.2, cy - rad * 0.2, cx + rad * 0.2, cy + rad * 0.2], fill=(255, 255, 255, alpha))
            draw.line([cx - rad, cy, cx + rad, cy], fill=(r, g, b, alpha), width=2)
            draw.line([cx, cy - rad, cx, cy + rad], fill=(r, g, b, alpha), width=2)
        elif p["kind"] == "bubble":
            draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=(r, g, b, alpha), width=2)
            draw.ellipse([cx - rad * 0.4, cy - rad * 0.4, cx - rad * 0.15, cy - rad * 0.15], fill=(255, 255, 255, alpha))
        else:
            draw.ellipse([cx - rad * 0.4, cy - rad * 0.2, cx + rad * 0.2, cy + rad * 0.3], fill=(r, g, b, alpha))
            draw.line([cx + rad * 0.15, cy - rad * 0.7, cx + rad * 0.15, cy + rad * 0.1], fill=(r, g, b, alpha), width=2)

    proc.stdin.write(img.tobytes())

proc.stdin.close()
proc.wait()
print(f"[+] Dreamy particles loop ready ({particle_mp4.stat().st_size} bytes)")

# ==========================================
# 5. PURE SMOOTH KEN BURNS (ZERO SHAKE, BUTTERY SMOOTH ZOOMS)
# ==========================================
# Alternating rhythm:
# Scene 1: Smooth Slow Push In (1.00 -> 1.12x)
# Scene 2: Smooth Slow Pull Out (1.14 -> 1.02x)
# Scene 3: Smooth Tracking Drift & Zoom In (1.02 -> 1.12x)
# Scene 4: Majestic Panoramic Sunset Zoom Out (1.14 -> 1.00x)

scenes_motion = [
    {"img": polished_scenes[0], "dur": 6.0, "mode": "smooth_zoom_in"},
    {"img": polished_scenes[1], "dur": 6.5, "mode": "smooth_zoom_out"},
    {"img": polished_scenes[2], "dur": 6.5, "mode": "smooth_tracking_in"},
    {"img": polished_scenes[3], "dur": 7.0, "mode": "panoramic_zoom_out"}
]

rendered_scenes = []

for idx, sc in enumerate(scenes_motion):
    src_img = sc["img"]
    dur = sc["dur"]
    mode = sc["mode"]
    seg_mp4 = TEMP_DIR / f"sensory_seg_{idx+1}.mp4"
    frames = int(dur * 30)

    print(f"[*] 4.{idx+1} Rendering {mode} for Scene {idx+1} ({dur}s) - ZERO SHAKING...")

    if mode == "smooth_zoom_in":
        # Pure linear buttery smooth push-in centered on character (1.00 to 1.12)
        vf = f"scale=1080:1920:flags=lanczos,zoompan=z='min(1.00+0.12*(on/{frames}),1.12)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
    elif mode == "smooth_zoom_out":
        # Pure linear buttery smooth pull-out (1.14 down to 1.02)
        vf = f"scale=1080:1920:flags=lanczos,zoompan=z='max(1.14-0.12*(on/{frames}),1.02)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
    elif mode == "smooth_tracking_in":
        # Smooth gentle horizontal pan + subtle push in (1.02 to 1.12)
        vf = f"scale=1080:1920:flags=lanczos,zoompan=z='min(1.02+0.10*(on/{frames}),1.12)':d={frames}:x='(iw-iw/zoom)*(0.2+0.6*(on/{frames}))':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
    else: # panoramic_zoom_out
        # Majestic grand sunset reveal: smooth pull-out from 1.14 down to 1.00
        vf = f"scale=1080:1920:flags=lanczos,zoompan=z='max(1.14-0.14*(on/{frames}),1.00)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"

    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", str(src_img),
        "-t", str(dur),
        "-vf", vf,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
        "-preset", "veryfast", "-crf", "18",
        str(seg_mp4)
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    rendered_scenes.append(seg_mp4)
    print(f"[+] Rendered Scene {idx+1} ({seg_mp4.stat().st_size} bytes)")

# ==========================================
# 6. STITCH SCENES
# ==========================================
concat_list = TEMP_DIR / "concat_sensory.txt"
with open(concat_list, "w", encoding="utf-8") as f:
    for s in rendered_scenes:
        f.write(f"file '{s.resolve()}'\n")

raw_concat = TEMP_DIR / "raw_concat_sensory.mp4"
subprocess.run([
    "ffmpeg", "-y",
    "-f", "concat", "-safe", "0",
    "-i", str(concat_list),
    "-c", "copy",
    str(raw_concat)
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"[+] Stitched all 4 scenes: {raw_concat.stat().st_size} bytes")

# ==========================================
# 7. FINAL COMPOSITE MASTER
# ==========================================
print("[*] 5. Final Compositing with soft audio, dreamy particles, logo & subtitles...")

filter_master = (
    # 0: raw_concat, 1: soft audio, 2: particle loop, 3: logo
    "[0:v][2:v]blend=all_mode=screen:all_opacity=0.75[vparticles];"
    "[3:v]scale=150:150,format=yuva420p,geq=lum='p(X,Y)':a='if(lte((X-75)*(X-75)+(Y-75)*(Y-75),75*75),255,0)'[logo];"
    "[vparticles][logo]overlay=W-w-50:60[vbranded];"
    "subtitles=filename='row_boat_soft_karaoke.ass'[vfinal]"
)

master_cmd = [
    "ffmpeg", "-y",
    "-i", "raw_concat_sensory.mp4",
    "-i", "row_boat_soft_soothing.aac",
    "-stream_loop", "-1", "-i", "particles_dreamy.mp4",
    "-i", str(LOGO_FILE),
    "-filter_complex", (
        "[0:v][2:v]blend=all_mode=screen:all_opacity=0.75[vparticles];"
        "[3:v]scale=150:150,format=yuva420p,geq=lum='p(X,Y)':a='if(lte((X-75)*(X-75)+(Y-75)*(Y-75),75*75),255,0)'[logo];"
        "[vparticles][logo]overlay=W-w-50:60[vbranded];"
        "[vbranded]subtitles=filename='row_boat_soft_karaoke.ass'[vfinal]"
    ),
    "-map", "[vfinal]",
    "-map", "1:a",
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
    "-c:a", "aac", "-b:a", "192k",
    "-pix_fmt", "yuv420p",
    "-shortest",
    str(OUTPUT_VIDEO)
]

subprocess.run(master_cmd, cwd=str(TEMP_DIR), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

elapsed = time.time() - start_time
print(f"\n=======================================================")
print(f"✅ Sensory-Friendly Master Rendered in {elapsed:.2f} seconds!")
print(f"File: {OUTPUT_VIDEO}")
print(f"File Size: {OUTPUT_VIDEO.stat().st_size / (1024*1024):.2f} MB")
print(f"=======================================================")
