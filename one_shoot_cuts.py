#!/usr/bin/env python3
"""
one_shoot_cuts.py — one shoot becomes several shorts.

The Mansi plan (faceswap + background replace + cloth recolour over someone else's
video) stacks three fragile models on unusable input. The channel's own tagline
already describes a format that needs none of it: "Ek Ladki, Hazaron Raste, Har
Trip Me Naya Look" — one place, several outfits. That is shootable on a phone.

Takes a folder of your own clips and cuts each into N non-overlapping vertical
shorts with a hook baked in.

Deliberate limits:
  * Hooks come from your filenames or a --hooks JSON you write. It never invents a
    place name, price or claim.
  * Source footage must pass footage_registry (default deny), so this cannot be
    pointed at scraped video by accident.

Usage
  python one_shoot_cuts.py --source channels/mansi_wanders/source_pool --cuts 3 --dry-run
  python one_shoot_cuts.py --source ... --cuts 3 --queue
  python one_shoot_cuts.py --source ... --style blur --hooks hooks.json

Name clips like the place and look: goa-beach-look2.mp4 -> hook "GOA BEACH LOOK 2"
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from footage_registry import check as footage_check  # noqa: E402

CHANNEL = "mansi_wanders"
DEFAULT_SOURCE = BASE_DIR / "channels" / CHANNEL / "source_pool"
CUTS_DIRNAME = "_cuts"
FONT_CANDIDATES = [
    Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\fonts\BebasNeue-Regular.ttf"),
    Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\fonts\Montserrat[wght].ttf"),
    Path("C:/Windows/Fonts/impact.ttf"),
    Path("C:/Windows/Fonts/ariblk.ttf"),
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def prettify(stem: str) -> str:
    """goa-beach_look2 -> GOA BEACH LOOK 2. No invented words."""
    text = re.sub(r"[_\-]+", " ", stem)
    text = re.sub(r"(?<=[a-z])(?=[0-9])", " ", text)
    return re.sub(r"\s+", " ", text).strip().upper()


def probe_duration(path: Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, timeout=60,
    )
    try:
        return float((res.stdout or "0").strip())
    except ValueError:
        return 0.0


def plan_segments(duration: float, cuts: int, target_len: float, min_len: float) -> list:
    """Non-overlapping (start, length) pairs spread evenly across the clip."""
    if duration < min_len or cuts < 1:
        return []
    window = duration / cuts
    span = min(target_len, max(min_len, window - 0.3))
    out = []
    for i in range(cuts):
        start = round(i * window, 2)
        length = round(min(span, duration - start), 2)
        if length >= min_len:
            out.append((start, length))
    return out


def make_hook_png(text: str, out_path: Path, width: int = 1080, height: int = 1920) -> Path:
    from PIL import Image, ImageDraw, ImageFont

    font = None
    for candidate in FONT_CANDIDATES:
        if candidate.exists():
            try:
                font = ImageFont.truetype(str(candidate), 96)
                break
            except Exception:
                continue
    if font is None:
        font = ImageFont.load_default()

    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    words, lines, current = text.split(), [], ""
    for word in words:
        trial = f"{current} {word}".strip()
        if not current or draw.textlength(trial, font=font) <= width * 0.88:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)

    y = int(height * 0.13)
    for line in lines[:3]:
        draw.text(((width - draw.textlength(line, font=font)) / 2, y), line, font=font,
                  fill=(255, 255, 255, 255), stroke_width=8, stroke_fill=(0, 0, 0, 230))
        y += int(font.size * 1.18)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    return out_path


def _filter(style: str) -> str:
    if style == "blur":
        return (
            "[0:v]split[bg][fg];"
            "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:2[b];"
            "[fg]scale=1080:-2[f];[b][f]overlay=(W-w)/2:(H-h)/2[v0];"
            "[v0][1:v]overlay=0:0[v]"
        )
    return (
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1[v0];"
        "[v0][1:v]overlay=0:0[v]"
    )


def render_cut(src: Path, start: float, length: float, hook_png: Path, out: Path,
               style: str = "crop") -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(
        ["ffmpeg", "-y", "-ss", f"{start}", "-t", f"{length}", "-i", str(src),
         "-loop", "1", "-i", str(hook_png),
         "-filter_complex", _filter(style),
         "-map", "[v]", "-map", "0:a?",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "128k", "-shortest", str(out)],
        capture_output=True, text=True, timeout=900,
    )
    if res.returncode != 0 or not out.exists():
        tail = (res.stderr or "").strip().splitlines()[-3:]
        raise RuntimeError("ffmpeg failed: " + " | ".join(tail)[:400])
    return out


def queue_item(src: Path, cut: Path, hook: str, index: int) -> dict:
    return {
        "id": f"{CHANNEL}_{src.stem}_look{index}",
        "slug": f"{src.stem}_look{index}",
        "channel": CHANNEL,
        "title": hook,
        "hook": hook[:40],
        "yt_title": f"{hook} #Shorts",
        "description": f"{hook}\n\n#MansiWanders #TravelLooks #Shorts",
        "tags": ["MansiWanders", "TravelLooks", "Shorts"],
        "ig_caption": f"{hook}\n#MansiWanders #TravelLooks",
        "fb_caption": f"{hook}\n#MansiWanders",
        "fb_title": hook,
        "video_file": cut.name,
        "video_path": str(cut),
        "thumbnail_path": "",
        "source_clip": str(src),
        "status": "SCHEDULED",
        "generated_at": _now(),
        "published_at": None,
        "live_urls": {"youtube": None, "facebook": None, "instagram": None, "telegram": None},
    }


def append_to_queue(items: list) -> int:
    from publish_ledger import load_queue, save_queue

    queue = load_queue(CHANNEL)
    existing = {it.get("id") for it in queue}
    added = 0
    for item in items:
        if item["id"] in existing:
            continue
        item["order"] = len(queue) + 1
        queue.append(item)
        existing.add(item["id"])
        added += 1
    save_queue(CHANNEL, queue)
    return added


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Cut one shoot into several shorts")
    ap.add_argument("--source", default=str(DEFAULT_SOURCE))
    ap.add_argument("--cuts", type=int, default=3, help="variants per source clip")
    ap.add_argument("--len", type=float, default=22.0, help="target seconds per cut")
    ap.add_argument("--min", type=float, default=6.0, dest="min_len")
    ap.add_argument("--style", choices=["crop", "blur"], default="crop")
    ap.add_argument("--hooks", help="JSON mapping clip stem -> hook text")
    ap.add_argument("--queue", action="store_true", help="Append rendered cuts to the queue")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    source = Path(args.source)
    if not source.exists():
        print(f"Source folder not found: {source}")
        print("Create it and drop your own phone clips in, or pass --source.")
        return 1

    clips = sorted(source.glob("*.mp4"))
    if not clips:
        print(f"No .mp4 files in {source}")
        return 1

    hooks = json.loads(Path(args.hooks).read_text(encoding="utf-8")) if args.hooks else {}
    out_dir = source / CUTS_DIRNAME

    planned, refused = [], []
    for clip in clips:
        ok, reason, _ = footage_check(clip)
        if not ok:
            refused.append((clip.name, reason))
            continue
        segments = plan_segments(probe_duration(clip), args.cuts, args.len, args.min_len)
        if not segments:
            print(f"  skip {clip.name}: too short for {args.cuts} cut(s)")
            continue
        hook = hooks.get(clip.stem) or prettify(clip.stem)
        for idx, (start, length) in enumerate(segments, 1):
            planned.append((clip, start, length, hook, out_dir / f"{clip.stem}_look{idx}.mp4", idx))

    if refused:
        print("\nREFUSED (footage registry):")
        for name, reason in refused:
            print(f"  {name}: {reason}")
        print('  classify with: python footage_registry.py --register "<file>" --source own --note "..."')

    if not planned:
        print("\nNothing to render.")
        return 1

    print(f"\n{len(planned)} cut(s) from {len(clips)} clip(s) -> {out_dir}")
    for _clip, start, length, hook, out, _idx in planned:
        print(f"  {out.name:44s} {start:6.1f}s +{length:4.1f}s  hook: {hook}")

    if args.dry_run:
        print("\nDRY RUN — nothing rendered.")
        return 0

    queued = []
    for clip, start, length, hook, out, idx in planned:
        try:
            render_cut(clip, start, length, make_hook_png(hook, out.with_suffix(".hook.png")),
                       out, args.style)
        except Exception as e:
            print(f"  FAILED {out.name}: {str(e)[:200]}")
            continue
        print(f"  rendered {out.name}")
        queued.append(queue_item(clip, out, hook, idx))

    if args.queue and queued:
        print(f"\nQueued {append_to_queue(queued)} new item(s) to {CHANNEL}.")
    elif queued:
        print(f"\n{len(queued)} cut(s) rendered. Re-run with --queue to add them to the queue.")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    raise SystemExit(main())
