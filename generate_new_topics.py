"""
NEW EDUCATIONAL VIDEOS BATCH:
- Animals (Dog, Cat, Elephant, Lion, Rabbit)
- Colors (Red, Blue, Yellow, Green, Purple)
- Shapes (Circle, Square, Triangle, Star, Heart)

Each video:
- 4 Flux-generated 3D cartoon scenes
- AI sung song via Minimax Music-01
- Karaoke word-by-word subtitles (Poppins Bold, Yellow #FFD300 active)
- Safe-zone layout (hook top, blank middle, subtitle bottom)
- Logo watermark
"""

import os, time, json, subprocess, requests
from pathlib import Path
import sys

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))
TEMP = BASE_DIR / "temp"
OUTPUT = BASE_DIR / "output"
ASSETS = BASE_DIR / "assets"
FONTS = (ASSETS / "fonts").as_posix()
CACHE_IMG = BASE_DIR / "cache" / "topic_images"
LOGO = ASSETS / "logo.jpg"
ARTIFACT_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\brain\db3b089e-3ad1-4113-9197-8849a71fc6f7")

env = {}
for line in (BASE_DIR / ".env").read_text().splitlines():
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"')

REPLICATE_TOKEN = env["REPLICATE_API_TOKEN"]
GEMINI_KEY = env["GEMINI_API_KEY"]

# ============================================================
# TOPIC DEFINITIONS
# ============================================================

TOPICS = {
    "animals": {
        "hook": "LEARN ANIMAL NAMES!",
        "scenes": [
            {
                "name": "dog",
                "prompt": "cute friendly cartoon 3D dog puppy with big eyes wagging tail, Pixar style, colorful, studio background, 9:16 portrait",
                "lyric_verse": "The puppy says woof, woof, WOOF!"
            },
            {
                "name": "cat",
                "prompt": "cute fluffy cartoon 3D cat kitten with big eyes and whiskers, Pixar style, soft background, 9:16 portrait",
                "lyric_verse": "The kitty says meow, meow, MEOW!"
            },
            {
                "name": "elephant",
                "prompt": "cute baby cartoon 3D elephant with big ears and long trunk, Pixar Disney style, happy, colorful jungle, 9:16 portrait",
                "lyric_verse": "The elephant goes trumpet, TRUMPET!"
            },
            {
                "name": "lion",
                "prompt": "cute friendly cartoon 3D baby lion with fluffy mane, Pixar style, smiling, sunny savanna background, 9:16 portrait",
                "lyric_verse": "The lion goes ROAR, roar, ROAR!"
            },
        ],
        "song_lyrics": """##
The puppy says woof woof woof!
The kitty says meow meow meow!
The elephant goes trumpet trumpet!
The lion goes roar roar ROAR!

Woof woof, meow meow, trumpet ROAR!
Tiny Tunes World loves animals more!
##""",
        "output_name": "PREVIEW_ONLY_animals_safe_zone_master",
        "ig_caption": (
            "🐶 LEARN ANIMAL NAMES! 🐱🐘🦁\n\n"
            "Dog, Cat, Elephant & Lion — sing along with Tiny Tunes World! 🎵\n\n"
            "What sound does YOUR favourite animal make? 👇🐾\n\n"
            "#TinyTunesWorld #AnimalNames #AnimalSounds #KidsSongs #LearnAnimals "
            "#ToddlerLearning #KidsReels #Shorts #NurseryRhymes"
        ),
    },
    "colors": {
        "hook": "LEARN COLORS!",
        "scenes": [
            {
                "name": "red",
                "prompt": "cute 3D cartoon character painted red, holding big red apple, Pixar style, bright red background, 9:16 portrait",
                "lyric_verse": "Red red red! Apple is RED!"
            },
            {
                "name": "blue",
                "prompt": "cute 3D cartoon character painted blue, holding blue balloon, Pixar style, blue sky background, 9:16 portrait",
                "lyric_verse": "Blue blue blue! Sky is BLUE!"
            },
            {
                "name": "yellow",
                "prompt": "cute 3D cartoon character painted yellow, holding yellow banana, Pixar style, sunny yellow background, 9:16 portrait",
                "lyric_verse": "Yellow yellow! Sun is YELLOW!"
            },
            {
                "name": "green",
                "prompt": "cute 3D cartoon character painted green, holding green frog, Pixar style, green grass meadow background, 9:16 portrait",
                "lyric_verse": "Green green green! Grass is GREEN!"
            },
        ],
        "song_lyrics": """##
Red red red, apple is red!
Blue blue blue, the sky is blue!
Yellow yellow, the sun is yellow!
Green green green, the grass is green!

Red and blue and yellow and green!
Tiny Tunes World, the best you have seen!
##""",
        "output_name": "PREVIEW_ONLY_colors_safe_zone_master",
        "ig_caption": (
            "🔴 LEARN COLORS! 🔵🟡🟢\n\n"
            "Red, Blue, Yellow & Green — sing the colors with Tiny Tunes World! 🎵\n\n"
            "Which color is your favourite? Tell us below! 🌈\n\n"
            "#TinyTunesWorld #LearnColors #ColorSong #KidsSongs #ToddlerLearning "
            "#KidsReels #Shorts #NurseryRhymes #EducationalKids"
        ),
    },
    "shapes": {
        "hook": "LEARN SHAPES!",
        "scenes": [
            {
                "name": "circle",
                "prompt": "cute 3D cartoon circle character with happy face, holding round ball, Pixar style, colorful background, 9:16 portrait",
                "lyric_verse": "Circle circle, nice and round!"
            },
            {
                "name": "square",
                "prompt": "cute 3D cartoon square character with happy face, holding present box, Pixar style, colorful background, 9:16 portrait",
                "lyric_verse": "Square square, four sides found!"
            },
            {
                "name": "triangle",
                "prompt": "cute 3D cartoon triangle character with happy face, like a pizza slice, Pixar style, colorful background, 9:16 portrait",
                "lyric_verse": "Triangle, one two three!"
            },
            {
                "name": "star",
                "prompt": "cute 3D cartoon golden glowing star character with happy face and sparkles, Pixar style, night sky background, 9:16 portrait",
                "lyric_verse": "Star star, shine for me!"
            },
        ],
        "song_lyrics": """##
Circle circle, nice and round!
Square square, four sides found!
Triangle, one two three!
Star star, shine for me!

Circle square triangle star!
Tiny Tunes World, that is what we are!
##""",
        "output_name": "PREVIEW_ONLY_shapes_safe_zone_master",
        "ig_caption": (
            "⭕ LEARN SHAPES! 🔲🔺⭐\n\n"
            "Circle, Square, Triangle & Star — sing the shapes with Tiny Tunes World! 🎵\n\n"
            "Can you spot these shapes around your home? 🏠✨\n\n"
            "#TinyTunesWorld #LearnShapes #ShapesSong #KidsSongs #ToddlerLearning "
            "#KidsReels #Shorts #NurseryRhymes #EducationalKids"
        ),
    },
}

