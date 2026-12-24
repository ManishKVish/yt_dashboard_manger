"""
produce_number_series.py
========================
Generate 10 counting videos (Numbers 1 to 10, 1 video per number) for Tiny Tunes World.
- Bright pastel 2.5D animated background + bouncing stars & clouds
- Cheerful child narration (edge-tts en-US-AnaNeural) + gentle xylophone melody bed
- Huge 3D glossy Number + exact 1..10 cute illustrated objects popping in 1-by-1 as counted
- Output: output/tinytunes/numbers/number_01_one.mp4 ... number_10_ten.mp4 + covers
- Auto-queues all 10 into channels/tinytunes/queue_database.json as SCHEDULED
"""

import asyncio
import json
import math
import random
import shutil
import subprocess
import sys
from pathlib import Path

import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "output" / "tinytunes" / "numbers"
OUT_DIR.mkdir(parents=True, exist_ok=True)
QUEUE_PATH = BASE_DIR / "channels" / "tinytunes" / "queue_database.json"

sys.path.insert(0, str(BASE_DIR))
from growth_optimizer import generate_high_ctr_thumbnail

W, H, FPS = 1080, 1920, 30
FONT_HEAD = r"C:\Windows\Fonts\impact.ttf"
FONT_NUM = r"C:\Windows\Fonts\arialbd.ttf"
FONT_SUB = r"C:\Windows\Fonts\segoeuib.ttf"

NUMBERS_SPEC = [
    (1, "One", "Apple", (239, 68, 68), (254, 240, 240), (255, 195, 195)),
    (2, "Two", "Ducks", (245, 158, 11), (255, 250, 224), (253, 230, 138)),
    (3, "Three", "Cars", (59, 130, 246), (235, 245, 255), (191, 219, 254)),
    (4, "Four", "Cupcakes", (236, 72, 153), (255, 240, 248), (251, 207, 232)),
    (5, "Five", "Stars", (234, 179, 8), (254, 252, 232), (254, 240, 138)),
    (6, "Six", "Frogs", (16, 185, 129), (236, 253, 245), (167, 243, 208)),
    (7, "Seven", "Balloons", (168, 85, 247), (245, 240, 255), (233, 213, 255)),
    (8, "Eight", "Fish", (249, 115, 22), (255, 247, 237), (254, 215, 170)),
    (9, "Nine", "Butterflies", (139, 92, 246), (243, 240, 255), (221, 214, 254)),
    (10, "Ten", "Cookies", (180, 83, 9), (254, 246, 235), (253, 216, 175)),
]


def get_font(path: str, size: int):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


async def _tts_async(text: str, out_mp3: Path):
    comm = edge_tts.Communicate(text, "en-US-AnaNeural", rate="-5%", pitch="+6Hz")
    await comm.save(str(out_mp3))


def make_narration(num: int, word: str, item_name: str, out_mp3: Path):
    counts = ", ".join(str(i) for i in range(1, num + 1))
    text = (
        f"Let's count to {num}! Number {num}! {word}! "
        f"Count the {item_name} with me! {counts}! "
        f"Yay! {num} {item_name}! Great job!"
    )
    asyncio.run(_tts_async(text, out_mp3))


def get_audio_duration(path: Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(res.stdout.strip())


def make_bgm_wav(duration: float, out_wav: Path):
    sr = 44100
    n = int(sr * duration)
    tt = np.linspace(0, duration, n, endpoint=False)
    notes = [523.25, 659.25, 783.99, 1046.50, 783.99, 659.25, 587.33, 698.46]
    sig = np.zeros(n, dtype=np.float64)
    beat = 0.45
    t_cur = 0.0
    idx = 0
    while t_cur < duration - 0.1:
        i0 = int(t_cur * sr)
        ds = min(int(0.40 * sr), n - i0)
        lt = np.linspace(0, ds / sr, ds, endpoint=False)
        f = notes[idx % len(notes)]
        sig[i0:i0 + ds] += 0.14 * np.exp(-lt * 6.5) * (np.sin(2 * np.pi * f * lt) + 0.25 * np.sin(2 * np.pi * 2 * f * lt))
        t_cur += beat
        idx += 1
    sig += 0.04 * np.sin(2 * np.pi * 130.81 * tt)
    pcm = np.clip(sig * 32767.0, -32767, 32767).astype(np.int16)
    import wave
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def mix_audio(voice_mp3: Path, bgm_wav: Path, out_m4a: Path):
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(voice_mp3), "-i", str(bgm_wav),
        "-filter_complex", "[1:a]volume=0.28[b];[0:a][b]amix=inputs=2:duration=first:dropout_transition=1[a]",
        "-map", "[a]", "-c:a", "aac", "-b:a", "192k", str(out_m4a)
    ], check=True)


