import os
import sys
import math
import random
import time
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
TEMP_DIR = BASE_DIR / "temp"
CACHE_DIR = BASE_DIR / "cache" / "topic_images"
OUTPUT_DIR = BASE_DIR / "output"
ASSETS_DIR = BASE_DIR / "assets"

TEMP_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

AUDIO_FILE = TEMP_DIR / "row_boat_mastered.aac"
LOGO_FILE = ASSETS_DIR / "logo.jpg"
OUTPUT_VIDEO = OUTPUT_DIR / "PREVIEW_ONLY_row_row_boat_enhanced_25d_v2.mp4"

print("[*] Starting Enhanced 2.5D v2 (Dynamic Zoom In/Out & Kinetic Animations)...")
start_time = time.time()

# 1. VERIFY AUDIO
if not AUDIO_FILE.exists():
    raise FileNotFoundError(f"Audio file missing: {AUDIO_FILE}")

# 2. KARAOKE SUBTITLES & KINETIC ANIMATIONS
ass_path = TEMP_DIR / "row_boat_karaoke_v2.ass"
ass_content = """[Script Info]
Title: Row Row Row Your Boat Kinetic V2
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: BottomLyrics,Arial Black,74,&H0000FFFF,&H000000FF,&H00802000,&H90000000,-1,0,0,0,100,100,0,0,1,10,6,2,40,40,300,1
Style: BottomAccent,Arial Black,80,&H0000E5FF,&H00FFFFFF,&H000033CC,&H90000000,-1,0,0,0,105,105,0,0,1,12,8,2,40,40,300,1
Style: TopHook,Arial Black,58,&H0000FFFF,&H00FFFFFF,&H00990000,&HA0000000,-1,0,0,0,100,100,0,0,1,8,6,8,40,40,240,1
Style: FunBadge,Arial Black,54,&H00FF80FF,&H00FFFFFF,&H00660066,&HA0000000,-1,0,0,0,100,100,0,0,1,8,5,8,40,40,240,1
Style: ParentCTA,Arial Black,50,&H00FFFFFF,&H0000FFFF,&H00CC4400,&HB0000000,-1,0,0,0,100,100,0,0,1,8,6,8,40,40,230,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
; --- Kinetic Top Popups (Jayant Virality Framework) ---
Dialogue: 1,0:00:00.00,0:00:01.20,TopHook,,0,0,0,,{\\fad(150,150)\\t(0,200,\\fscx112\\fscy112)}🚣‍♂️ GET READY! 🚣‍♂️
Dialogue: 1,0:00:01.20,0:00:03.80,TopHook,,0,0,0,,{\\fad(150,150)\\t(0,250,\\fscx118\\fscy118)}⭐ SING WITH US! ⭐
Dialogue: 1,0:00:12.60,0:00:15.00,FunBadge,,0,0,0,,{\\fad(200,200)\\t(0,250,\\fscx115\\fscy115)}🦆 SAY HI TO DUCKIE! 🦆
Dialogue: 1,0:00:22.50,0:00:25.80,ParentCTA,,0,0,0,,{\\fad(200,200)\\t(0,300,\\fscx110\\fscy110)}🚗 SAVE FOR CAR RIDES & BEDTIME! 🌙

; --- Main Sing-Along Lyrics with Rhythmic Bounces ---
Dialogue: 0,0:00:02.30,0:00:04.10,BottomAccent,,0,0,0,,{\\fad(100,100)\\t(0,180,\\fscx120\\fscy120)}Row, row, row your boat! 🚣‍♂️
Dialogue: 0,0:00:04.10,0:00:05.80,BottomLyrics,,0,0,0,,{\\fad(100,100)\\t(0,180,\\fscx116\\fscy116)}Gently down the stream! 🌊
Dialogue: 0,0:00:05.80,0:00:07.40,BottomAccent,,0,0,0,,{\\fad(100,80)\\t(0,160,\\fscx122\\fscy122)}Merrily, merrily, 🎶
Dialogue: 0,0:00:07.40,0:00:09.10,BottomAccent,,0,0,0,,{\\fad(80,100)\\t(0,160,\\fscx122\\fscy122)}Merrily, merrily! 🎶
Dialogue: 0,0:00:09.10,0:00:12.50,BottomLyrics,,0,0,0,,{\\fad(100,200)\\t(0,250,\\fscx118\\fscy118)}Life is but a dream! ✨
Dialogue: 0,0:00:15.10,0:00:16.80,BottomAccent,,0,0,0,,{\\fad(100,100)\\t(0,180,\\fscx120\\fscy120)}Row, row, row your boat! 🚣‍♂️
Dialogue: 0,0:00:16.80,0:00:18.50,BottomLyrics,,0,0,0,,{\\fad(100,100)\\t(0,180,\\fscx116\\fscy116)}Gently down the stream! 🌸
Dialogue: 0,0:00:18.50,0:00:20.10,BottomAccent,,0,0,0,,{\\fad(100,80)\\t(0,160,\\fscx122\\fscy122)}Merrily, merrily, 🎶
Dialogue: 0,0:00:20.10,0:00:21.80,BottomAccent,,0,0,0,,{\\fad(80,100)\\t(0,160,\\fscx122\\fscy122)}Merrily, merrily! 🎶
Dialogue: 0,0:00:21.80,0:00:25.50,BottomLyrics,,0,0,0,,{\\fad(100,300)\\t(0,300,\\fscx122\\fscy122)}Life is but a dream! 🌟
"""
with open(ass_path, "w", encoding="utf-8") as f:
    f.write(ass_content)