from motion_engine import ParallaxMotionEngine

def generate_scene_image_gemini(prompt, out_path):
    """Use Replicate Flux Schnell to generate a 9:16 scene image."""
    import replicate, urllib.request
    
    client = replicate.Client(api_token=REPLICATE_TOKEN)
    model_str = "black-forest-labs/flux-schnell:c846a69991daf4c0e5d016514849d14ee5b2e6846ce6b9d6f21369e564cfe51e"
    
    full_prompt = (
        f"Pixar Disney 3D animation style, {prompt}, "
        "vibrant colors, clean background, cute and friendly for toddlers aged 2-5, "
        "vertical 9:16 aspect ratio, studio quality, smooth lighting, NO text in image, "
        "flawless Disney Pixar aesthetic, 3D character design"
    )
    
    output = client.run(
        model_str,
        input={"prompt": full_prompt, "aspect_ratio": "9:16", "output_format": "jpg", "output_quality": 95}
    )
    
    url = output[0].url if hasattr(output[0], "url") else str(output[0])
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req) as resp:
        with open(out_path, "wb") as f:
            f.write(resp.read())
    
    print(f"    ✅ Scene image saved: {Path(out_path).name}")
    return True

def generate_ai_sung_song(lyrics, style_ref_path, out_mp3_path):
    """Generate AI sung song via Replicate Minimax Music-01."""
    headers = {"Authorization": f"Token {REPLICATE_TOKEN}", "Content-Type": "application/json"}
    
    # Upload style reference
    with open(style_ref_path, "rb") as f:
        up_r = requests.post(
            "https://api.replicate.com/v1/files",
            headers={"Authorization": f"Token {REPLICATE_TOKEN}"},
            files={"content": (Path(style_ref_path).name, f, "audio/mpeg")}
        ).json()
    ref_url = up_r.get("urls", {}).get("get") or up_r.get("url")
    print(f"    Style ref uploaded: {ref_url[:60]}...")
    
    # Create prediction
    pred_r = requests.post(
        "https://api.replicate.com/v1/models/minimax/music-01/predictions",
        headers=headers,
        json={"input": {"lyrics": lyrics, "song_file": ref_url}}
    ).json()
    pred_id = pred_r.get("id")
    print(f"    Minimax prediction: {pred_id}")
    
    # Poll
    for _ in range(60):
        time.sleep(5)
        status_r = requests.get(
            f"https://api.replicate.com/v1/predictions/{pred_id}",
            headers=headers
        ).json()
        status = status_r.get("status")
        print(f"    Song status: {status}")
        if status == "succeeded":
            audio_url = status_r["output"]
            if isinstance(audio_url, list):
                audio_url = audio_url[0]
            # Download
            audio_data = requests.get(audio_url, timeout=60).content
            with open(out_mp3_path, "wb") as f:
                f.write(audio_data)
            print(f"    ✅ Song downloaded: {Path(out_mp3_path).name} ({len(audio_data)} bytes)")
            return True
        if status == "failed":
            print(f"    ✗ Song generation failed: {status_r.get('error')}")
            return False
    
    print("    ✗ Song timed out")
    return False

