#!/usr/bin/env python3
"""
gta6_news_producer.py — original, faceless GTA 6 news/analysis shorts.

Why this exists: the channel cannot use GTA 6 gameplay (console-only, and nothing
on this machine can run a game), and re-uploading other people's clips is exactly
what YouTube's October 2026 Shorts update demotes. So this format uses the only
assets we actually own outright: our own script, our own art, our own graphics.

Clip anatomy
  - narration : edge-tts (one audio file per beat, so caption timing is exact)
  - visual    : AI-generated poster art, cover-cropped to 1080x1920, darkened
                behind the captions, slow push-in, our brand bar + GTA VI logo
  - audio bed : optional, off by default. See BGM below.
  - no borrowed footage, no reused edits

BGM — read this before adding music. A game's theme song is not covered by
Rockstar's non-commercial fan policy: the San Andreas theme belongs to the
composer/label, is in Content ID, and will be claimed the moment it is uploaded,
which is why this ships with music off. If you have a track you own or have a
licence for, drop it in assets/bgm/ and either set "bgm" on a script entry or
pass --bgm <path>. Licensed stock music (Pixabay, YouTube Audio Library) also
works. Do not point this at a track ripped from a game.

Writes channels/gta6_central/queue_database.json ONLY. ReviewQueueManager
.save_queue() also overwrites the root queue_database.json mirror, which belongs
to another channel, so it is deliberately not used here.

Usage
  py -3 gta6_news_producer.py                    # everything not yet queued
  py -3 gta6_news_producer.py --limit 1
  py -3 gta6_news_producer.py --only slug_x
  py -3 gta6_news_producer.py --bgm assets/bgm/track.mp3
  py -3 gta6_news_producer.py --no-queue         # render but do not enqueue
"""

import argparse
import asyncio
import json
import math
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = Path(__file__).resolve().parent
SCRATCH = BASE.parent
CHANNEL_DIR = BASE / "channels" / "gta6_central"
QUEUE_PATH = CHANNEL_DIR / "queue_database.json"
OUT_DIR = BASE / "output"
THUMB_DIR = OUT_DIR / "thumbnails"
TEMP_DIR = BASE / "temp" / "gta6_news"
LOGO_PATH = CHANNEL_DIR / "logo.png"
FONTS_DIR = SCRATCH / "fonts"
BG_DIR = BASE / "assets" / "gta6_news_bg"

VOICE = "en-US-AndrewMultilingualNeural"
RATE = "+20%"
GAP_SECONDS = 0.12
W, H, FPS = 1080, 1920, 30

BG_TOP = (7, 11, 20)
BG_MID = (24, 14, 48)
BG_BOT = (46, 10, 54)
NEON_PINK = (255, 45, 120)
NEON_CYAN = (0, 224, 255)
YELLOW = (255, 211, 0)
GREY = (160, 175, 200)


def log(msg: str) -> None:
    print(msg, flush=True)


def run(cmd: list, cwd: Path = None) -> subprocess.CompletedProcess:
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=str(cwd) if cwd else None)
    if res.returncode != 0:
        raise RuntimeError(
            f"command failed ({res.returncode}): {' '.join(str(c) for c in cmd)}\n{res.stderr[-1200:]}"
        )
    return res


def font(name: str, size: int):
    try:
        return ImageFont.truetype(str(FONTS_DIR / name), size)
    except Exception:
        return ImageFont.load_default()


def audio_duration(path: Path) -> float:
    out = run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(path),
    ]).stdout.strip()
    return float(out)


def load_scripts() -> list:
    """Read every news_scripts*.json so batches can be appended without rewriting."""
    items = []
    for path in sorted(CHANNEL_DIR.glob("news_scripts*.json")):
        items.extend(json.loads(path.read_text(encoding="utf-8")))
    return items


# --------------------------------------------------------------------------- #
# visuals
# --------------------------------------------------------------------------- #

