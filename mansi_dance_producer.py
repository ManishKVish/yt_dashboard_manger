#!/usr/bin/env python3
"""mansi_dance_producer.py — zero-cost, music-led Mansi short cut on the beat.

What it makes
-------------
A 20-30 s vertical short from stills that are already on disk, cut on the beat of a
free-library track you supply. Same locked character, same brand furniture, one new
edit style. It never calls Replicate and never generates an image, so a run costs $0.

Why it exists
-------------
A real dancing body needs an image-to-video model, and every one of those costs money
per second. At zero budget this is the honest version: the music sets the rhythm, the
picture changes on the beat. It is a music edit, not animation. Call it that in the copy.

What it does NOT do
-------------------
- No new images. Episodes without cached stills are skipped, never generated.
- No TTS. The track is the audio bed, so the track must be cleared for use:
  YouTube Audio Library, Pixabay, or a track you own. A commercial "trending song"
  gets a Content ID claim; do not pass one to this script.
- No queue write unless you ask for it (`--queue`). A music edit needs a human look
  and a correct `--credit` line first, because attribution and the AI note are both
  part of the description.

Usage
  py -3 mansi_dance_producer.py --list
  py -3 mansi_dance_producer.py --track assets/bgm/track.mp3 --analyze
  py -3 mansi_dance_producer.py --track assets/bgm/track.mp3 --only varanasi_sunrise
  py -3 mansi_dance_producer.py --track assets/bgm/track.mp3 --limit 2 --queue \
      --credit "Music: <artist> — YouTube Audio Library"

Files
  out:   output/mansi_<slug>_dance.mp4
  thumb: output/thumbnails/mansi_<slug>_dance_thumb.jpg
  work:  temp/mansi_dance/<slug>/
  queue: channels/mansi_wanders/queue_database.json  (only with --queue)
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

# Reuse the producer's brand layer, fonts and constants. Importing it is safe:
# replicate and edge_tts are used inside functions there, not at module level.
from mansi_producer import (
    ASSET_DIR,
    CATALOG_PATH,
    FPS,
    HANDLE,
    H,
    OUT_DIR,
    QUEUE_PATH,
    THUMB_DIR,
    W,
    build_overlay,
    cover_crop,
)

from motion_engine import ParallaxMotionEngine

BASE_DIR = Path(__file__).resolve().parent
DANCE_TEMP = BASE_DIR / "temp" / "mansi_dance"
FONTS_DIR = BASE_DIR / "assets" / "fonts"

MAX_SECONDS = 28.0       # Shorts limit is 60 s; a music edit reads better short
MIN_SECONDS = 8.0
MIN_CUT = 0.40
MAX_CUT = 1.50
MAX_ZOOM = 1.12
DEFAULT_BEATS_PER_CUT = 2.0

FREE_LIBRARIES = ("audio library", "pixabay", "owned", "licensed", "cc0")


def log(msg: str) -> None:
    print(msg, flush=True)


def run(cmd: list, cwd: Path | None = None) -> subprocess.CompletedProcess:
    res = subprocess.run([str(c) for c in cmd], capture_output=True, text=True,
                         cwd=str(cwd) if cwd else None)
    if res.returncode != 0:
        tail = (res.stderr or res.stdout or "").strip().splitlines()[-6:]
        raise RuntimeError(f"command failed ({res.returncode}): " + " | ".join(tail))
    return res


def audio_duration(path: Path) -> float:
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", path]).stdout.strip()
    return float(out)


def video_size(path: Path) -> tuple:
    out = run(["ffprobe", "-v", "error", "-select_streams", "v:0",
               "-show_entries", "stream=width,height", "-of", "csv=p=0", path]).stdout.strip()
    w, h = out.split(",")[:2]
    return int(w), int(h)


# --------------------------------------------------------------------------- #
# input
# --------------------------------------------------------------------------- #

def load_catalog() -> list:
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def stills_for(slug: str) -> list:
    """Stills already generated for this episode. Never triggers generation."""
    folder = ASSET_DIR / slug
    if not folder.exists():
        return []
    files = sorted(folder.glob("scene_*.jpg"), key=lambda p: p.name)
    return [p for p in files if p.stat().st_size > 50_000]


def choose_episodes(catalog: list, only: str, limit: int) -> list:
    picked = []
    for episode in catalog:
        slug = episode.get("slug") or ""
        if only and slug != only:
            continue
        if len(stills_for(slug)) < 2:
            log(f"[skip] {slug}: fewer than 2 cached stills — this format needs no new images")
            continue
        picked.append(episode)
    if limit:
        picked = picked[:limit]
    return picked


def analyse_track(track: Path) -> dict:
    engine = ParallaxMotionEngine(fps=FPS, width=W, height=H)
    info = engine.analyze_audio_bpm_and_beats(str(track))
    log(f"[beat] bpm={info['bpm']}  duration={info['duration']:.1f}s  "
        f"beat={info['beat_interval']:.3f}s")
    return info


# --------------------------------------------------------------------------- #
# timeline
# --------------------------------------------------------------------------- #

def build_cuts(bpm: float, track_seconds: float, offset: float,
               beats_per_cut: float, max_seconds: float) -> list:
    """One entry per cut: where it starts and how long it holds."""
    beat = 60.0 / float(bpm or 120.0)
    cut_len = min(MAX_CUT, max(MIN_CUT, beat * beats_per_cut))
    room = max(0.0, (max_seconds or track_seconds) - offset)
    usable = min(room, track_seconds - offset)
    cuts = []
    cursor = 0.0
    while cursor + MIN_CUT <= usable:
        dur = min(cut_len, usable - cursor)
        cuts.append({"start": round(cursor, 3), "dur": round(dur, 3)})
        cursor += dur
    if not cuts:
        raise RuntimeError("the track is too short for one cut")
    return cuts


def caption_plan(total: float, episode: dict) -> list:
    """Three timed cards, not one per cut. A 0.8 s card cannot be read."""
    hold = min(2.6, max(1.2, total / 5))
    cards = [(0.30, (episode.get("hook") or episode.get("title") or "").upper())]
    if total >= 12:
        cards.append((total / 2 - hold / 2, f"{episode['place'].upper()} · {episode['region'].upper()}"))
    cards.append((total - hold - 0.30, f"{HANDLE} · SAVE THIS"))
    return [(max(0.0, start), hold, text) for start, text in cards if text]


STYLE_HEADER = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Anton,88,&H00FFFFFF,&H00000000,&H00101010,&H90000000,-1,0,0,0,100,100,1,0,1,8,3,2,80,80,330,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _ass_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs == 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def build_timed_ass(cards: list, out_ass: Path) -> Path:
    """One subtitle file for the whole video, so a card is not cut short by a cut."""
    events = []
    for start, dur, text in cards:
        body = text.replace("\n", r"\N")
        events.append(f"Dialogue: 0,{_ass_time(start)},{_ass_time(start + dur)},Caption,,0,0,0,,{{\\fad(90,70)}}{body}")
    out_ass.write_text(STYLE_HEADER + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass


# --------------------------------------------------------------------------- #
# render
# --------------------------------------------------------------------------- #

def _zoom_filter(frames: int, zoom_in: bool) -> str:
    rate = (MAX_ZOOM - 1.0) / max(1, frames)
    if zoom_in:
        z = f"min(1.0+{rate:.6f}*on,{MAX_ZOOM})"
    else:
        z = f"max({MAX_ZOOM}-{rate:.6f}*on,1.0)"
    return (f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d=1:s={W}x{H}:fps={FPS}")


def render_episode(episode: dict, track: Path, beat_info: dict, args) -> Path:
    slug = episode["slug"]
    work = DANCE_TEMP / slug
    if work.exists():
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)

    stills = stills_for(slug)
    log(f"[*] {slug}: {episode['place']} — {len(stills)} stills on disk")

    cuts = build_cuts(beat_info["bpm"], beat_info["duration"], args.offset,
                      args.beats_per_cut, args.max_seconds)
    total = round(sum(c["dur"] for c in cuts), 3)
    if total < MIN_SECONDS:
        raise RuntimeError(f"{slug}: only {total:.1f}s of track usable, need {MIN_SECONDS:.0f}s")
    log(f"[*] {slug}: {len(cuts)} cuts on {beat_info['bpm']} bpm, {total:.1f}s")

    overlay = build_overlay(work / "overlay.png", episode["place"], episode["region"])

    local_fonts = work / "fonts"
    local_fonts.mkdir(exist_ok=True)
    for name in ("Anton-Regular.ttf", "Montserrat.ttf"):
        src = FONTS_DIR / name
        if src.exists() and not (local_fonts / name).exists():
            (local_fonts / name).write_bytes(src.read_bytes())

    cards = caption_plan(total, episode)
    segments = []
    for idx, cut in enumerate(cuts):
        frames = max(1, int(math.ceil(cut["dur"] * FPS)))
        still = work / f"still_{idx:02d}.png"
        cover_crop(stills[idx % len(stills)], W, H).save(still)

        chain = (f"[0:v]scale={W}:{H},{_zoom_filter(frames, idx % 2 == 0)}[bg];"
                 "[bg][1:v]overlay=format=auto[v]")
        seg = work / f"seg_{idx:03d}.mp4"
        run(["ffmpeg", "-y",
             "-loop", "1", "-framerate", str(FPS), "-i", still.name,
             "-loop", "1", "-framerate", str(FPS), "-i", overlay.name,
             "-filter_complex", chain,
             "-map", "[v]", "-frames:v", str(frames),
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
             "-r", str(FPS), seg.name], cwd=work)
        segments.append(seg)
        if (idx + 1) % 10 == 0 or idx == len(cuts) - 1:
            log(f"    cut {idx + 1}/{len(cuts)}  {cut['dur']:.2f}s  still {idx % len(stills) + 1}")

    (work / "segments.txt").write_text(
        "\n".join(f"file '{s.name}'" for s in segments) + "\n", encoding="utf-8")
    joined = work / "video_joined.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "segments.txt",
         "-c", "copy", "video_joined.mp4"], cwd=work)

    # Captions in one pass on the whole video: a card belongs to the timeline, not to a cut.
    ass = build_timed_ass(cards, work / "cards.ass")
    silent = work / "video_silent.mp4"
    run(["ffmpeg", "-y", "-i", str(joined),
         "-vf", f"ass={ass.name}:fontsdir=fonts",
         "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
         "-r", str(FPS), str(silent)], cwd=work)
    log(f"    captions: {len(cards)} card(s) burnt over {total:.1f}s")

    fade_out = max(0.0, total - 0.8)
    audio = work / "music.m4a"
    run(["ffmpeg", "-y", "-ss", f"{args.offset:.3f}", "-t", f"{total:.3f}", "-i", str(track),
         "-af", f"loudnorm=I=-14:TP=-1.5:LRA=11,afade=t=in:st=0:d=0.20,"
                f"afade=t=out:st={fade_out:.3f}:d=0.80",
         "-ar", "48000", "-c:a", "aac", "-b:a", "192k", str(audio)])

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    master = OUT_DIR / f"mansi_{slug}_dance.mp4"
    run(["ffmpeg", "-y", "-i", str(silent), "-i", str(audio),
         "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "copy",
         "-t", f"{total:.3f}", "-movflags", "+faststart", str(master)])

    THUMB_DIR.mkdir(parents=True, exist_ok=True)
    thumb = THUMB_DIR / f"mansi_{slug}_dance_thumb.jpg"
    run(["ffmpeg", "-y", "-ss", "0.90", "-i", str(master),
         "-frames:v", "1", "-q:v", "2", str(thumb)])

    size = video_size(master)
    dur = audio_duration(master)
    log(f"[+] {slug}: {master.name} ({master.stat().st_size / 1e6:.1f} MB, "
        f"{dur:.1f}s, {size[0]}x{size[1]})")
    if size != (W, H):
        raise RuntimeError(f"{slug}: wrong frame size {size}, expected {(W, H)}")
    return master


# --------------------------------------------------------------------------- #
# queue
# --------------------------------------------------------------------------- #

def queue_item(episode: dict, master: Path, track: Path, credit: str, total: float) -> dict:
    slug = episode["slug"]
    thumb = THUMB_DIR / f"mansi_{slug}_dance_thumb.jpg"
    credit_line = credit.strip() or "Music: free-library track (set --credit before posting)"
    note = ("Original script + AI-generated stills (locked character). "
            "Cut on the beat of a free-library track. " + credit_line)
    return {
        "id": f"mansi_{slug}_dance",
        "slug": f"{slug}_dance",
        "channel": "mansi_wanders",
        "format": "dance_beat_cut",
        "title": f"{episode['place']} · {episode.get('hook') or episode['title']}",
        "hook": episode.get("hook", ""),
        "yt_title": f"{episode['place']} on the beat | {episode.get('hook') or episode['title']} #shorts",
        "description": (episode.get("description", "").rsplit("\n\n", 1)[0]
                        + f"\n\n{credit_line}\n\nMusic edit. The visuals are AI-styled illustrations."),
        "tags": episode.get("tags", []) + ["dance", "music edit", "mansi wanders"],
        "ig_caption": episode.get("ig_caption", ""),
        "fb_caption": episode.get("fb_caption", ""),
        "fb_title": episode["title"],
        "video_file": master.name,
        "video_path": str(master),
        "thumbnail_file": thumb.name,
        "thumbnail_path": str(thumb),
        "footage_sha256": "",
        "footage_source": "generated",
        "asset_note": note,
        "music_file": track.name,
        "music_credit": credit_line,
        "duration": round(total, 2),
        "status": "SCHEDULED",
        "order": 0,
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "published_at": None,
        "live_urls": {"youtube": None, "facebook": None, "instagram": None, "telegram": None},
    }


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #

def main() -> int:
    ap = argparse.ArgumentParser(description="Zero-cost Mansi music edit cut on the beat")
    ap.add_argument("--track", default="", help="Path to a cleared music file (mp3/wav)")
    ap.add_argument("--credit", default="", help="Attribution line, e.g. \"Music: Artist — YouTube Audio Library\"")
    ap.add_argument("--list", action="store_true", help="Show episodes that have cached stills")
    ap.add_argument("--analyze", action="store_true", help="Print bpm and cut plan, render nothing")
    ap.add_argument("--only", default="", help="One episode slug")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--offset", type=float, default=0.0, help="Skip this many seconds of the track")
    ap.add_argument("--beats-per-cut", type=float, default=DEFAULT_BEATS_PER_CUT)
    ap.add_argument("--max-seconds", type=float, default=MAX_SECONDS)
    ap.add_argument("--queue", action="store_true", help="Add the result to the channel queue as SCHEDULED")
    args = ap.parse_args()

    catalog = load_catalog()

    if args.list:
        rows = [(e["slug"], len(stills_for(e["slug"]))) for e in catalog]
        for slug, n in rows:
            log(f"{'READY' if n >= 2 else 'NEEDS IMAGES':<13} {slug:<22} {n} still(s)")
        log("\nREADY episodes can be built with no image cost. NEEDS IMAGES would call Replicate, so this script skips them.")
        return 0

    if not args.track:
        log("No --track given. Pass a cleared track, e.g. "
            "--track assets/bgm/track.mp3 --credit \"Music: ... — YouTube Audio Library\"")
        return 2
    track = Path(args.track)
    if not track.is_absolute():
        track = BASE_DIR / track
    if not track.exists():
        log(f"Track not found: {track}")
        return 2

    if not args.credit.strip():
        log("[warn] No --credit line. The description will say the credit is missing. "
            "Set it before you publish.")
    if not any(word in args.credit.lower() for word in FREE_LIBRARIES):
        log("[warn] The credit does not name a free library or an owned licence. "
            "A commercial track gets a Content ID claim.")

    info = analyse_track(track)

    if args.analyze:
        cuts = build_cuts(info["bpm"], info["duration"], args.offset,
                          args.beats_per_cut, args.max_seconds)
        total = sum(c["dur"] for c in cuts)
        log(f"[plan] {len(cuts)} cuts, {total:.1f}s, first cut {cuts[0]['dur']:.2f}s. "
            f"Nothing rendered, nothing spent.")
        return 0

    episodes = choose_episodes(catalog, args.only, args.limit)
    if not episodes:
        log("Nothing to build. Run --list to see which episodes have stills.")
        return 1

    queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8")) if QUEUE_PATH.exists() else []
    existing = {q.get("id") for q in queue}
    started = time.time()
    built = 0

    for episode in episodes:
        item_id = f"mansi_{episode['slug']}_dance"
        if item_id in existing and not args.queue:
            log(f"[skip] {item_id} is already queued")
            continue
        master = render_episode(episode, track, info, args)
        built += 1
        if not args.queue:
            log(f"[*] {episode['slug']}: not queued (add --queue after you check it)")
            continue
        if item_id in existing:
            log(f"[*] {episode['slug']}: already in the queue, left unchanged")
            continue
        item = queue_item(episode, master, track, args.credit, audio_duration(master))
        item["order"] = max([x.get("order", 0) for x in queue], default=0) + 1
        queue.append(item)
        QUEUE_PATH.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")
        log(f"[+] queued: {item_id} (order {item['order']})")

    log("")
    log(f"built {built} episode(s) in {time.time() - started:.0f}s")
    log("cost: $0.00 — no image or video model was called")
    if built:
        log("Check the first one by eye: if the cuts drift off the music, "
            "change --beats-per-cut or --offset, not the code.")
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    sys.exit(main())
