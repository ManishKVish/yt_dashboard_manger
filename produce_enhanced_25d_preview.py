import os
import sys
import math
import random
import time
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
TEMP_DIR = BASE_DIR / "temp"
CACHE_DIR = BASE_DIR / "cache" / "topic_images"
OUTPUT_DIR = BASE_DIR / "output"
ASSETS_DIR = BASE_DIR / "assets"

TEMP_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

AUDIO_FILE = TEMP_DIR / "row_boat_mastered.aac"
LOGO_FILE = ASSETS_DIR / "logo.jpg"
OUTPUT_VIDEO = OUTPUT_DIR / "PREVIEW_ONLY_row_row_boat_enhanced_25d.mp4"

print("[*] Starting Ultra-Fast Enhanced 2.5D Parallax Engine...")
start_time = time.time()

# 1. VERIFY AUDIO
if not AUDIO_FILE.exists():
    raise FileNotFoundError(f"Audio file missing: {AUDIO_FILE}")

# 2. KARAOKE SUBTITLES
ass_path = TEMP_DIR / "row_boat_karaoke.ass"
ass_content = """[Script Info]
Title: Row Row Row Your Boat Karaoke
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial Black,74,&H0000FFFF,&H000000FF,&H00802000,&H80000000,-1,0,0,0,100,100,0,0,1,10,6,2,40,40,320,1
Style: Accent,Arial Black,78,&H0000E5FF,&H00FFFFFF,&H000033CC,&H80000000,-1,0,0,0,105,105,0,0,1,12,8,2,40,40,320,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:02.20,Default,,0,0,0,,{\\fad(200,200)}🚣‍♂️ Ready to Row? 🚣‍♂️
Dialogue: 0,0:00:02.30,0:00:04.10,Accent,,0,0,0,,{\\fad(150,150)\\t(0,200,\\fscx115\\fscy115)}Row, row, row your boat! 🚣‍♂️
Dialogue: 0,0:00:04.10,0:00:05.80,Default,,0,0,0,,{\\fad(150,150)\\t(0,200,\\fscx115\\fscy115)}Gently down the stream! 🌊
Dialogue: 0,0:00:05.80,0:00:09.10,Accent,,0,0,0,,{\\fad(150,150)\\t(0,250,\\fscx118\\fscy118)}Merrily, merrily, merrily, merrily! 🎶
Dialogue: 0,0:00:09.10,0:00:12.50,Default,,0,0,0,,{\\fad(150,200)\\t(0,250,\\fscx115\\fscy115)}Life is but a dream! ✨
Dialogue: 0,0:00:12.50,0:00:15.00,Default,,0,0,0,,{\\fad(200,200)}🦆 Keep on rowing! 🦆
Dialogue: 0,0:00:15.10,0:00:16.80,Accent,,0,0,0,,{\\fad(150,150)\\t(0,200,\\fscx115\\fscy115)}Row, row, row your boat! 🚣‍♂️
Dialogue: 0,0:00:16.80,0:00:18.50,Default,,0,0,0,,{\\fad(150,150)\\t(0,200,\\fscx115\\fscy115)}Gently down the stream! 🌸
Dialogue: 0,0:00:18.50,0:00:21.80,Accent,,0,0,0,,{\\fad(150,150)\\t(0,250,\\fscx118\\fscy118)}Merrily, merrily, merrily, merrily! 🎶
Dialogue: 0,0:00:21.80,0:00:25.50,Default,,0,0,0,,{\\fad(150,300)\\t(0,300,\\fscx120\\fscy120)}Life is but a dream! 🌟
"""
with open(ass_path, "w", encoding="utf-8") as f:
    f.write(ass_content)

# 3. PARTICLE OVERLAY (Check if already generated)
particle_mp4 = TEMP_DIR / "particles_loop.mp4"
if not particle_mp4.exists() or particle_mp4.stat().st_size < 10000:
    print("[*] Generating dynamic particle loop...")
    W, H = 1080, 1920
    fps = 30
    p_frames = int(fps * 5.0)
    ffmpeg_pipe = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps),
        "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "20",
        str(particle_mp4)
    ]
    proc = subprocess.Popen(ffmpeg_pipe, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    random.seed(99)
    p_list = []
    colors = [(255, 235, 90), (90, 230, 255), (255, 160, 230), (255, 255, 255), (130, 255, 190)]
    for _ in range(35):
        p_list.append({
            "x0": random.randint(60, W - 60),
            "y0": random.randint(0, H),
            "speed_y": random.uniform(80, 160),
            "amp_x": random.uniform(25, 60),
            "freq_x": random.uniform(0.4, 0.8),
            "phase": random.uniform(0, math.pi * 2),
            "size": random.uniform(14, 28),
            "color": random.choice(colors),
            "kind": random.choice(["star", "note", "bubble"])
        })
    for f in range(p_frames):
        t = f / fps
        img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
        draw = ImageDraw.Draw(img)
        for p in p_list:
            cy = (p["y0"] - p["speed_y"] * t) % H
            cx = p["x0"] + p["amp_x"] * math.sin(2 * math.pi * p["freq_x"] * t + p["phase"])
            twinkle = 0.5 + 0.5 * math.sin(2 * math.pi * 1.5 * t + p["phase"])
            r, g, b = p["color"]
            alpha = int(220 * twinkle)
            rad = p["size"] * (0.8 + 0.3 * twinkle)
            if p["kind"] == "star":
                draw.ellipse([cx - rad * 0.25, cy - rad * 0.25, cx + rad * 0.25, cy + rad * 0.25], fill=(255, 255, 255, alpha))
                draw.line([cx - rad, cy, cx + rad, cy], fill=(r, g, b, alpha), width=3)
                draw.line([cx, cy - rad, cx, cy + rad], fill=(r, g, b, alpha), width=3)
            elif p["kind"] == "bubble":
                draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=(r, g, b, alpha), width=3)
                draw.ellipse([cx - rad * 0.5, cy - rad * 0.5, cx - rad * 0.2, cy - rad * 0.2], fill=(255, 255, 255, alpha))
            else:
                draw.ellipse([cx - rad * 0.5, cy - rad * 0.2, cx + rad * 0.2, cy + rad * 0.4], fill=(r, g, b, alpha))
                draw.line([cx + rad * 0.15, cy - rad * 0.8, cx + rad * 0.15, cy + rad * 0.2], fill=(r, g, b, alpha), width=3)
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    proc.wait()

