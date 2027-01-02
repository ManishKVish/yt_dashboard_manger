"""Movie Budget & Box Office Breakdown Shorts Producer (9:16, 1080x1920, 30fps).

Includes:
  - Official movie posters (Wikipedia REST API, cached locally)
  - Funny animated meme reaction video background (assets/meme_broll/meme_fast_broll_01.mp4)
  - Rhythmic cinema BGM + meme SFX (vine_boom, bruh, faaa) + AndrewMultilingual narration
"""
import asyncio
import math
import struct
import subprocess
import sys
import time
import wave
from io import BytesIO
from pathlib import Path
import edge_tts
import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from growth_optimizer import generate_high_ctr_thumbnail

OUT_DIR = ROOT / "output" / "movies"
OUT_DIR.mkdir(parents=True, exist_ok=True)
POSTER_CACHE = OUT_DIR / "_posters"
POSTER_CACHE.mkdir(parents=True, exist_ok=True)
MEME_DIR = ROOT / "assets" / "meme_broll"
MEME_DIR.mkdir(parents=True, exist_ok=True)
MEME_SFX_DIR = ROOT.parent / "audio_assets" / "meme_sfx"
FONTS_DIR = Path(r"C:\Windows\Fonts")

W, H, FPS = 1080, 1920, 30
VOICE = "en-US-AndrewMultilingualNeural"

MEME_URLS = [
    ("absolute_cinema", "https://i.imgflip.com/8d317n.png"),
    ("disaster_girl", "https://i.imgflip.com/23ls.jpg"),
    ("drake", "https://i.imgflip.com/30b1gx.jpg"),
    ("woman_cat", "https://i.imgflip.com/345v97.jpg"),
    ("pablo", "https://i.imgflip.com/1c1uej.jpg"),
    ("trade_offer", "https://i.imgflip.com/54hjww.jpg"),
    ("batman_slap", "https://i.imgflip.com/9ehk.jpg"),
    ("spongebob", "https://i.imgflip.com/1otk96.jpg"),
]


def get_font(name: str, size: int):
    for cand in [FONTS_DIR / name, FONTS_DIR / "segoeuib.ttf", FONTS_DIR / "arialbd.ttf"]:
        if cand.exists():
            return ImageFont.truetype(str(cand), size)
    return ImageFont.load_default()