def master_audio(raw_mp3, out_aac, duration):
    """EQ de-harsh + compression + loudnorm mastering."""
    audio_filter = (
        "equalizer=f=250:g=2.0:width_type=o:w=1.0,"
        "equalizer=f=3500:g=-3.5:width_type=o:w=1.0,"
        "equalizer=f=7500:g=-3.0:width_type=o:w=1.0,"
        "lowpass=f=12000,"
        "acompressor=threshold=-18dB:ratio=2:attack=20:release=250,"
        f"afade=t=in:ss=0:d=0.2,afade=t=out:st={duration-1.5:.1f}:d=1.5,"
        "loudnorm=I=-17.8:TP=-2.5:LRA=8.0"
    )
    subprocess.run([
        "ffmpeg", "-y", "-i", str(raw_mp3),
        "-af", audio_filter,
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        str(out_aac)
    ], check=True)
    print(f"    ✅ Mastered audio: {Path(out_aac).name}")

def build_parallax_scenes(scene_images, durations, slug):
    """Generate 2.5D parallax segments for each scene."""
    engine = ParallaxMotionEngine(width=1080, height=1920, fps=30)
    seg_files = []
    for i, (img_path, dur) in enumerate(zip(scene_images, durations)):
        seg_path = TEMP / f"{slug}_seg{i+1}.mp4"
        effect = ["zoom_in", "pan_right", "zoom_out", "beat_pulse"][i % 4]
        engine.generate_single_scene_motion(str(img_path), duration=dur, effect=effect, output_path=str(seg_path))
        print(f"    ✅ Parallax segment {i+1}: {seg_path.name}")
        seg_files.append(seg_path)
    return seg_files

def concatenate_segments(seg_files, concat_out):
    """Concatenate segments via ffmpeg concat demuxer."""
    concat_txt = TEMP / f"concat_{Path(concat_out).stem}.txt"
    with open(concat_txt, "w") as f:
        for seg in seg_files:
            f.write(f"file '{seg.as_posix()}'\n")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(concat_txt),
        "-c", "copy", str(concat_out)
    ], check=True)
    print(f"    ✅ Concatenated: {Path(concat_out).name}")