def draw_cute_item(d: ImageDraw.ImageDraw, cx: int, cy: int, r: int, col, idx: int):
    """Draw a bright, kid-friendly glossy badge/object at (cx, cy)."""
    # Soft shadow
    d.ellipse([cx - r + 6, cy - r + 10, cx + r + 6, cy + r + 10], fill=(0, 0, 0, 35))
    # Glossy colored circle
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col, outline=(255, 255, 255), width=6)
    # Highlight arc
    d.ellipse([cx - int(r * 0.65), cy - int(r * 0.72), cx + int(r * 0.2), cy - int(r * 0.15)], fill=(255, 255, 255, 110))
    # Count number inside object
    fn = get_font(FONT_NUM, max(28, int(r * 0.92)))
    d.text((cx, cy), str(idx), font=fn, fill=(255, 255, 255), stroke_width=4, stroke_fill=(30, 41, 59), anchor="mm")


def render_one_number(num: int, word: str, item_name: str, accent_col, bg_top, bg_bot) -> dict:
    slug = f"number_{num:02d}_{word.lower()}"
    out_mp4 = OUT_DIR / f"{slug}.mp4"
    thumb_jpg = OUT_DIR / f"{slug}_cover.jpg"
    voice_mp3 = OUT_DIR / f"tmp_{slug}.mp3"
    bgm_wav = OUT_DIR / f"tmp_{slug}_bgm.wav"
    mix_m4a = OUT_DIR / f"tmp_{slug}.m4a"

    make_narration(num, word, item_name, voice_mp3)
    dur = max(14.0, get_audio_duration(voice_mp3) + 0.8)
    make_bgm_wav(dur, bgm_wav)
    mix_audio(voice_mp3, bgm_wav, mix_m4a)

    total_frames = int(dur * FPS)
    count_start = min(4.2, dur * 0.30)
    count_end = max(count_start + 2.0, dur - 2.6)

    f_title = get_font(FONT_HEAD, 108)
    f_big_num = get_font(FONT_HEAD, 310)
    f_word = get_font(FONT_HEAD, 88)
    f_sub = get_font(FONT_SUB, 48)

    # Precompute item grid positions (centered in safe zone y=960..1540)
    cols = min(num, 5 if num > 6 else (3 if num > 2 else num))
    rows = math.ceil(num / cols)
    r_item = 78 if num <= 4 else (64 if num <= 6 else 56)
    gap_x = r_item * 2 + 34
    gap_y = r_item * 2 + 34
    positions = []
    for i in range(num):
        r_idx = i // cols
        c_idx = i % cols
        row_count = min(cols, num - r_idx * cols)
        x0 = 540 - ((row_count - 1) * gap_x) // 2
        y0 = 1140 - ((rows - 1) * gap_y) // 2
        positions.append((x0 + c_idx * gap_x, y0 + r_idx * gap_y))

    proc = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(mix_m4a),
        "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", str(out_mp4)
    ], stdin=subprocess.PIPE)

    # Prebuild static gradient background
    bg_base = Image.new("RGB", (W, H), bg_top)
    bd = ImageDraw.Draw(bg_base)
    for y in range(0, H, 8):
        u = y / H
        c = tuple(int(bg_top[k] * (1 - u) + bg_bot[k] * u) for k in range(3))
        bd.rectangle([0, y, W, min(H, y + 8)], fill=c)

    rng = random.Random(100 + num)
    stars = [(rng.randint(60, W - 60), rng.randint(240, H - 240), rng.uniform(0, 6.28), rng.randint(14, 28)) for _ in range(18)]

    for f in range(total_frames):
        t = f / FPS
        frame = bg_base.copy().convert("RGBA")
        d = ImageDraw.Draw(frame)

        # Floating pastel clouds & twinkling stars
        for sx, sy, ph, sr_sz in stars:
            sc = 0.65 + 0.35 * math.sin(t * 2.5 + ph)
            rr = max(6, int(sr_sz * sc))
            yy = sy + int(14 * math.sin(t * 1.4 + ph))
            d.ellipse([sx - rr, yy - rr, sx + rr, yy + rr], fill=(255, 255, 255, 165))

        # Top header banner
        d.rounded_rectangle([90, 150, 990, 275], radius=36, fill=(255, 255, 255, 235), outline=accent_col, width=6)
        d.text((540, 212), f"COUNT TO {num}!", font=f_title, fill=accent_col, stroke_width=4, stroke_fill=(30, 41, 59), anchor="mm")

        # Huge bouncing number in upper center
        bob = int(14 * math.sin(t * 3.2))
        d.text((540, 535 + bob), str(num), font=f_big_num, fill=accent_col, stroke_width=14, stroke_fill=(255, 255, 255), anchor="mm")
        d.text((540, 745 + bob), f"{word.upper()} {item_name.upper()}!", font=f_word, fill=(30, 41, 59), stroke_width=6, stroke_fill=(255, 255, 255), anchor="mm")

        # Counting items popping in 1-by-1
        shown = 0
        for i, (px, py) in enumerate(positions):
            t_pop = count_start + (count_end - count_start) * (i / max(1, num))
            if t >= t_pop:
                shown = i + 1
                u_pop = min(1.0, (t - t_pop) / 0.25)
                bounce = math.sin(u_pop * math.pi) * 0.22
                cur_r = max(12, int(r_item * (u_pop + bounce)))
                draw_cute_item(d, px, py, cur_r, accent_col, i + 1)

        # Bottom CTA pill
        d.rounded_rectangle([130, 1580, 950, 1690], radius=32, fill=accent_col, outline=(255, 255, 255), width=5)
        bottom_txt = f"{shown} / {num} {item_name.upper()}!" if shown > 0 else "COUNT WITH ME!"
        d.text((540, 1635), bottom_txt, font=f_sub, fill=(255, 255, 255), anchor="mm")

        proc.stdin.write(frame.convert("RGB").tobytes())

    proc.stdin.close()
    proc.wait()
    for p in (voice_mp3, bgm_wav, mix_m4a):
        p.unlink(missing_ok=True)

    generate_high_ctr_thumbnail(out_mp4, f"COUNT {num}! {word.upper()}!", "tinytunes", thumb_jpg)
    print(f"✅ Rendered {out_mp4.name} ({dur:.1f}s) | {thumb_jpg.name}", flush=True)
    return {
        "id": f"tt_num_{num:02d}",
        "slug": slug,
        "channel": "tinytunes",
        "title": f"Learn Number {num} ({word})! Count {num} {item_name} for Toddlers 🎵 #Shorts",
        "yt_title": f"Learn Number {num} ({word})! Count {num} {item_name} for Toddlers 🎵 #Shorts",
        "fb_title": f"Learn Number {num} ({word})! Count {num} {item_name} for Kids 🎵",
        "description": (
            f"🔢 Count from 1 to {num} with Tiny Tunes World!\n\n"
            f"Today's number is {num} ({word}) — let's count {num} {item_name} together!\n\n"
            "👶 Safe, bright & gentle learning for toddlers and preschoolers.\n"
            "✅ Subscribe for daily ABC & 123 songs!\n\n"
            "#Shorts #TinyTunes #NumbersForKids #LearnToCount #Toddlers #Preschool #123Song"
        ),
        "fb_caption": (
            f"🔢 Count to {num} ({word}) with Tiny Tunes World! Let's count {num} {item_name} together! "
            "🎵 #TinyTunes #LearnToCount #KidsLearning #Numbers"
        ),
        "ig_caption": (
            f"🔢 Count to {num} ({word})! Let's count {num} {item_name} together! 🎵\n\n"
            "#TinyTunes #LearnToCount #NumbersForKids #ToddlerLearning #Preschool"
        ),
        "tags": ["Learn To Count", f"Number {num}", "Numbers For Kids", "123 Song", "Tiny Tunes World", "Toddlers", "Preschool"],
        "video_file": out_mp4.name,
        "video_path": str(out_mp4),
        "thumbnail_file": thumb_jpg.name,
        "thumbnail_path": str(thumb_jpg),
        "cover_hook": f"NUMBER {num}!",
        "thumb_offset_ms": 0,
        "type": "tinytunes_counting_1_10",
        "is_image_only": False,
        "status": "SCHEDULED",
    }


def main():
    queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8")) if QUEUE_PATH.exists() else []
    shutil.copy2(QUEUE_PATH, QUEUE_PATH.with_suffix(".json.bak"))
    existing_ids = {q.get("id") for q in queue}
    max_order = max([q.get("order", 0) for q in queue], default=0)

    for num, word, item_name, accent_col, bg_top, bg_bot in NUMBERS_SPEC:
        item = render_one_number(num, word, item_name, accent_col, bg_top, bg_bot)
        if item["id"] not in existing_ids:
            max_order += 1
            item["order"] = max_order
            queue.append(item)
            existing_ids.add(item["id"])
        QUEUE_PATH.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")

    sched = [q for q in queue if q.get("status") == "SCHEDULED"]
    print(f"🎉 TinyTunes 1-10 complete! Total SCHEDULED: {len(sched)}", flush=True)


if __name__ == "__main__":
    main()