# 3. ENHANCED PARTICLES OVERLAY (Twinkling Stars, Musical Notes, Shimmer Bubbles)
particle_mp4 = TEMP_DIR / "particles_loop_v2.mp4"
print("[*] Generating enhanced 50-particle animation loop...")
W, H = 1080, 1920
fps = 30
p_frames = int(fps * 5.0)

ffmpeg_pipe = [
    "ffmpeg", "-y",
    "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps),
    "-i", "-",
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "19",
    "-movflags", "+faststart",
    str(particle_mp4)
]
proc = subprocess.Popen(ffmpeg_pipe, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

random.seed(12345)
p_list = []
colors = [
    (255, 240, 80),   # Vibrant Golden Sparkle
    (80, 240, 255),   # Glowing Cyan
    (255, 140, 240),  # Bright Bubblegum Pink
    (255, 255, 255),  # Diamond White
    (140, 255, 180),  # Emerald Mint
    (255, 180, 70)    # Warm Sunset Gold
]

for _ in range(55):
    p_list.append({
        "x0": random.randint(40, W - 40),
        "y0": random.randint(0, H),
        "speed_y": random.uniform(70, 160),
        "amp_x": random.uniform(20, 70),
        "freq_x": random.uniform(0.3, 0.9),
        "phase": random.uniform(0, math.pi * 2),
        "size": random.uniform(14, 32),
        "color": random.choice(colors),
        "kind": random.choice(["star", "note", "bubble", "shimmer"])
    })

for f in range(p_frames):
    t = f / fps
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    draw = ImageDraw.Draw(img)

    for p in p_list:
        cy = (p["y0"] - p["speed_y"] * t) % H
        cx = p["x0"] + p["amp_x"] * math.sin(2 * math.pi * p["freq_x"] * t + p["phase"])
        twinkle = 0.5 + 0.5 * math.sin(2 * math.pi * 1.6 * t + p["phase"])
        r, g, b = p["color"]
        alpha = int(230 * twinkle)
        rad = p["size"] * (0.8 + 0.35 * twinkle)

        if p["kind"] == "star":
            # 4-point star sparkle with bright center
            draw.ellipse([cx - rad * 0.25, cy - rad * 0.25, cx + rad * 0.25, cy + rad * 0.25], fill=(255, 255, 255, alpha))
            draw.line([cx - rad, cy, cx + rad, cy], fill=(r, g, b, alpha), width=3)
            draw.line([cx, cy - rad, cx, cy + rad], fill=(r, g, b, alpha), width=3)
        elif p["kind"] == "bubble":
            # Glowing translucent bubble
            draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=(r, g, b, alpha), width=3)
            draw.ellipse([cx - rad * 0.5, cy - rad * 0.5, cx - rad * 0.2, cy - rad * 0.2], fill=(255, 255, 255, alpha))
        elif p["kind"] == "shimmer":
            # Water gleam diamond
            draw.polygon([
                (cx, cy - rad),
                (cx + rad * 0.6, cy),
                (cx, cy + rad),
                (cx - rad * 0.6, cy)
            ], fill=(r, g, b, int(alpha * 0.9)))
            draw.ellipse([cx - rad * 0.2, cy - rad * 0.2, cx + rad * 0.2, cy + rad * 0.2], fill=(255, 255, 255, alpha))
        else:
            # Musical note (eighth note with flag)
            draw.ellipse([cx - rad * 0.5, cy - rad * 0.2, cx + rad * 0.2, cy + rad * 0.4], fill=(r, g, b, alpha))
            draw.line([cx + rad * 0.15, cy - rad * 0.85, cx + rad * 0.15, cy + rad * 0.2], fill=(r, g, b, alpha), width=3)
            draw.line([cx + rad * 0.15, cy - rad * 0.85, cx + rad * 0.6, cy - rad * 0.6], fill=(r, g, b, alpha), width=3)

    proc.stdin.write(img.tobytes())

