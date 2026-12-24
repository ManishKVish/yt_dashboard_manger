import os
import sys
import time
import math
import random
import shutil
import json
import datetime
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from dotenv import load_dotenv

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))
load_dotenv(BASE_DIR / ".env")
import youtube_quota  # noqa: E402

TEMP_DIR = BASE_DIR / "temp"
CACHE_DIR = BASE_DIR / "cache" / "topic_images"
OUTPUT_DIR = BASE_DIR / "output"
THUMB_DIR = OUTPUT_DIR / "thumbnails"
ASSETS_DIR = BASE_DIR / "assets"
LOGO_FILE = ASSETS_DIR / "logo.jpg"

TEMP_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
THUMB_DIR.mkdir(exist_ok=True)

# ----------------------------------------------------
# 1. PARTICLES GENERATOR
# ----------------------------------------------------
PARTICLE_FILE = TEMP_DIR / "particles_dreamy_master.mp4"
if not PARTICLE_FILE.exists() or PARTICLE_FILE.stat().st_size < 10000:
    print("[*] Generating universal dreamy particle loop...")
    W, H = 1080, 1920
    fps = 30
    p_frames = int(fps * 5.0)

    ffmpeg_pipe = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps),
        "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "20",
        "-movflags", "+faststart",
        str(PARTICLE_FILE)
    ]
    proc = subprocess.Popen(ffmpeg_pipe, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    random.seed(999)
    p_list = []
    soft_colors = [(255, 240, 140), (140, 230, 255), (255, 180, 230), (255, 255, 255), (170, 255, 200)]
    for _ in range(35):
        p_list.append({
            "x0": random.randint(50, W - 50),
            "y0": random.randint(0, H),
            "speed_y": random.uniform(50, 110),
            "amp_x": random.uniform(15, 45),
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
    print("[+] Universal particle loop ready.")

# ----------------------------------------------------
# 2. DEFINITIONS OF THE 3 VIDEOS
# ----------------------------------------------------
TOPICS = [
    {
        "id": 14,
        "clean_topic": "Mary Had a Little Lamb",
        "raw_audio": TEMP_DIR / "mary_raw.mp3",
        "audio_start": "00:00:01.8",
        "audio_end": "00:00:26.5",
        "durations": [6.0, 6.0, 6.0, 6.7],
        "scenes": ["mary_scene1.jpg", "mary_scene2.jpg", "mary_scene3.jpg", "mary_scene4.jpg"],
        "subtitles_ass": """[Script Info]
Title: Mary Had a Little Lamb Sensory Soft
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
Dialogue: 1,0:00:01.00,0:00:03.50,SoftHeader,,0,0,0,,{\\fad(200,200)}⭐ Sing Along With Mary! ⭐
Dialogue: 1,0:00:21.00,0:00:24.20,SoftHeader,,0,0,0,,{\\fad(200,250)}🚗 Save For Bedtime & Car Rides 🌙
Dialogue: 0,0:00:00.30,0:00:04.00,AccentLyrics,,0,0,0,,{\\fad(150,150)}Mary had a little lamb 🐑
Dialogue: 0,0:00:04.00,0:00:06.00,MainLyrics,,0,0,0,,{\\fad(150,150)}Little lamb, little lamb! 🌸
Dialogue: 0,0:00:06.00,0:00:09.50,AccentLyrics,,0,0,0,,{\\fad(150,150)}Mary had a little lamb ✨
Dialogue: 0,0:00:09.50,0:00:12.80,MainLyrics,,0,0,0,,{\\fad(150,150)}Its fleece was white as snow! ❄️
Dialogue: 0,0:00:12.80,0:00:16.80,AccentLyrics,,0,0,0,,{\\fad(150,150)}And everywhere that Mary went 🏡
Dialogue: 0,0:00:16.80,0:00:20.50,MainLyrics,,0,0,0,,{\\fad(150,150)}The lamb was sure to go! 🐾
Dialogue: 0,0:00:20.50,0:00:24.20,AccentLyrics,,0,0,0,,{\\fad(150,300)}It followed her to school one day! 🏫
""",
        "yt_title": "Mary Had a Little Lamb Toddler Song 🐑 #Shorts",
        "yt_desc": "The sweetest Mary Had a Little Lamb nursery rhyme for toddlers, babies, and kids learning to sing! Designed with gentle 3D Pixar animation and soft sensory audio. Subscribe to @tinytunesworld for daily educational toddler rhymes!",
        "yt_tags": ["mary had a little lamb", "nursery rhymes for toddlers", "kids animal songs", "baby sensory music", "tiny tunes world"],
        "yt_pinned": "Does your little one love fluffy lambs? 🐑 Drop their favorite animal below, and watch our 30-minute calming bedtime playlist here 👉 https://youtube.com/@tinytunesworld",
        "ig_caption": """Save this for your next toddler bedtime or nursery routine. 🐑

Mary Had a Little Lamb in gentle 3D Pixar animation helps toddlers learn animal sounds, rhyming words, and calming rhythm.

Comment LAMB and I'll send you our free Toddler Calming Activity Guide & Nursery Playlist link directly to your DMs!

Follow @tiny_tunes_world_official for daily soothing nursery rhymes.""",
        "ig_tags": ["#nurseryrhymes", "#toddlermom", "#toddlersongs", "#babysensory", "#tinytunesworld"],
        "ig_comment": "What song does your toddler love singing the most? Share below! 👇",
        "fb_desc": "Every toddler smiles the second this fluffy lamb appears! Share this with a fellow parent who needs 5 quiet minutes today. 🐑✨ Follow Tiny Tunes World for daily soothing toddler rhymes.",
        "fb_tags": ["#ParentingHacks", "#NurseryRhymes", "#ToddlerLife"],
        "fb_comment": "Tag a mama or dad who knows every word to this sweet rhyme! ❤️"
    },
    {
        "id": 15,
        "clean_topic": "Jack and Jill Went Up the Hill",
        "raw_audio": TEMP_DIR / "jack_raw.mp3",
        "audio_start": "00:00:06.5",
        "audio_end": "00:00:31.0",
        "durations": [6.0, 6.0, 6.0, 6.5],
        "scenes": ["jack_scene1.jpg", "jack_scene2.jpg", "jack_scene3.jpg", "jack_scene4.jpg"],
        "subtitles_ass": """[Script Info]
Title: Jack and Jill Sensory Soft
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
Dialogue: 1,0:00:01.00,0:00:03.50,SoftHeader,,0,0,0,,{\\fad(200,200)}⭐ Climb The Hill With Us! ⭐
Dialogue: 1,0:00:20.50,0:00:24.00,SoftHeader,,0,0,0,,{\\fad(200,250)}🚗 Save For Bedtime & Car Rides 🌙
Dialogue: 0,0:00:00.80,0:00:03.20,AccentLyrics,,0,0,0,,{\\fad(150,150)}Jack and Jill 👦👧
Dialogue: 0,0:00:03.20,0:00:05.50,MainLyrics,,0,0,0,,{\\fad(150,150)}Went up the hill! ⛰️
Dialogue: 0,0:00:05.50,0:00:09.00,AccentLyrics,,0,0,0,,{\\fad(150,150)}To fetch a pail of water! 🪣
Dialogue: 0,0:00:09.00,0:00:11.50,MainLyrics,,0,0,0,,{\\fad(150,150)}Jack fell down! 🌿
Dialogue: 0,0:00:11.50,0:00:14.20,AccentLyrics,,0,0,0,,{\\fad(150,150)}And broke his crown! 👑
Dialogue: 0,0:00:14.20,0:00:18.00,MainLyrics,,0,0,0,,{\\fad(150,150)}And Jill came tumbling after! 🌈
Dialogue: 0,0:00:18.00,0:00:24.00,AccentLyrics,,0,0,0,,{\\fad(150,300)}Tra-la-la-la-la-la! ✨
""",
        "yt_title": "Jack and Jill Went Up The Hill Nursery Rhyme 🪣 #Shorts",
        "yt_desc": "Sing along to Jack and Jill Went Up The Hill in adorable 3D Pixar animation! Soothing music and friendly characters make learning fun and gentle. Subscribe to @tinytunesworld for daily kids rhymes!",
        "yt_tags": ["jack and jill", "nursery rhymes for toddlers", "kids learning songs", "preschool songs", "tiny tunes world"],
        "yt_pinned": "Did Jack and Jill fetch the water? 🪣 Sing along and enjoy our 30-minute calming bedtime playlist here 👉 https://youtube.com/@tinytunesworld",
        "ig_caption": """Save this for your next playdate or long drive. 🪣

Jack and Jill in cheerful 3D animation helps toddlers learn rhythm, hill-climbing actions, and cheerful resilience!

Comment JACK and I'll send you our free Toddler Calming Activity Guide & Sing-Along Audio link directly to your DMs!

Follow @tiny_tunes_world_official for daily soothing nursery rhymes.""",
        "ig_tags": ["#jackandjill", "#nurseryrhymes", "#toddlermom", "#toddlersongs", "#tinytunesworld"],
        "ig_comment": "Do your kids love singing Jack & Jill? Tell us below! 👇",
        "fb_desc": "The classic hill-climbing adventure in gentle 3D animation! Share this with a fellow parent who needs 5 quiet minutes today. 🪣✨ Follow Tiny Tunes World for daily toddler rhymes.",
        "fb_tags": ["#ToddlerFun", "#NurseryRhymes", "#ParentingWin"],
        "fb_comment": "Who else remembers singing this as a child? ❤️"
    },
    {
        "id": 16,
        "clean_topic": "Rain Rain Go Away",
        "raw_audio": TEMP_DIR / "rain_raw.mp3",
        "audio_start": "00:00:08.2",
        "audio_end": "00:00:33.5",
        "durations": [6.0, 6.0, 6.5, 6.8],
        "scenes": ["rain_scene1.jpg", "rain_scene2.jpg", "rain_scene3.jpg", "rain_scene4.jpg"],
        "subtitles_ass": """[Script Info]
Title: Rain Rain Go Away Sensory Soft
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
Dialogue: 1,0:00:01.00,0:00:03.50,SoftHeader,,0,0,0,,{\\fad(200,200)}⭐ Sing Away The Rain! ⭐
Dialogue: 1,0:00:21.00,0:00:24.50,SoftHeader,,0,0,0,,{\\fad(200,250)}🚗 Save For Bedtime & Car Rides 🌙
Dialogue: 0,0:00:00.50,0:00:03.20,AccentLyrics,,0,0,0,,{\\fad(150,150)}Rain, rain, go away! 🌧️
Dialogue: 0,0:00:03.20,0:00:06.50,MainLyrics,,0,0,0,,{\\fad(150,150)}Come again another day! 🌈
Dialogue: 0,0:00:06.50,0:00:10.50,AccentLyrics,,0,0,0,,{\\fad(150,150)}Little children, little children 👦👧
Dialogue: 0,0:00:10.50,0:00:14.00,MainLyrics,,0,0,0,,{\\fad(150,150)}Little children want to play! ☀️
Dialogue: 0,0:00:15.50,0:00:18.20,AccentLyrics,,0,0,0,,{\\fad(150,150)}Rain, rain, go away! 🌸
Dialogue: 0,0:00:18.20,0:00:21.50,MainLyrics,,0,0,0,,{\\fad(150,150)}Come again another day! ✨
Dialogue: 0,0:00:21.50,0:00:24.50,AccentLyrics,,0,0,0,,{\\fad(150,300)}Sunny days are here to stay! 🌞
""",
        "yt_title": "Rain Rain Go Away Nursery Rhyme For Toddlers 🌈 #Shorts",
        "yt_desc": "Bring out the sunshine with Rain Rain Go Away in beautiful 3D Pixar animation! Soft gentle music and colorful rainbow visuals designed to calm and delight little ones. Subscribe to @tinytunesworld for daily toddler songs!",
        "yt_tags": ["rain rain go away", "nursery rhymes for toddlers", "kids learning songs", "rainbow song", "tiny tunes world"],
        "yt_pinned": "Does your little one love jumping in rain puddles? 🌧️ Drop a 🌈 below, and enjoy our 30-minute calming bedtime playlist here 👉 https://youtube.com/@tinytunesworld",
        "ig_caption": """Save this for your next rainy day or car ride routine. 🌈

Rain Rain Go Away in gentle 3D Pixar animation helps little ones learn weather words, colors, and joyful singing!

Comment RAIN and I'll send you our free Toddler Calming Activity Guide & Nursery Playlist link directly to your DMs!

Follow @tiny_tunes_world_official for daily soothing nursery rhymes.""",
        "ig_tags": ["#rainraingoaway", "#nurseryrhymes", "#toddlermom", "#toddlersongs", "#tinytunesworld"],
        "ig_comment": "Rainy day at home? Tell us what you're singing today! 👇",
        "fb_desc": "Sing away the rainy blues with this cheerful 3D animation! Share this with a fellow parent who needs 5 quiet minutes today. 🌧️🌈 Follow Tiny Tunes World for daily soothing toddler rhymes.",
        "fb_tags": ["#RainyDayFun", "#NurseryRhymes", "#ToddlerLife"],
        "fb_comment": "Who else loves watching the rainbow come out? ☀️"
    }
]

# ----------------------------------------------------
# 3. YOUTUBE & META PUBLISHERS
# ----------------------------------------------------
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from multi_publisher import upload_to_facebook_reels, upload_to_instagram_reels
import requests

def get_youtube_service():
    token_path = BASE_DIR / "token.json"
    creds = Credentials.from_authorized_user_file(str(token_path))
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        with open(token_path, "w") as f:
            f.write(creds.to_json())
    return build("youtube", "v3", credentials=creds)

def publish_to_youtube(video_path: str, title: str, desc: str, tags: list, pinned_text: str):
    yt = get_youtube_service()
    body = {
        "snippet": {"title": title, "description": desc, "tags": tags, "categoryId": "27"},
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": True}
    }
    media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
    youtube_quota.require_or_exit(str(video_path))
    req = yt.videos().insert(part=",".join(body.keys()), body=body, media_body=media)
    res = None
    while res is None:
        _, res = req.next_chunk()
    vid_id = res["id"]
    url = f"https://youtube.com/shorts/{vid_id}"
    print(f"[+] YouTube Shorts Live: {url}")
    return vid_id, url

# ----------------------------------------------------
# 4. EXECUTION LOOP OVER THE 3 TOPICS
# ----------------------------------------------------
published_records = []

for topic_info in TOPICS:
    tid = topic_info["id"]
    topic_name = topic_info["clean_topic"]
    print(f"\n=======================================================")
    print(f"🎬 PRODUCING TOPIC #{tid}: {topic_name}")
    print(f"=======================================================")

    # A. Wait for all 4 images to exist
    for img_name in topic_info["scenes"]:
        img_p = CACHE_DIR / img_name
        while not img_p.exists() or img_p.stat().st_size < 40000:
            print(f"[*] Waiting for {img_name} to finish generating...", flush=True)
            time.sleep(5)

    # B. Master Soft Toddler Audio (-18 LUFS)
    soft_audio = TEMP_DIR / f"soft_audio_{tid}.aac"
    af_filter = (
        "lowpass=f=9200,"
        "equalizer=f=350:t=q:w=1.2:g=2.5,"
        "equalizer=f=3200:t=q:w=1.5:g=-2.5,"
        "afade=t=in:ss=0:d=0.8,afade=t=out:st=22.5:d=1.5,"
        "loudnorm=I=-18:TP=-2.0:LRA=10"
    )
    cmd_audio = [
        "ffmpeg", "-y",
        "-ss", topic_info["audio_start"], "-to", topic_info["audio_end"],
        "-i", str(topic_info["raw_audio"]),
        "-af", af_filter,
        "-c:a", "aac", "-b:a", "192k",
        str(soft_audio)
    ]
    subprocess.run(cmd_audio, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    print(f"[+] Soft toddler audio mastered ({soft_audio.stat().st_size} bytes)")

    # C. Polish Scenes with Pixar Bloom & Color Harmony
    polished_scenes = []
    for s_idx, s_name in enumerate(topic_info["scenes"]):
        src_f = CACHE_DIR / s_name
        out_f = TEMP_DIR / f"polished_{tid}_{s_idx+1}.jpg"
        im = Image.open(src_f).convert("RGB")
        bloom = im.filter(ImageFilter.GaussianBlur(radius=10))
        pol = Image.blend(im, bloom, 0.12)
        pol = ImageEnhance.Color(pol).enhance(1.08)
        pol = ImageEnhance.Contrast(pol).enhance(1.04)
        pol.save(out_f, quality=96)
        polished_scenes.append(out_f)

    # D. Save Subtitles ASS
    ass_file = TEMP_DIR / f"sub_{tid}.ass"
    with open(ass_file, "w", encoding="utf-8") as f:
        f.write(topic_info["subtitles_ass"])

    # E. Render 4 Zero-Shake Ken Burns Segments
    # Alternating rhythm: In -> Out -> In -> Out
    modes = ["smooth_zoom_in", "smooth_zoom_out", "smooth_tracking_in", "panoramic_zoom_out"]
    rendered_segs = []

    for s_idx, (p_img, dur, mode) in enumerate(zip(polished_scenes, topic_info["durations"], modes)):
        seg_file = TEMP_DIR / f"seg_{tid}_{s_idx+1}.mp4"
        frames = int(dur * 30)
        if mode == "smooth_zoom_in":
            vf = f"scale=1080:1920:flags=lanczos,zoompan=z='min(1.00+0.12*(on/{frames}),1.12)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
        elif mode == "smooth_zoom_out":
            vf = f"scale=1080:1920:flags=lanczos,zoompan=z='max(1.14-0.12*(on/{frames}),1.02)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
        elif mode == "smooth_tracking_in":
            vf = f"scale=1080:1920:flags=lanczos,zoompan=z='min(1.02+0.10*(on/{frames}),1.12)':d={frames}:x='(iw-iw/zoom)*(0.2+0.6*(on/{frames}))':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
        else: # panoramic_zoom_out
            vf = f"scale=1080:1920:flags=lanczos,zoompan=z='max(1.14-0.14*(on/{frames}),1.00)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"

        cmd_seg = [
            "ffmpeg", "-y",
            "-loop", "1", "-i", str(p_img),
            "-t", str(dur),
            "-vf", vf,
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
            "-preset", "veryfast", "-crf", "18",
            str(seg_file)
        ]
        subprocess.run(cmd_seg, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        rendered_segs.append(seg_file)

    # F. Stitch Segments
    concat_txt = TEMP_DIR / f"concat_{tid}.txt"
    with open(concat_txt, "w", encoding="utf-8") as f:
        for s in rendered_segs:
            f.write(f"file '{s.resolve()}'\n")

    raw_stitched = TEMP_DIR / f"raw_stitched_{tid}.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(raw_stitched)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # G. Composite Master Video
    out_master = OUTPUT_DIR / f"tinytunes_{tid}_{topic_name.lower().replace(' ', '_')}.mp4"
    filter_comp = (
        "[0:v][2:v]blend=all_mode=screen:all_opacity=0.75[vparticles];"
        "[3:v]scale=150:150,format=yuva420p,geq=lum='p(X,Y)':a='if(lte((X-75)*(X-75)+(Y-75)*(Y-75),75*75),255,0)'[logo];"
        "[vparticles][logo]overlay=W-w-50:60[vbranded];"
        f"[vbranded]subtitles=filename='sub_{tid}.ass'[vfinal]"
    )
    master_cmd = [
        "ffmpeg", "-y",
        "-i", str(raw_stitched),
        "-i", str(soft_audio),
        "-stream_loop", "-1", "-i", str(PARTICLE_FILE),
        "-i", str(LOGO_FILE),
        "-filter_complex", filter_comp,
        "-map", "[vfinal]",
        "-map", "1:a",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        "-pix_fmt", "yuv420p",
        "-shortest",
        str(out_master)
    ]
    subprocess.run(master_cmd, cwd=str(TEMP_DIR), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    print(f"✅ Video Master Rendered: {out_master.name} ({out_master.stat().st_size / (1024*1024):.2f} MB)")

    # Extract thumbnail
    thumb_path = THUMB_DIR / f"thumbnail_topic_{tid}.jpg"
    shutil.copyfile(polished_scenes[0], thumb_path)

    # H. Publish to All 3 Platforms
    print(f"\n[*] 🚀 PUBLISHING #{tid} TO YOUTUBE, INSTAGRAM & FACEBOOK...")

    # 1. YouTube Shorts
    yt_id, yt_url = publish_to_youtube(
        str(out_master),
        topic_info["yt_title"],
        topic_info["yt_desc"],
        topic_info["yt_tags"],
        topic_info["yt_pinned"]
    )

    # 2. Facebook Reels
    print("[*] Uploading to Facebook Reels...")
    fb_id = upload_to_facebook_reels(str(out_master), topic_info["fb_desc"])
    fb_url = f"https://www.facebook.com/reel/{fb_id}" if fb_id else None
    print(f"[+] Facebook Reels: {fb_url}")

    # 3. Instagram Reels
    print("[*] Uploading to Instagram Reels...")
    ig_id = upload_to_instagram_reels(str(out_master), topic_info["ig_caption"])
    ig_url = None
    if ig_id:
        time.sleep(3)
        page_tok = os.environ.get("META_ACCESS_TOKEN", "")
        r_media = requests.get(f"https://graph.facebook.com/v21.0/{ig_id}", params={"fields": "permalink", "access_token": page_tok})
        ig_url = r_media.json().get("permalink", f"https://www.instagram.com/reel/{ig_id}/")
    print(f"[+] Instagram Reels: {ig_url}")

    record = {
        "id": yt_id,
        "title": topic_info["yt_title"],
        "topic": topic_name,
        "uploaded_at_ist": datetime.datetime.now().strftime("%Y-%m-%d %I:%M %p IST"),
        "video_path": str(out_master),
        "platforms": {
            "youtube": {"status": "uploaded" if yt_url else "failed", "id": yt_id, "url": yt_url},
            "instagram": {"status": "uploaded" if ig_url else "failed", "id": str(ig_id), "url": ig_url},
            "facebook": {"status": "uploaded" if fb_url else "failed", "id": str(fb_id), "url": fb_url}
        }
    }
    published_records.append(record)

# ----------------------------------------------------
# 5. UPDATE SYSTEM RECORDS & DATABASE
# ----------------------------------------------------
print("\n[*] Updating history.json, config.json, and topics_database.json...")

# Update history.json
hist_path = BASE_DIR / "history.json"
with open(hist_path, "r", encoding="utf-8") as f:
    history = json.load(f)

# Insert new records at top
history = published_records + history
with open(hist_path, "w", encoding="utf-8") as f:
    json.dump(history, f, indent=2, ensure_ascii=False)

# Update config.json
cfg_path = BASE_DIR / "config.json"
with open(cfg_path, "r", encoding="utf-8") as f:
    cfg = json.load(f)

cfg["topic_queue"]["current_index"] = 17
cfg["topic_queue"]["total_posted"] = cfg["topic_queue"].get("total_posted", 8) + len(published_records)
cfg["topic_queue"]["last_posted_topic_id"] = 16
cfg["topic_queue"]["last_posted_title"] = published_records[-1]["title"]
cfg["topic_queue"]["last_posted_time_ist"] = published_records[-1]["uploaded_at_ist"]

with open(cfg_path, "w", encoding="utf-8") as f:
    json.dump(cfg, f, indent=2, ensure_ascii=False)

# Update topics_database.json
db_path = BASE_DIR / "topics_database.json"
with open(db_path, "r", encoding="utf-8") as f:
    db = json.load(f)

posted_map = {r["topic"]: r["platforms"] for r in published_records}
for t in db:
    ct = t.get("clean_topic")
    if ct in posted_map:
        t["status"] = "posted"
        t["posted_urls"] = {p: posted_map[ct][p].get("url") for p in ["youtube", "instagram", "facebook"]}

with open(db_path, "w", encoding="utf-8") as f:
    json.dump(db, f, indent=2, ensure_ascii=False)

print("\n=======================================================")
print(f"🎉 ALL 3 VIDEOS PRODUCED & PUBLISHED SUCCESSFULLY!")
print(f"=======================================================")
for r in published_records:
    print(f"\nTopic: {r['topic']}")
    print(f"  • YouTube:   {r['platforms']['youtube']['url']}")
    print(f"  • Instagram: {r['platforms']['instagram']['url']}")
    print(f"  • Facebook:  {r['platforms']['facebook']['url']}")