def build_ass_subtitles(hook_text, lyric_lines, ass_path):
    """
    Build ASS subtitle file with safe-zone layout:
    - TopHook at y=160px (Alignment 8, MarginV 160)
    - Subtitles at y~1640px (Alignment 2, MarginV 280)
    - Active keyword in Golden Yellow #FFD300
    
    lyric_lines: list of (start_sec, end_sec, text, highlight_word_index)
    """
    header = """[Script Info]
Title: Educational Safe Zone Master
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TopHook,Poppins,64,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3.5,2,8,30,30,160,1
Style: Subtitle,Poppins,58,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3.5,2,2,40,40,280,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    
    total_dur = max(e for _, e, _, _ in lyric_lines) if lyric_lines else 30.0
    
    def ts(sec):
        h = int(sec // 3600)
        m = int((sec % 3600) // 60)
        s = sec % 60
        return f"{h}:{m:02d}:{s:05.2f}"
    
    events = [f"Dialogue: 0,{ts(0)},{ts(total_dur)},TopHook,,0,0,0,,{hook_text}\n"]
    
    for start, end, text, highlight_idx in lyric_lines:
        words = text.split()
        colored_words = []
        for i, word in enumerate(words):
            if i == highlight_idx:
                colored_words.append(r"{\c&H0000D3FF&}" + word + r"{\c&H00FFFFFF&}")
            else:
                colored_words.append(word)
        colored_text = " ".join(colored_words)
        events.append(f"Dialogue: 0,{ts(start)},{ts(end)},Subtitle,,0,0,0,,{colored_text}\n")
    
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(header)
        f.writelines(events)
    
    print(f"    ✅ ASS subtitles: {Path(ass_path).name}")

def encode_final_master(concat_video, mastered_audio, ass_path, logo_path, out_path):
    """Encode final master with subtitles + logo watermark."""
    ass_posix = Path(ass_path).as_posix().replace(":", "\\:")
    fonts_posix = FONTS.replace(":", "\\:")
    
    filter_complex = (
        f"[2:v]scale=130:130,format=yuva420p,"
        f"geq=lum='p(X,Y)':a='if(lte((X-65)*(X-65)+(Y-65)*(Y-65),65*65),255,0)'[logo];"
        f"[0:v][logo]overlay=W-w-50:60[vbranded];"
        f"[vbranded]subtitles='{ass_posix}':fontsdir='{fonts_posix}'[vfinal]"
    )
    
    # Get video duration
    dur_r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(mastered_audio)],
        capture_output=True, text=True
    )
    duration = float(dur_r.stdout.strip())
    
    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(concat_video),
        "-i", str(mastered_audio),
        "-i", str(logo_path),
        "-filter_complex", filter_complex,
        "-map", "[vfinal]",
        "-map", "1:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17",
        "-c:a", "aac", "-b:a", "192k",
        "-pix_fmt", "yuv420p",
        "-t", str(duration),
        str(out_path)
    ], check=True)
    print(f"    ✅ Master encoded: {Path(out_path).name} ({Path(out_path).stat().st_size/1024/1024:.1f} MB)")

def extract_review_frames(master_path, slug):
    """Extract 4 frames at key moments for review."""
    timestamps = ["00:00:03.00", "00:00:08.00", "00:00:14.00", "00:00:20.00"]
    frame_paths = []
    for i, ts in enumerate(timestamps):
        frame_out = ARTIFACT_DIR / f"{slug}_frame{i+1}.jpg"
        subprocess.run([
            "ffmpeg", "-y", "-ss", ts, "-i", str(master_path),
            "-frames:v", "1", "-q:v", "2", str(frame_out)
        ], check=True)
        frame_paths.append(frame_out)
        print(f"    ✅ Review frame {i+1}: {frame_out.name}")
    return frame_paths

# ============================================================
# STYLE REF (use the existing baa_raw.mp3 we already have)
# ============================================================
STYLE_REF = BASE_DIR / "output" / "tinytunes_5_baa_black_sheep_remastered.mp4"
# If mp3 ref needed, use existing minimax mp3
STYLE_REF_MP3 = TEMP / "minimax_sung_vehicles_full.mp3"

# ============================================================
# PROCESS EACH TOPIC
# ============================================================
all_results = {}

for topic_key, topic in TOPICS.items():
    print(f"\n{'='*70}")
    print(f"🎬 GENERATING TOPIC: {topic_key.upper()}")
    print(f"{'='*70}")
    
    slug = topic_key
    scenes = topic["scenes"]
    n_scenes = len(scenes)
    
    # --- STEP 1: Generate scene images ---
    print(f"\n--- STEP 1: Scene Image Generation ---")
    scene_img_paths = []
    for i, scene in enumerate(scenes):
        img_path = CACHE_IMG / f"{slug}_scene{i+1}.jpg"
        if img_path.exists():
            print(f"  ✓ Scene {i+1} already exists: {img_path.name}")
        else:
            print(f"  → Generating scene {i+1}: {scene['name']}...")
            ok = generate_scene_image_gemini(scene["prompt"], img_path)
            if not ok:
                # Fallback: use an existing image
                fallback = list(CACHE_IMG.glob("*.jpg"))[0]
                import shutil
                shutil.copy(str(fallback), str(img_path))
                print(f"  ⚠️  Used fallback image for scene {i+1}")
        scene_img_paths.append(img_path)
    
    # --- STEP 2: Generate AI Sung Song ---
    print(f"\n--- STEP 2: AI Sung Song Generation ---")
    raw_mp3 = TEMP / f"{slug}_sung_raw.mp3"
    mastered_aac = TEMP / f"{slug}_sung_mastered.aac"
    
    if not raw_mp3.exists():
        ok = generate_ai_sung_song(topic["song_lyrics"], str(STYLE_REF_MP3), str(raw_mp3))
        if not ok:
            print(f"  ✗ Song failed for {topic_key}, skipping!")
            continue
    else:
        print(f"  ✓ Song already exists: {raw_mp3.name}")
    
    # Get song duration
    dur_r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(raw_mp3)],
        capture_output=True, text=True
    )
    song_duration = float(dur_r.stdout.strip())
    print(f"  Song duration: {song_duration:.2f}s")
    
    # --- STEP 3: Master audio ---
    print(f"\n--- STEP 3: Audio Mastering ---")
    if not mastered_aac.exists():
        master_audio(raw_mp3, mastered_aac, song_duration)
    else:
        print(f"  ✓ Mastered audio already exists: {mastered_aac.name}")
    
    # --- STEP 4: Generate parallax video segments ---
    print(f"\n--- STEP 4: Parallax Video Generation ---")
    # Distribute song duration equally across scenes
    per_scene_dur = song_duration / n_scenes
    durations = [per_scene_dur] * (n_scenes - 1) + [song_duration - per_scene_dur * (n_scenes - 1)]
    
    concat_video = TEMP / f"{slug}_concat.mp4"
    if not concat_video.exists():
        seg_files = build_parallax_scenes(scene_img_paths, durations, slug)
        concatenate_segments(seg_files, concat_video)
    else:
        print(f"  ✓ Concat video already exists: {concat_video.name}")
    
    # --- STEP 5: Build ASS subtitles ---
    print(f"\n--- STEP 5: Subtitle Generation ---")
    ass_path = TEMP / f"{slug}_karaoke.ass"
    
    # Build lyric timing from scene durations
    lyric_lines = []
    t = 0.5  # slight intro delay
    for i, (scene, dur) in enumerate(zip(scenes, durations)):
        verse_words = scene["lyric_verse"].split()
        # Show verse in 2 halves
        half = len(verse_words) // 2
        half_dur = dur / 2.5
        
        line1_words = verse_words[:half] if half > 0 else verse_words
        line2_words = verse_words[half:] if half > 0 else []
        
        lyric_lines.append((t, t + half_dur, " ".join(line1_words), len(line1_words) - 1))
        if line2_words:
            lyric_lines.append((t + half_dur, t + half_dur * 2, " ".join(line2_words), len(line2_words) - 1))
        
        t += dur
    
    # Chorus lines (last 8 seconds)
    chorus_start = song_duration - 8.0
    lyric_lines.append((chorus_start, chorus_start + 3.5, "SING ALONG WITH US!", 2))
    lyric_lines.append((chorus_start + 3.5, song_duration - 0.5, "TINY TUNES WORLD!", 1))
    
    build_ass_subtitles(topic["hook"], lyric_lines, ass_path)
    
    # --- STEP 6: Encode final master ---
    print(f"\n--- STEP 6: Encode Final Master ---")
    master_out = OUTPUT / f"{topic['output_name']}.mp4"
    encode_final_master(concat_video, mastered_aac, ass_path, LOGO, master_out)
    
    # --- STEP 7: Extract review frames ---
    print(f"\n--- STEP 7: Extract Review Frames ---")
    frame_paths = extract_review_frames(master_out, slug)
    
    all_results[topic_key] = {
        "master": str(master_out),
        "frames": [str(p) for p in frame_paths],
        "duration": song_duration,
        "size_mb": master_out.stat().st_size / 1024 / 1024,
    }
    
    print(f"\n✅ {topic_key.upper()} COMPLETE! → {master_out.name}")

# Save results summary
results_path = ARTIFACT_DIR / "new_videos_results.json"
with open(results_path, "w") as f:
    json.dump(all_results, f, indent=2)
print(f"\n\n{'='*70}")
print(f"ALL TOPICS DONE! Results saved to: {results_path}")
print(f"{'='*70}")
for k, v in all_results.items():
    print(f"  🎬 {k}: {v['size_mb']:.1f}MB, {v['duration']:.1f}s")