proc.stdin.close()
proc.wait()
print(f"[+] Enhanced particle loop created: {particle_mp4.stat().st_size} bytes")

# 4. RENDER 4 SCENES WITH DYNAMIC ZOOM-IN / ZOOM-OUT & 2.5D MOTION
scenes_cfg = [
    # Scene 1: Smooth Zoom In to toddler (1.04 -> 1.15) then Zoom Out back to stream (1.05) + boat rocking
    {"name": "row_scene1.jpg", "dur": 6.0, "mode": "zoom_in_out_rock"},
    # Scene 2: Dramatic Punch-In on splash (1.18x) then Zoom Out (1.06x) + rhythmic beat bounce on "Merrily"
    {"name": "row_scene2.jpg", "dur": 6.5, "mode": "punch_zoom_out_beat"},
    # Scene 3: Smooth Tracking Zoom In (1.03x -> 1.16x) towards friendly ducklings and frog
    {"name": "row_scene3.jpg", "dur": 6.5, "mode": "tracking_zoom_in"},
    # Scene 4: Grand Sunset Panoramic Reveal (starts at 1.16x, slow majestic Zoom Out to 1.02x wide)
    {"name": "row_scene4.jpg", "dur": 7.0, "mode": "sunset_grand_zoom_out"}
]

rendered_scenes = []