print("[+] Particle loop ready.")

# 4. RENDER 4 SCENES WITH LAYERED 2.5D PARALLAX
scenes_cfg = [
    {"name": "row_scene1.jpg", "dur": 6.0, "mode": "boat_rock_push"},
    {"name": "row_scene2.jpg", "dur": 6.5, "mode": "closeup_drift"},
    {"name": "row_scene3.jpg", "dur": 6.5, "mode": "duckling_glide"},
    {"name": "row_scene4.jpg", "dur": 7.0, "mode": "sunset_panorama"}
]

rendered_scenes = []

for idx, sc in enumerate(scenes_cfg):
    src_img = CACHE_DIR / sc["name"]
    dur = sc["dur"]
    mode = sc["mode"]
    seg_mp4 = TEMP_DIR / f"enhanced_seg_{idx+1}.mp4"

    print(f"[*] Rendering Scene {idx+1}/4: {sc['name']} ({dur}s)...")
    
    # Fast motion filter with dynamic 2.5D Ken Burns + sinusoidal boat rocking
    frames = int(dur * 30)
    
    if mode == "boat_rock_push":
        vf = (
            f"scale=1080:2020:flags=bicubic,"
            f"crop=1080:1920:0:'50+28*sin(2*PI*t*1.05)':exact=1,"
            f"zoompan=z='min(zoom+0.0008,1.12)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
        )
    elif mode == "closeup_drift":
        vf = (
            f"scale=1140:1980:flags=bicubic,"
            f"crop=1080:1920:'30+25*sin(2*PI*t*0.6)':'30+20*cos(2*PI*t*0.9)':exact=1,"
            f"zoompan=z='min(zoom+0.0009,1.14)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
        )
    elif mode == "duckling_glide":
        vf = (
            f"scale=1160:1980:flags=bicubic,"
            f"crop=1080:1920:'40*(1-t/{dur})':'30+22*sin(2*PI*t*1.0)':exact=1,"
            f"zoompan=z='1.05':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
        )
    else: # sunset_panorama
        vf = (
            f"scale=1080:2020:flags=bicubic,"
            f"crop=1080:1920:0:'50+25*cos(2*PI*t*0.8)':exact=1,"
            f"zoompan=z='max(1.12-0.0008*on,1.02)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
        )

    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", str(src_img),
        "-t", str(dur),
        "-vf", vf,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
        "-preset", "ultrafast", "-crf", "19",
        str(seg_mp4)
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    rendered_scenes.append(seg_mp4)
    print(f"[+] Scene {idx+1} finished ({seg_mp4.stat().st_size} bytes)")

# 5. STITCH SCENES
concat_list = TEMP_DIR / "concat_scenes.txt"
with open(concat_list, "w", encoding="utf-8") as f:
    for s in rendered_scenes:
        f.write(f"file '{s.resolve()}'\n")

raw_concat = TEMP_DIR / "raw_concat_scenes.mp4"
subprocess.run([
    "ffmpeg", "-y",
    "-f", "concat", "-safe", "0",
    "-i", str(concat_list),
    "-c", "copy",
    str(raw_concat)
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"[+] All 4 scenes stitched ({raw_concat.stat().st_size} bytes)")

# 6. COMPOSITE PARTICLES, LOGO, SUBTITLES & MASTER AUDIO
print("[*] Compositing particle overlay, Tiny Tunes World logo badge, subtitles & mastered audio...")

sub_escaped = str(ass_path).replace("\\", "/").replace(":", "\\:")

filter_master = (
    # 0: raw_concat, 1: audio, 2: particle loop, 3: logo
    "[0:v][2:v]blend=all_mode=screen:all_opacity=0.85[vparticles];"
    "[3:v]scale=150:150,format=yuva420p,geq=lum='p(X,Y)':a='if(lte((X-75)*(X-75)+(Y-75)*(Y-75),75*75),255,0)'[logo];"
    "[vparticles][logo]overlay=W-w-50:60[vbranded];"
    f"[vbranded]subtitles='{sub_escaped}'[vfinal]"
)

master_cmd = [
    "ffmpeg", "-y",
    "-i", str(raw_concat),
    "-i", str(AUDIO_FILE),
    "-stream_loop", "-1", "-i", str(particle_mp4),
    "-i", str(LOGO_FILE),
    "-filter_complex", filter_master,
    "-map", "[vfinal]",
    "-map", "1:a",
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
    "-c:a", "aac", "-b:a", "192k",
    "-pix_fmt", "yuv420p",
    "-shortest",
    str(OUTPUT_VIDEO)
]

subprocess.run(master_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

elapsed = time.time() - start_time
print(f"\n=======================================================")
print(f"✅ Enhanced 2.5D Video Master Rendered in {elapsed:.2f} seconds!")
print(f"File: {OUTPUT_VIDEO}")
print(f"File Size: {OUTPUT_VIDEO.stat().st_size / (1024*1024):.2f} MB")
print(f"=======================================================")