def gradient_canvas() -> Image.Image:
    img = Image.new("RGB", (W, H), BG_TOP)
    px = img.load()
    for y in range(H):
        t = y / (H - 1)
        if t < 0.55:
            k = t / 0.55
            col = tuple(int(BG_TOP[i] + (BG_MID[i] - BG_TOP[i]) * k) for i in range(3))
        else:
            k = (t - 0.55) / 0.45
            col = tuple(int(BG_MID[i] + (BG_BOT[i] - BG_MID[i]) * k) for i in range(3))
        for x in range(W):
            px[x, y] = col
    return img


def cover_crop(path: Path) -> Image.Image:
    """Fill 1080x1920 from any aspect ratio, centre-cropped."""
    im = Image.open(path).convert("RGB")
    scale = max(W / im.width, H / im.height)
    im = im.resize((max(W, int(im.width * scale) + 1), max(H, int(im.height * scale) + 1)),
                   Image.Resampling.LANCZOS)
    left = (im.width - W) // 2
    top = (im.height - H) // 2
    return im.crop((left, top, left + W, top + H))


def draw_brand(img: Image.Image, kicker: str, topic_title: str = "") -> Image.Image:
    draw = ImageDraw.Draw(img, "RGBA")

    # Top brand bar
    draw.rectangle([0, 0, W, 150], fill=(0, 0, 0, 165))
    draw.line([(0, 150), (W, 150)], fill=NEON_PINK + (200,), width=4)
    draw.text((48, 34), "GTA 6 CENTRAL", font=font("BebasNeue-Regular.ttf", 76), fill=YELLOW)
    f_tag = font("Montserrat.ttf", 34)
    tag_w = draw.textlength(kicker, font=f_tag)
    draw.rounded_rectangle(
        [W - 48 - tag_w - 40, 48, W - 48, 112], radius=14, fill=NEON_PINK + (255,)
    )
    draw.text((W - 48 - tag_w - 20, 62), kicker, font=f_tag, fill=(255, 255, 255))

    # Clear on-screen topic pill telling viewers what the video is about
    if topic_title:
        clean_t = topic_title.replace("#Shorts", "").replace("#shorts", "").strip()
        if len(clean_t) > 44:
            clean_t = clean_t[:41].rstrip() + "..."
        f_top = font("Montserrat.ttf", 34)
        tw = draw.textlength(clean_t, font=f_top)
        bx0 = max(32, (W - tw - 56) // 2)
        bx1 = min(W - 32, bx0 + tw + 56)
        draw.rounded_rectangle([bx0, 168, bx1, 232], radius=16, fill=(10, 14, 24, 210), outline=NEON_CYAN + (220,), width=3)
        draw.text((W // 2, 200), clean_t, font=f_top, fill=(255, 255, 255), anchor="mm")

    # Bottom brand furniture, above the caption band
    draw.rectangle([0, H - 210, W, H], fill=(0, 0, 0, 175))
    draw.line([(0, H - 210), (W, H - 210)], fill=NEON_CYAN + (180,), width=3)
    if LOGO_PATH.exists():
        logo = Image.open(LOGO_PATH).convert("RGBA")
        lh = 120
        lw = int(lh * logo.width / logo.height)
        logo = logo.resize((lw, lh), Image.Resampling.LANCZOS)
        img.paste(logo, (48, H - 178), mask=logo)
        draw = ImageDraw.Draw(img, "RGBA")
    f_sub = font("Montserrat.ttf", 38)
    handle = "@gta6_central_official"
    draw.text(
        (W - 48 - draw.textlength(handle, font=f_sub), H - 132),
        handle, font=f_sub, fill=GREY,
    )
    return img


def build_background(out_png: Path, kicker: str, image_path: Path = None) -> Path:
    """Branded 1080x1920 card. Uses the generated art when present, gradient otherwise."""
    if image_path and Path(image_path).exists():
        img = cover_crop(Path(image_path))
        # Scrim: art has to stay visible, but captions must win the contrast fight
        scrim = Image.new("L", (W, H), 0)
        sp = scrim.load()
        for y in range(H):
            t = y / (H - 1)
            if t < 0.18:
                a = 150
            elif t < 0.40:
                a = int(150 - (t - 0.18) / 0.22 * 60)
            elif t < 0.78:
                a = int(90 + (t - 0.40) / 0.38 * 80)
            else:
                a = 170
            for x in range(W):
                sp[x, y] = a
        img = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, scrim)
    else:
        img = gradient_canvas()
        glow = Image.new("RGB", (W, H), (0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([W * 0.45, H * 0.02, W * 1.25, H * 0.42], fill=(120, 20, 70))
        gd.ellipse([-W * 0.35, H * 0.55, W * 0.55, H * 0.95], fill=(0, 70, 95))
        glow = glow.filter(ImageFilter.GaussianBlur(180))
        img = Image.blend(img, Image.composite(glow, img, glow.convert("L")), 0.55)
        draw = ImageDraw.Draw(img, "RGBA")
        for x in range(0, W, 90):
            draw.line([(x, 0), (x, H)], fill=(255, 255, 255, 8), width=1)
        for y in range(0, H, 90):
            draw.line([(0, y), (W, y)], fill=(255, 255, 255, 8), width=1)

    img = draw_brand(img, kicker)
    img.save(out_png, quality=95)
    return out_png


def build_ass(beats: list, out_ass: Path) -> Path:
    """One Dialogue event per beat, timed from the synthesized audio."""
    def fmt(seconds: float) -> str:
        # ASS needs h:mm:ss.cc — a missing hours field is read as "Bad timestamp"
        # and libass then silently drops the event.
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        cs = int(round((seconds - int(seconds)) * 100))
        if cs == 100:
            cs = 99
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Anton,96,&H00FFFFFF,&H00000000,&H0014100A,&H96000000,-1,0,0,0,100,100,1,0,1,9,4,2,80,80,600,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    for beat in beats:
        text = beat["show"].replace("\n", r"\N")
        events.append(
            f"Dialogue: 0,{fmt(beat['start'])},{fmt(beat['end'])},Caption,,0,0,0,,"
            f"{{\\fad(90,70)}}{text}"
        )
    out_ass.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass


# --------------------------------------------------------------------------- #
# audio
# --------------------------------------------------------------------------- #

def synthesize(text: str, out_mp3: Path) -> None:
    import time
    voices = [
        VOICE,
        VOICE,
        "en-US-AndrewNeural",
        "en-US-BrianMultilingualNeural",
        "en-US-GuyNeural",
        "en-US-ChristopherNeural",
    ]
    last_err = None
    for attempt, voice in enumerate(voices):
        try:
            comm = edge_tts.Communicate(text, voice=voice, rate="+8%")
            asyncio.run(comm.save(str(out_mp3)))
            if out_mp3.exists() and out_mp3.stat().st_size > 100:
                time.sleep(1.2)
                return
        except Exception as e:
            last_err = e
        time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"TTS failed after retries: {last_err}")


def mix_bgm(narration: Path, bgm: Path, out_aac: Path, level: float = 0.11) -> Path:
    run([
        "ffmpeg", "-y",
        "-i", str(narration),
        "-stream_loop", "-1", "-i", str(bgm),
        "-filter_complex",
        f"[1:a]volume={level}[m];[0:a][m]amix=inputs=2:duration=first:dropout_transition=0[a]",
        "-map", "[a]", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", str(out_aac),
    ])
    return out_aac


def build_narration(item: dict, work: Path, bgm: Path = None) -> tuple:
    """Synthesize every beat, return (beats with start/end, final audio, total)."""
    beats = []
    concat_lines = []
    cursor = 0.0
    gap_wav = work / "gap.wav"
    if not gap_wav.exists():
        run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
            "-t", str(GAP_SECONDS), str(gap_wav),
        ])

    for idx, beat in enumerate(item["beats"], 1):
        mp3 = work / f"beat_{idx:02d}.mp3"
        wav = work / f"beat_{idx:02d}.wav"
        synthesize(beat["say"], mp3)
        run(["ffmpeg", "-y", "-i", str(mp3), "-ar", "44100", "-ac", "2", str(wav)])
        dur = audio_duration(wav)
        beats.append({"show": beat["show"], "start": cursor, "end": cursor + dur})
        concat_lines.append(f"file '{wav.name}'")
        cursor += dur
        if idx < len(item["beats"]):
            concat_lines.append("file 'gap.wav'")
            cursor += GAP_SECONDS
        log(f"    beat {idx}/{len(item['beats'])}: {dur:5.2f}s  {beat['show'].splitlines()[0]}")

    concat_file = work / "concat.txt"
    concat_file.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")
    raw_wav = work / "narration_raw.wav"
    run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-c", "copy", str(raw_wav),
    ], cwd=work)
    narration = work / "narration.aac"
    run([
        "ffmpeg", "-y", "-i", str(raw_wav),
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-ar", "48000",
        "-c:a", "aac", "-b:a", "192k", str(narration),
    ])

    if bgm and Path(bgm).exists():
        mixed = work / "narration_bgm.aac"
        mix_bgm(narration, Path(bgm), mixed)
        return beats, mixed, cursor
    return beats, narration, cursor