for idx, sc in enumerate(scenes_cfg):
    src_img = CACHE_DIR / sc["name"]
    dur = sc["dur"]
    mode = sc["mode"]
    seg_mp4 = TEMP_DIR / f"enhanced_v2_seg_{idx+1}.mp4"
    frames = int(dur * 30)

    print(f"[*] Rendering Scene {idx+1}/4: {sc['name']} ({dur}s, mode: {mode})...")

    if mode == "zoom_in_out_rock":
        # Mathematical Zoom In and Zoom Out:
        # z(on) = 1.04 + 0.11 * sin(PI * on / frames)
        # At start (on=0): z=1.04
        # At midpoint (on=frames/2): z=1.15 (Zoomed In!)
        # At end (on=frames): z=1.04 (Zoomed back Out!)
        # Plus boat sinusoidal rocking bobbing on the water:
        vf = (
            f"scale=1080:2020:flags=bicubic,"
            f"crop=1080:1920:0:'50+26*sin(2*PI*t*1.05)':exact=1,"
            f"zoompan=z='1.04+0.11*sin(PI*on/{frames})+0.015*sin(2*PI*on/28)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
        )
    elif mode == "punch_zoom_out_beat":
        # Punch Zoom In to splash, then smooth pull back out + 4 rhythmic pulses on "Merrily merrily merrily merrily":
        # Beat pulses: 0.02 * sin(2*PI*t*2.2)
        vf = (
            f"scale=1140:1980:flags=bicubic,"
            f"crop=1080:1920:'30+20*sin(2*PI*t*0.5)':'30+18*cos(2*PI*t*0.9)':exact=1,"
            f"zoompan=z='1.16-0.09*(on/{frames})+0.025*abs(sin(2*PI*on/14))':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
        )
    elif mode == "tracking_zoom_in":
        # Smooth continuous tracking Zoom In (1.03 -> 1.16) towards ducklings with gentle river glide:
        vf = (
            f"scale=1160:1980:flags=bicubic,"
            f"crop=1080:1920:'45*(1-t/{dur})':'30+20*sin(2*PI*t*1.0)':exact=1,"
            f"zoompan=z='min(1.03+0.13*(on/{frames}),1.16)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
        )
    else: # sunset_grand_zoom_out
        # Majestic grand Zoom Out (1.16 -> 1.02) revealing the wide golden sunset horizon + toddler wave:
        vf = (
            f"scale=1080:2020:flags=bicubic,"
            f"crop=1080:1920:0:'50+24*cos(2*PI*t*0.8)':exact=1,"
            f"zoompan=z='max(1.16-0.14*(on/{frames}),1.02)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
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
    print(f"[+] Rendered Scene {idx+1}: {seg_mp4.stat().st_size} bytes")

# 5. STITCH SCENES
concat_list = TEMP_DIR / "concat_scenes_v2.txt"
with open(concat_list, "w", encoding="utf-8") as f:
    for s in rendered_scenes:
        f.write(f"file '{s.resolve()}'\n")

raw_concat = TEMP_DIR / "raw_concat_scenes_v2.mp4"
subprocess.run([
    "ffmpeg", "-y",
    "-f", "concat", "-safe", "0",
    "-i", str(concat_list),
    "-c", "copy",
    str(raw_concat)
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"[+] Stitched all 4 scenes: {raw_concat.stat().st_size} bytes")

# 6. COMPOSITE FINAL MASTER VIDEO
print("[*] Compositing particle overlay, Tiny Tunes World logo badge, kinetic subtitles & audio...")

filter_master = (
    # 0: raw_concat, 1: audio, 2: particle loop, 3: logo
    "[0:v][2:v]blend=all_mode=screen:all_opacity=0.85[vparticles];"
    "[3:v]scale=150:150,format=yuva420p,geq=lum='p(X,Y)':a='if(lte((X-75)*(X-75)+(Y-75)*(Y-75),75*75),255,0)'[logo];"
    "[vparticles][logo]overlay=W-w-50:60[vbranded];"
    "subtitles=filename='row_boat_karaoke_v2.ass'[vfinal]"
)

master_cmd = [
    "ffmpeg", "-y",
    "-i", "raw_concat_scenes_v2.mp4",
    "-i", "row_boat_mastered.aac",
    "-stream_loop", "-1", "-i", "particles_loop_v2.mp4",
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

subprocess.run(master_cmd, cwd=str(TEMP_DIR), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

elapsed = time.time() - start_time
print(f"\n=======================================================")
print(f"✅ Enhanced 2.5D v2 Master Rendered in {elapsed:.2f} seconds!")
print(f"File: {OUTPUT_VIDEO}")
print(f"File Size: {OUTPUT_VIDEO.stat().st_size / (1024*1024):.2f} MB")
print(f"=======================================================")