def ensure_meme_broll() -> Path:
    """Build a fast-cut, zoomed/animated 9:16 funny meme reaction video loop."""
    broll = MEME_DIR / "meme_fast_broll_01.mp4"
    if broll.exists() and broll.stat().st_size > 500_000:
        return broll

    hdr = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    imgs = []
    for name, url in MEME_URLS:
        p = MEME_DIR / f"{name}.jpg"
        if not p.exists():
            try:
                r = requests.get(url, headers=hdr, timeout=10)
                if r.status_code == 200 and len(r.content) > 1000:
                    Image.open(BytesIO(r.content)).convert("RGB").save(p, "JPEG", quality=92)
            except Exception as e:
                print(f"  [meme] {name} download note: {e}")
        if p.exists():
            imgs.append(Image.open(p).convert("RGB"))

    if not imgs:
        raise RuntimeError("No meme images available for background B-roll")

    clip_sec = 2.0
    clip_frames = int(clip_sec * FPS)
    enc = subprocess.Popen([
        "ffmpeg", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(broll),
    ], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    for idx, im in enumerate(imgs):
        # Fit cover to 1240x2200 so we have room to zoom & shake cleanly
        scale = max(1240 / im.width, 2200 / im.height)
        base = im.resize((int(im.width * scale), int(im.height * scale)), Image.Resampling.LANCZOS)
        base = ImageEnhance.Brightness(base).enhance(0.55)
        for f in range(clip_frames):
            u = f / max(1, clip_frames - 1)
            zoom = 1.0 + 0.12 * u
            cw = int(W / zoom)
            ch = int(H / zoom)
            shake_x = int(14 * math.sin(u * math.pi * 6)) if idx % 2 == 0 else int(24 * (u - 0.5))
            shake_y = int(10 * math.cos(u * math.pi * 5))
            cx = max(0, min(base.width - cw, (base.width - cw) // 2 + shake_x))
            cy = max(0, min(base.height - ch, (base.height - ch) // 2 + shake_y))
            crop = base.crop((cx, cy, cx + cw, cy + ch)).resize((W, H), Image.Resampling.BILINEAR)
            enc.stdin.write(crop.tobytes())

    enc.stdin.close()
    enc.wait()
    print(f"  [meme] Built {broll.name} ({broll.stat().st_size / 1e6:.1f} MB)", flush=True)
    return broll


def fetch_poster(wiki_title: str, slug: str, size=(96, 140)) -> Image.Image:
    """Fetch official movie poster from Wikipedia REST API (cached locally) or render fallback."""
    cache_path = POSTER_CACHE / f"{slug}.jpg"
    if not cache_path.exists() and wiki_title:
        try:
            url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{wiki_title.replace(' ', '_')}"
            hdr = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
            r = requests.get(url, headers=hdr, timeout=10)
            if r.status_code == 200:
                data = r.json()
                img_url = (data.get("thumbnail") or {}).get("source") or (data.get("originalimage") or {}).get("source")
                if img_url:
                    ir = requests.get(img_url, headers=hdr, timeout=12)
                    if ir.status_code == 200 and len(ir.content) > 1000:
                        im = Image.open(BytesIO(ir.content)).convert("RGB")
                        im.save(cache_path, "JPEG", quality=92)
        except Exception as e:
            print(f"  [poster] {wiki_title} fetch note: {e}")

    if cache_path.exists():
        im = Image.open(cache_path).convert("RGB").resize(size, Image.Resampling.LANCZOS)
    else:
        im = Image.new("RGB", size, (30, 41, 59))
        d = ImageDraw.Draw(im)
        d.rectangle([2, 2, size[0] - 3, size[1] - 3], outline=(255, 210, 60), width=2)
        d.text((size[0] // 2, size[1] // 2), "FILM", font=get_font("segoeuib.ttf", 22), fill=(255, 210, 60), anchor="mm")

    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius=10, fill=255)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.paste(im.convert("RGBA"), (0, 0), mask)
    return out


def synth_tts(text: str, out_mp3: Path) -> float:
    voices = [VOICE, VOICE, "en-US-AndrewNeural", "en-US-BrianMultilingualNeural", "en-US-GuyNeural"]
    last_err = None
    for i, v in enumerate(voices):
        try:
            asyncio.run(edge_tts.Communicate(text, voice=v, rate="+10%").save(str(out_mp3)))
            if out_mp3.exists() and out_mp3.stat().st_size > 200:
                time.sleep(0.8)
                out = subprocess.check_output([
                    "ffprobe", "-v", "error", "-show_entries", "format=duration",
                    "-of", "csv=p=0", str(out_mp3)
                ], text=True).strip()
                return float(out)
        except Exception as e:
            last_err = e
        time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"TTS failed: {last_err}")


def gen_cinema_bgm(wav_path: Path, duration: float, beat_times: list[float]):
    sr = 44100
    n = int(duration * sr)
    frames = bytearray()
    chords = [
        (55.0, 110.0, 164.81, 220.0),
        (43.65, 87.31, 130.81, 174.61),
        (65.41, 130.81, 196.0, 261.63),
        (49.0, 98.0, 146.83, 196.0),
    ]
    beat_set = sorted(beat_times)
    b_idx = 0
    for i in range(n):
        t = i / sr
        while b_idx + 1 < len(beat_set) and t >= beat_set[b_idx + 1]:
            b_idx += 1
        chord = chords[int(t // 2.0) % len(chords)]
        beat_pos = (t * 2.0) % 1.0
        kick = math.exp(-beat_pos * 14.0) * math.sin(2 * math.pi * (95.0 - 55.0 * beat_pos) * beat_pos) * 0.22
        pad = sum(math.sin(2 * math.pi * f * t) for f in chord) * 0.045 * (0.7 + 0.3 * math.sin(2 * math.pi * 2.0 * t))
        dt = t - beat_set[b_idx] if beat_set else 9.9
        sfx = math.exp(-dt * 18.0) * math.sin(2 * math.pi * 520.0 * dt) * 0.14 if 0.0 <= dt < 0.22 else 0.0
        val = max(-0.95, min(0.95, kick + pad + sfx))
        frames += struct.pack("<h", int(val * 32767))
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(frames)


def render_movie_short(spec: dict) -> tuple[Path, Path]:
    slug = spec["slug"]
    work = OUT_DIR / f"_work_{slug}"
    work.mkdir(parents=True, exist_ok=True)

    broll_mp4 = ensure_meme_broll()
    posters = [
        fetch_poster(r.get("wiki", ""), f"{slug}_{idx}")
        for idx, r in enumerate(spec["rows"])
    ]

    beats = []
    cur = 0.0
    concat_inputs = []
    for idx, b in enumerate(spec["beats"]):
        mp3 = work / f"b{idx}.mp3"
        dur = synth_tts(b["say"], mp3)
        beats.append({**b, "start": cur, "end": cur + dur})
        cur += dur + 0.12
        concat_inputs.append(mp3)

    nar_wav = work / "narration.wav"
    cmd = ["ffmpeg", "-y"]
    flt = []
    for i, m in enumerate(concat_inputs):
        cmd += ["-i", str(m)]
        flt.append(f"[{i}:a]adelay=0|0,apad=pad_dur=0.12[a{i}]")
    joined = "".join(f"[a{i}]" for i in range(len(concat_inputs)))
    flt.append(f"{joined}concat=n={len(concat_inputs)}:v=0:a=1[nar]")
    cmd += ["-filter_complex", ";".join(flt), "-map", "[nar]", "-ar", "44100", "-ac", "1", str(nar_wav), "-loglevel", "error"]
    subprocess.run(cmd, check=True)

    bgm_wav = work / "bgm.wav"
    gen_cinema_bgm(bgm_wav, cur + 0.5, [b["start"] for b in beats])

    # Mix narration + cinema BGM + meme SFX (vine_boom on first & last beat, bruh mid)
    mix_aac = work / "mix.aac"
    mix_cmd = ["ffmpeg", "-y", "-i", str(nar_wav), "-i", str(bgm_wav)]
    sfx_filters = ["[0:a]volume=1.08[v]", "[1:a]volume=0.45[b]"]
    mix_labels = ["[v]", "[b]"]
    sfx_idx = 2
    sfx_events = []
    boom = MEME_SFX_DIR / "vine_boom.mp3"
    bruh = MEME_SFX_DIR / "bruh.mp3"
    if boom.exists():
        sfx_events.append((boom, int(beats[0]["start"] * 1000), 0.35))
        sfx_events.append((boom, int(beats[-1]["start"] * 1000), 0.42))
    if bruh.exists() and len(beats) >= 4:
        sfx_events.append((bruh, int(beats[3]["start"] * 1000), 0.32))
    for sfx_p, ms, vol in sfx_events:
        mix_cmd += ["-i", str(sfx_p)]
        sfx_filters.append(f"[{sfx_idx}:a]adelay={ms}|{ms},volume={vol}[s{sfx_idx}]")
        mix_labels.append(f"[s{sfx_idx}]")
        sfx_idx += 1
    sfx_filters.append(f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first[out]")
    mix_cmd += ["-filter_complex", ";".join(sfx_filters), "-map", "[out]", "-c:a", "aac", "-b:a", "192k", str(mix_aac), "-loglevel", "error"]
    subprocess.run(mix_cmd, check=True)

    f_brand = get_font("impact.ttf", 48)
    f_badge = get_font("segoeuib.ttf", 26)
    f_title = get_font("segoeuib.ttf", 38)
    f_sub = get_font("segoeuib.ttf", 32)
    f_num = get_font("impact.ttf", 52)

    out_mp4 = OUT_DIR / f"{slug}.mp4"
    thumb_jpg = OUT_DIR / f"{slug}_cover.jpg"
    total_frames = int((cur + 0.3) * FPS)

    bg_proc = subprocess.Popen([
        "ffmpeg", "-stream_loop", "-1", "-i", str(broll_mp4),
        "-t", str(cur + 0.5), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"
    ], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    enc = subprocess.Popen([
        "ffmpeg", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(mix_aac),
        "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-shortest", "-movflags", "+faststart", str(out_mp4),
    ], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    rows = spec["rows"]
    max_val = max(r["gross_m"] for r in rows)
    frame_bytes = W * H * 3

    for fn in range(total_frames):
        t = fn / FPS
        raw = bg_proc.stdout.read(frame_bytes)
        if len(raw) < frame_bytes:
            bg_img = Image.new("RGBA", (W, H), (10, 14, 24, 255))
        else:
            bg_img = Image.frombytes("RGB", (W, H), raw).convert("RGBA")

        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)

        # Header
        d.rectangle([0, 0, W, 145], fill=(10, 14, 26, 235))
        d.line([(0, 145), (W, 145)], fill=(255, 195, 35, 255), width=4)
        d.text((54, 46), "BOX OFFICE NUMBERS", font=f_brand, fill=(255, 210, 60, 255))
        d.rounded_rectangle([730, 42, 1026, 102], radius=24, fill=(220, 38, 38, 255))
        d.text((878, 72), spec["kicker"], font=f_badge, fill=(255, 255, 255, 255), anchor="mm")

        # Topic headline
        d.rounded_rectangle([54, 175, 1026, 295], radius=20, fill=(14, 20, 36, 215), outline=(56, 189, 248, 255), width=3)
        d.text((540, 235), spec["headline"], font=f_title, fill=(255, 255, 255, 255), anchor="mm")

        # Semi-transparent frosted movie cards so funny meme reaction shows behind!
        y0 = 340
        row_h = 212 if len(rows) <= 5 else 180
        prog_global = min(1.0, t / max(4.0, cur * 0.72))
        for idx, r in enumerate(rows):
            ry = y0 + idx * row_h
            d.rounded_rectangle([54, ry, 1026, ry + row_h - 20], radius=18, fill=(12, 18, 32, 198), outline=(56, 189, 248, 170), width=2)

            px, py = 74, ry + ((row_h - 20 - 140) // 2)
            overlay.paste(posters[idx], (px, py), posters[idx])
            d.rounded_rectangle([px - 2, py - 2, px + 97, py + 141], radius=11, outline=(255, 210, 60, 255), width=2)

            tx = 192
            d.text((tx, ry + 34), f"#{idx + 1}  {r['name']}", font=f_sub, fill=(255, 255, 255, 255), anchor="lm")
            d.text((1002, ry + 34), r["verdict"], font=f_badge, fill=(34, 197, 94, 255), anchor="rm")

            u = max(0.0, min(1.0, (prog_global - idx * 0.08) / 0.45))
            u = 1 - (1 - u) ** 3

            bw = max(8, int(520 * (r["budget_m"] / max_val) * u))
            d.rounded_rectangle([tx, ry + 70, tx + bw, ry + 98], radius=8, fill=(245, 158, 11, 255))
            d.text((tx + bw + 12, ry + 84), f"Budget: ${r['budget_m']}M", font=f_badge, fill=(253, 224, 71, 255), anchor="lm")

            gw = max(8, int(520 * (r["gross_m"] / max_val) * u))
            d.rounded_rectangle([tx, ry + 112, tx + gw, ry + 146], radius=8, fill=(16, 185, 129, 255))
            cur_g = r["gross_m"] * u
            lbl = f"${cur_g / 1000:.2f}B" if cur_g >= 1000 else f"${int(cur_g)}M"
            d.text((tx + gw + 12, ry + 129), f"Box Office: {lbl}", font=f_badge, fill=(110, 231, 183, 255), anchor="lm")

        active = next((b for b in beats if b["start"] <= t <= b["end"] + 0.12), beats[-1])
        d.rounded_rectangle([74, 1545, 1006, 1735], radius=24, fill=(10, 14, 24, 215), outline=(255, 210, 60, 255), width=3)
        d.text((540, 1640), active["show"], font=f_num, fill=(255, 255, 255, 255), anchor="mm", align="center")

        d.text((540, 1815), spec["cta"], font=f_sub, fill=(56, 189, 248, 255), anchor="mm")

        comp = Image.alpha_composite(bg_img, overlay).convert("RGB")
        enc.stdin.write(comp.tobytes())

    bg_proc.stdout.close()
    bg_proc.wait()
    enc.stdin.close()
    enc.wait()
    generate_high_ctr_thumbnail(out_mp4, spec["kicker"], "mansi_wanders", thumb_jpg)
    print(f"✅ Rendered {out_mp4.name} ({cur:.1f}s, {out_mp4.stat().st_size/1e6:.1f} MB) | {thumb_jpg.name}", flush=True)
    return out_mp4, thumb_jpg


SAMPLES = [
    {
        "slug": "movie_2026_top_hits_meme",
        "kicker": "2026 TOP HITS",
        "headline": "2026 Highest-Grossing Movies (Budget vs Gross)",
        "cta": "WHICH ONE WAS YOUR FAVORITE? COMMENT!",
        "rows": [
            {"name": "Spider-Man: Brand New Day", "wiki": "Spider-Man: Brand New Day", "budget_m": 225, "gross_m": 2540, "verdict": "11.3x MEGA HIT"},
            {"name": "The Odyssey", "wiki": "The Odyssey (2026 film)", "budget_m": 250, "gross_m": 1810, "verdict": "7.2x HIT"},
            {"name": "Avengers: Doomsday", "wiki": "Avengers: Doomsday", "budget_m": 400, "gross_m": 1710, "verdict": "4.3x HIT"},
            {"name": "Toy Story 5", "wiki": "Toy Story 5", "budget_m": 200, "gross_m": 1150, "verdict": "5.8x HIT"},
            {"name": "Michael", "wiki": "Michael (2026 film)", "budget_m": 150, "gross_m": 1030, "verdict": "6.9x HIT"},
        ],
        "beats": [
            {"say": "These five movies crushed the twenty twenty six worldwide box office.", "show": "TOP 5 MOVIES OF 2026"},
            {"say": "At number five, Michael earned one point zero three billion on a one hundred fifty million budget.", "show": "#5 MICHAEL: $1.03B"},
            {"say": "Number four, Toy Story five crossed one point one five billion.", "show": "#4 TOY STORY 5: $1.15B"},
            {"say": "Number three, Avengers Doomsday hit one point seven one billion, even with a massive four hundred million budget.", "show": "#3 AVENGERS: $1.71B"},
            {"say": "Number two, Nolan's The Odyssey reached one point eight one billion.", "show": "#2 THE ODYSSEY: $1.81B"},
            {"say": "And number one, Spider-Man Brand New Day dominated the year with two point five four billion.", "show": "#1 SPIDER-MAN: $2.54B"},
        ],
    },
]

if __name__ == "__main__":
    for s in SAMPLES:
        render_movie_short(s)