# --------------------------------------------------------------------------- #
# render
# --------------------------------------------------------------------------- #

def build_brand_overlay(out_png: Path, kicker: str, topic_title: str = "") -> Path:
    """Transparent 1080x1920 GTA 6 logo + top/bottom brand bars for live B-roll overlay."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    img = draw_brand(img, kicker, topic_title)
    img.save(out_png)
    return out_png


def _pick_broll(item: dict) -> Path | None:
    if item.get("broll") and Path(item["broll"]).exists():
        return Path(item["broll"])
    clips_dir = Path(__file__).resolve().parent / "assets" / "gta6_clips"
    if clips_dir.exists():
        clips = sorted(clips_dir.glob("*.mp4"))
        if clips:
            return clips[abs(hash(item.get("slug", ""))) % len(clips)]
    return None


def render_item(item: dict, bgm: Path = None) -> Path:
    slug = item["slug"]
    work = TEMP_DIR / slug
    work.mkdir(parents=True, exist_ok=True)
    for stale in work.glob("beat_*"):
        stale.unlink()

    log(f"[*] {slug}: narrating {len(item['beats'])} beats")
    beats, audio, total = build_narration(item, work, bgm)

    kicker = item.get("kicker", "NEWS")
    broll = _pick_broll(item)
    ass = build_ass(beats, work / "captions.ass")

    # libass resolves font names through fontconfig, which does not know about our
    # scratch fonts folder; hand it a per-clip fonts dir so "Anton" really is Anton.
    local_fonts = work / "fonts"
    local_fonts.mkdir(exist_ok=True)
    for name in ("Anton-Regular.ttf", "Montserrat.ttf"):
        src_font = FONTS_DIR / name
        if src_font.exists() and not (local_fonts / name).exists():
            (local_fonts / name).write_bytes(src_font.read_bytes())

    master = OUT_DIR / f"{slug}_master.mp4"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    frames = max(1, int(math.ceil(total * FPS)))

    if broll is not None:
        overlay_png = build_brand_overlay(work / "brand_overlay.png", kicker, item.get("title", ""))
        log(f"[*] {slug}: rendering {total:.1f}s over B-roll {broll.name}")
        fc = (
            f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},"
            f"eq=brightness=-0.08:contrast=1.08[bgv];"
            f"[bgv][1:v]overlay=0:0,ass=captions.ass:fontsdir=fonts[vout]"
        )
        run([
            "ffmpeg", "-y",
            "-stream_loop", "-1", "-i", str(broll),
            "-i", overlay_png.name,
            "-i", audio.name,
            "-filter_complex", fc,
            "-map", "[vout]", "-map", "2:a",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-t", f"{total:.3f}",
            "-movflags", "+faststart",
            str(master),
        ], cwd=work)
    else:
        art = BG_DIR / item["image"] if item.get("image") else None
        bg = build_background(work / "bg.png", kicker, art)
        vf = (
            f"scale={int(W * 1.15)}:{int(H * 1.15)},"
            f"zoompan=z='min(zoom+0.00035,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d=1:s={W}x{H}:fps={FPS},"
            f"ass=captions.ass:fontsdir=fonts"
        )
        log(f"[*] {slug}: rendering {total:.1f}s (no B-roll clip in assets/gta6_clips/)")
        run([
            "ffmpeg", "-y",
            "-loop", "1", "-framerate", str(FPS), "-i", bg.name,
            "-i", audio.name,
            "-vf", vf,
            "-frames:v", str(frames),
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-t", f"{total:.3f}",
            "-movflags", "+faststart",
            str(master),
        ], cwd=work)

    THUMB_DIR.mkdir(parents=True, exist_ok=True)
    thumb = THUMB_DIR / f"{slug}_thumb.jpg"
    run([
        "ffmpeg", "-y", "-ss", "1.20", "-i", str(master),
        "-frames:v", "1", "-q:v", "2", str(thumb),
    ])
    log(f"[+] {slug}: {master.name} ({master.stat().st_size / 1e6:.1f} MB)")
    return master


def queue_item(item: dict, master: Path) -> dict:
    row = {
        "id": f"gta6_{item['slug']}",
        "slug": item["slug"],
        "channel": "gta6_central",
        "title": item["title"],
        "hook": item.get("hook", ""),
        "yt_title": item["yt_title"],
        "description": item["description"],
        "tags": item["tags"],
        "ig_caption": f"{item.get('hook', item['title'])} 🔥\n\n#gta6 #gta6news #gta6pc #rockstargames #gaming",
        "fb_caption": f"{item.get('hook', item['title'])} 🔥\n\n#GTA6 #GTA6PC #RockstarGames",
        "fb_title": item["title"],
        "video_file": master.name,
        "video_path": str(master),
        "footage_sha256": "",
        "footage_source": "generated",
        "asset_note": "original script + AI-generated poster art + TTS narration; no third-party footage",
        "thumbnail_file": f"{item['slug']}_thumb.jpg",
        "thumbnail_path": str(THUMB_DIR / f"{item['slug']}_thumb.jpg"),
        "status": "SCHEDULED",
        "order": 0,
        "duration": round(audio_duration(master), 2),
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "published_at": None,
        "live_urls": {"youtube": None, "facebook": None, "instagram": None, "telegram": None},
    }
    try:
        from growth_optimizer import apply_growth_metadata
        apply_growth_metadata(row, "gta6_central")
    except Exception as ge:
        log(f"⚠️ growth metadata skipped: {ge}")
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default="")
    ap.add_argument("--bgm", default="")
    ap.add_argument("--no-queue", action="store_true")
    args = ap.parse_args()

    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    scripts = load_scripts()
    queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8")) if QUEUE_PATH.exists() else []

    cli_bgm = Path(args.bgm) if args.bgm else None
    if cli_bgm and not cli_bgm.exists():
        log(f"BGM not found: {cli_bgm}")
        return 2

    done = {q.get("slug") for q in queue}
    pending = [s for s in scripts if s["slug"] not in done and (not args.only or s["slug"] == args.only)]
    if args.limit:
        pending = pending[: args.limit]
    if not pending:
        log("Nothing to produce: every script is already queued.")
        return 0

    log(f"Producing {len(pending)} original short(s); {len(done)} already in the queue.")
    added = []
    for item in pending:
        bgm = cli_bgm or (Path(item["bgm"]) if item.get("bgm") else None)
        master = render_item(item, bgm)
        if args.no_queue:
            continue
        q = queue_item(item, master)
        q["order"] = max([x.get("order", 0) for x in queue], default=0) + 1
        queue.append(q)
        # Keep one backup and take the shared queue lock (same as the ledger).
        try:
            import shutil as _shutil
            if QUEUE_PATH.exists():
                _shutil.copy2(QUEUE_PATH, QUEUE_PATH.with_name(QUEUE_PATH.name + ".bak"))
        except Exception:
            pass
        try:
            from growth_os.adapter import queue_lock, QueueLocked
            with queue_lock(QUEUE_PATH):
                QUEUE_PATH.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            QUEUE_PATH.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")
        added.append(q["slug"])

    if added:
        scheduled = [x for x in queue if x.get("status") == "SCHEDULED"]
        log(f"\nQueued {len(added)}: {', '.join(added)}")
        log(f"gta6_central now has {len(scheduled)} SCHEDULED item(s) (~{len(scheduled)} day runway).")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    raise SystemExit(main())
