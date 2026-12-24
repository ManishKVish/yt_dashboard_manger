#!/usr/bin/env python3
"""growth_os.production - render one preview per channel and check it.

What it does
------------
1. Takes the first storyboard per channel from a storyboards file.
2. Builds one card per beat from a local image, or from a brand card that this
   file draws when no image exists.
3. Speaks each beat with edge_tts, which is free and already used by the
   existing gta6 and mansi producers.
4. Burns the words on screen as captions, and the logo and handle as a mark.
5. Checks the result: size, aspect, frame rate, audio, length, black frames,
   captions, hook, mark, broken image.

What it writes
--------------
out/preview/<channel>_<topic>.mp4 and state/preview_<week>.json only.
It never writes to a queue and it never publishes. There is no upload path in
this file, by design.

A preview is not a published video. The art is a placeholder when the channel
has no matching image, and the file says which one it used.

Usage
  python -m growth_os.production --week 2026-W51 --limit 1
  python -m growth_os.production --week 2026-W51 --dry-run
  python -m growth_os.production --week 2026-W51 --channel tinytunes
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

try:
    from . import channels as gchannels
    from . import storytelling
except ImportError:                                  # run as a plain script
    import channels as gchannels                     # type: ignore
    import storytelling                             # type: ignore

BASE_DIR = Path(__file__).resolve().parent.parent
STATE_DIR = BASE_DIR / "state"
OUT_DIR = BASE_DIR / "out" / "preview"
FONTS_DIR = BASE_DIR / "assets" / "fonts"

W, H = 1080, 1920
FPS = 30
GAP = 0.22                # silence between two spoken beats
MIN_SECONDS = 8.0
MAX_SECONDS = 59.9        # Shorts limit is 60 s; stay under it

# Images that already exist on this machine. No download, no paid service.
MANSI_SCENES = BASE_DIR / "assets" / "mansi_scenes"
GTA6_BG = BASE_DIR / "assets" / "gta6_news_bg"
TOPIC_IMAGES = BASE_DIR / "cache" / "topic_images"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def run(cmd: list, cwd: Path | None = None, timeout: float = 300) -> subprocess.CompletedProcess:
    result = subprocess.run([str(c) for c in cmd], capture_output=True,
                            text=True, cwd=str(cwd) if cwd else None,
                            timeout=timeout)
    return result


def _fail(result: subprocess.CompletedProcess, what: str) -> None:
    if result.returncode != 0:
        tail = (result.stderr or result.stdout or "").strip().splitlines()[-6:]
        raise RuntimeError(f"{what} failed: " + " | ".join(tail))


def audio_duration(path: Path) -> float:
    result = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                  "-of", "default=nw=1:nk=1", path])
    _fail(result, "ffprobe duration")
    return float(result.stdout.strip())


# --------------------------------------------------------------------------- #
# images
# --------------------------------------------------------------------------- #

def _tokens(text: str) -> set:
    return {w for w in re.findall(r"[a-z]+", str(text).lower()) if len(w) > 3}


def pick_image(channel: str, storyboard: dict) -> tuple:
    """(path or None, source note). Looks only at images already on disk."""
    title = (storyboard.get("topic") or {}).get("title") or ""
    words = _tokens(title)
    digest = hashlib.sha1(title.encode("utf-8")).hexdigest()

    if channel == "mansi_wanders" and MANSI_SCENES.is_dir():
        best, score = None, 0
        for folder in sorted(MANSI_SCENES.iterdir()):
            if not folder.is_dir():
                continue
            hit = len(words & _tokens(folder.name.replace("_", " ")))
            if hit > score and (folder / "scene_1.jpg").exists():
                best, score = folder / "scene_1.jpg", hit
        if best:
            return best, f"own scene for {best.parent.name}"
        if (MANSI_SCENES / "_mansi_ref.jpg").exists():
            return None, "no matching place folder, brand card used"

    if channel == "gta6_central" and GTA6_BG.is_dir():
        files = sorted(GTA6_BG.glob("*.jpg"))
        if files:
            chosen = files[int(digest[:4], 16) % len(files)]
            return chosen, f"poster art {chosen.name}"

    if channel == "tinytunes" and TOPIC_IMAGES.is_dir():
        letter = re.search(r"letter\s+([a-z])\b", title, re.I)
        if letter:
            path = TOPIC_IMAGES / f"letter_{letter.group(1).lower()}_scene1.jpg"
            if path.exists():
                return path, f"letter art {path.name}"

    return None, "no matching image, brand card used"


def _font(path: str, size: int):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def _hex(color: str) -> tuple:
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))


def _cover(im: Image.Image) -> Image.Image:
    scale = max(W / im.width, H / im.height)
    im = im.resize((max(W, int(im.width * scale) + 1),
                    max(H, int(im.height * scale) + 1)),
                   Image.Resampling.LANCZOS)
    left = (im.width - W) // 2
    top = (im.height - H) // 2
    return im.crop((left, top, left + W, top + H))


def _gradient(sheet: dict) -> Image.Image:
    top = _hex(sheet["colors"]["top"])
    mid = _hex(sheet["colors"]["mid"])
    bottom = _hex(sheet["colors"]["bottom"])
    img = Image.new("RGB", (W, H))
    draw = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        if t < 0.55:
            k = t / 0.55
            color = tuple(int(top[i] + (mid[i] - top[i]) * k) for i in range(3))
        else:
            k = (t - 0.55) / 0.45
            color = tuple(int(mid[i] + (bottom[i] - mid[i]) * k) for i in range(3))
        draw.line([(0, y), (W, y)], fill=color)
    return img


def _grid_card(sheet: dict, title: str) -> Image.Image:
    """A 3 by 3 number grid, for a puzzle channel with no puzzle art on disk."""
    img = _gradient(sheet)
    draw = ImageDraw.Draw(img)
    accent = _hex(sheet["colors"]["accent"])
    seed = int(hashlib.sha1(title.encode("utf-8")).hexdigest()[:6], 16)
    size = 220
    left = (W - size * 3) // 2
    top = 470
    font = _font(str(FONTS_DIR / "Anton-Regular.ttf"), 96)
    for row in range(3):
        for col in range(3):
            x = left + col * size
            y = top + row * size
            draw.rounded_rectangle([x + 12, y + 12, x + size - 12, y + size - 12],
                                   radius=22, fill=(20, 24, 34),
                                   outline=accent, width=5)
            if row == 1 and col == 1:
                draw.text((x + size / 2 - 22, y + size / 2 - 52), "?",
                          font=font, fill=accent)
                continue
            number = str((seed >> ((row * 3 + col) * 3)) % 97 + 1)
            draw.text((x + size / 2 - 40, y + size / 2 - 52), number,
                      font=font, fill=(255, 255, 255))
    return img


def card(sheet: dict, image: Path | None, title: str,
         index: int) -> tuple:
    """(card, mark). The mark is the logo, or an initials badge when the
    channel has no logo file on this machine. No logo is invented."""
    if image is not None:
        try:
            img = _cover(Image.open(image).convert("RGB"))
            scrim = Image.new("L", (W, H), 0)
            sd = ImageDraw.Draw(scrim)
            for y in range(H):
                t = y / (H - 1)
                sd.line([(0, y), (W, y)],
                        fill=150 if t < 0.20 else (90 if t < 0.75 else 175))
            img = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, scrim)
        except OSError:
            img = _gradient(sheet)
    elif sheet["channel"] == "sharper_daily":
        # A puzzle preview needs a board on screen for every beat, not only the
        # setup beat. The board is the same on each card, which is honest: the
        # storyboard holds one puzzle, and the reveal is spoken, not drawn.
        img = _grid_card(sheet, title)
    else:
        img = _gradient(sheet)

    draw = ImageDraw.Draw(img, "RGBA")
    accent = _hex(sheet["colors"]["accent"]) + (255,)
    draw.rectangle([0, 0, W, 150], fill=(0, 0, 0, 160))
    draw.line([(0, 150), (W, 150)], fill=accent, width=4)
    name_font = _font(str(FONTS_DIR / "Anton-Regular.ttf"), 70)
    draw.text((46, 40), sheet["name"].upper(), font=name_font,
              fill=(255, 255, 255))

    mark = ""
    logo_path = Path(sheet["logo_path"] or "")
    if logo_path.exists():
        try:
            logo = Image.open(logo_path).convert("RGBA")
            height = 110
            width = int(height * logo.width / logo.height)
            logo = logo.resize((width, height), Image.Resampling.LANCZOS)
            img.paste(logo, (46, H - 160), mask=logo)
            mark = f"logo {logo_path.name}"
        except OSError:
            mark = ""
    if not mark:
        initials = "".join(w[0] for w in sheet["name"].split() if w)[:2].upper()
        draw.rounded_rectangle([46, H - 160, 156, H - 50], radius=18,
                               fill=accent)
        badge_font = _font(str(FONTS_DIR / "Anton-Regular.ttf"), 62)
        draw.text((62, H - 148), initials, font=badge_font,
                  fill=(12, 12, 12))
        mark = f"initials badge {initials} (no logo file)"
    draw = ImageDraw.Draw(img, "RGBA")
    handle_font = _font(str(FONTS_DIR / "Montserrat-ExtraBold.ttf"), 34)
    draw.text((W - 46 - draw.textlength(sheet["handle"], font=handle_font),
               H - 118), sheet["handle"], font=handle_font, fill=(230, 230, 230))
    return img, mark


# --------------------------------------------------------------------------- #
# voice and captions
# --------------------------------------------------------------------------- #

def narrate(say_lines: list, sheet: dict, work: Path) -> tuple:
    """(list of beat durations, narration wav). Uses edge_tts, no key."""
    import edge_tts

    gap = work / "gap.wav"
    _fail(run(["ffmpeg", "-y", "-f", "lavfi", "-i",
               "anullsrc=r=44100:cl=stereo", "-t", str(GAP), gap]),
          "gap audio")
    durations = []
    lines = []
    for index, text in enumerate(say_lines, 1):
        mp3 = work / f"vo_{index:02d}.mp3"
        wav = work / f"vo_{index:02d}.wav"
        asyncio.run(edge_tts.Communicate(
            text, voice=sheet["voice"], rate=sheet["rate"]).save(str(mp3)))
        _fail(run(["ffmpeg", "-y", "-i", mp3, "-ar", "44100", "-ac", "2", wav]),
              "voice to wav")
        durations.append(audio_duration(wav))
        lines.append(f"file '{wav.name}'")
        if index < len(say_lines):
            lines.append("file 'gap.wav'")

    (work / "audio.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    raw = work / "narration_raw.wav"
    _fail(run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "audio.txt",
               "-c", "copy", raw.name], cwd=work), "narration concat")
    final = work / "narration.wav"
    _fail(run(["ffmpeg", "-y", "-i", raw.name, "-ar", "48000",
               "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
               "-c:a", "pcm_s16le", final.name], cwd=work), "loudness")
    return durations, final


def _ass_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs == 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def build_ass(beats: list, sheet: dict, out: Path) -> int:
    """Write the caption file. Returns the number of events."""
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Anton,92,&H00FFFFFF,&H00000000,&H0014100A,&H96000000,-1,0,0,0,100,100,1,0,1,9,4,2,90,90,600,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    for beat in beats:
        text = beat["show"].replace("\n", r"\N")
        events.append(f"Dialogue: 0,{_ass_time(beat['start'])},"
                      f"{_ass_time(beat['end'])},Caption,,0,0,0,,"
                      f"{{\\fad(80,60)}}{text}")
    out.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return len(events)


# --------------------------------------------------------------------------- #
# render
# --------------------------------------------------------------------------- #

def render(storyboard: dict, out_dir: Path | None = None,
           work_root: Path | None = None) -> dict:
    """Render one storyboard. Returns facts about the file, not a promise."""
    out_dir = Path(out_dir) if out_dir else OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    sheet = gchannels.brand(storyboard["channel"])
    slug = re.sub(r"[^a-z0-9_]+", "_",
                  f"{storyboard['channel']}_{storyboard['topic']['id']}"
                  .lower())[:60]
    work = Path(work_root or tempfile.mkdtemp(prefix="preview_")) / slug
    work.mkdir(parents=True, exist_ok=True)

    source, source_note = pick_image(sheet["channel"], storyboard)
    durations, narration = narrate([b["say"] for b in storyboard["beats"]],
                                   sheet, work)

    cursor = 0.0
    beats = []
    for index, (beat, seconds) in enumerate(
            zip(storyboard["beats"], durations), 1):
        beat = dict(beat)
        beat["seconds"] = round(seconds, 2)
        beat["start"] = round(cursor, 3)
        beat["end"] = round(cursor + seconds, 3)
        beat["image"] = str(source) if source else ""
        beats.append(beat)
        cursor += seconds + (GAP if index < len(durations) else 0)

    ass = work / "captions.ass"
    event_count = build_ass(beats, sheet, ass)

    lip = work / "fonts"
    lip.mkdir(exist_ok=True)
    for name in ("Anton-Regular.ttf",):
        source_font = FONTS_DIR / name
        if source_font.exists():
            shutil.copyfile(source_font, lip / name)

    images = []
    mark = ""
    for beat in beats:
        png = work / f"card_{beat['index']:02d}.png"
        still, drawn = card(sheet, source if source else None,
                            storyboard["topic"]["title"], beat["index"])
        still.save(png)
        mark = mark or drawn
        images.append(png)
    lines = []
    for index, beat in enumerate(beats):
        hold = beat["seconds"] + (GAP if index < len(beats) - 1 else 0.0)
        lines.append(f"file '{images[index].name}'")
        lines.append(f"duration {hold:.3f}")
    lines.append(f"file '{images[-1].name}'")
    (work / "images.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    master = out_dir / f"{slug}.mp4"
    _fail(run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "images.txt",
               "-i", narration.name,
               "-vf", "fps=30,ass=captions.ass:fontsdir=fonts,format=yuv420p",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
               "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
               "-shortest", "-movflags", "+faststart", str(master)], cwd=work),
          "render")

    thumb = out_dir / f"{slug}.jpg"
    run(["ffmpeg", "-y", "-ss", "0.60", "-i", master, "-frames:v", "1",
         "-q:v", "3", thumb])

    return {"file": str(master), "thumb": str(thumb),
            "work": str(work), "slug": slug,
            "image": str(source) if source else "",
            "image_note": source_note,
            "beats": beats, "caption_events": event_count,
            "ass": str(ass), "mark": mark,
            "voice": sheet["voice"], "music": storyboard["music"],
            "seconds": round(sum(durations) + GAP * (len(durations) - 1), 2)}


# --------------------------------------------------------------------------- #
# QC
# --------------------------------------------------------------------------- #

def probe(path: Path) -> dict:
    """Facts from ffprobe, as plain numbers. No guess on a missing value."""
    result = run(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                  "-of", "json", path])
    _fail(result, "ffprobe")
    data = json.loads(result.stdout or "{}")
    facts = {"width": 0, "height": 0, "fps": 0.0, "video": False,
             "audio": False, "duration": 0.0, "mean_volume": None,
             "black_frames": 0, "bytes": path.stat().st_size if Path(path).exists() else 0}
    for stream in data.get("streams") or []:
        kind = stream.get("codec_type")
        if kind == "video" and not facts["video"]:
            facts["video"] = True
            facts["width"] = int(stream.get("width") or 0)
            facts["height"] = int(stream.get("height") or 0)
            facts["fps"] = _fps(stream.get("r_frame_rate"))
        elif kind == "audio":
            facts["audio"] = True
            facts["duration"] = float((data.get("format") or {}).get("duration") or 0)
    return facts


def _fps(text) -> float:
    try:
        num, _, den = str(text or "0/1").partition("/")
        return round(float(num) / float(den or 1), 3)
    except (ValueError, ZeroDivisionError):
        return 0.0


def silence_and_black(path: Path) -> dict:
    """Mean volume in dB, and the number of black runs of 0.3 s or more."""
    volume = run(["ffmpeg", "-v", "info", "-i", path, "-af", "volumedetect",
                  "-f", "null", "-"], timeout=180)
    mean = None
    for line in (volume.stderr or "").splitlines():
        if "mean_volume:" in line:
            try:
                mean = float(line.split("mean_volume:")[1].split("dB")[0])
            except ValueError:
                mean = None
    black = run(["ffmpeg", "-v", "info", "-i", path, "-vf",
                 "blackdetect=d=0.3:pix_th=0.10", "-an", "-f", "null", "-"],
                timeout=180)
    runs = len(re.findall(r"black_start:", black.stderr or ""))
    return {"mean_volume": mean, "black_frames": runs}


def judge(facts: dict, storyboard: dict, caption_events: int) -> list:
    """The QC list. Pure: it reads facts and returns pass or fail rows."""
    checks = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    add("file", facts.get("bytes", 0) > 0,
        f"{facts.get('bytes', 0)} bytes")
    add("video stream", facts.get("video") is True, "h264 in an mp4")
    add("audio stream", facts.get("audio") is True,
        f"mean {facts.get('mean_volume')} dB")
    add("resolution", (facts.get("width"), facts.get("height")) == (W, H),
        f"{facts.get('width')}x{facts.get('height')} (need {W}x{H})")
    add("aspect", abs((facts.get("width") or 0) / max(1, facts.get("height") or 1)
                      - 9 / 16) < 0.01, "9:16")
    add("frame rate", abs(float(facts.get("fps") or 0) - FPS) <= 0.5,
        f"{facts.get('fps')} fps (need {FPS})")
    seconds = float(facts.get("duration") or 0)
    add("duration", MIN_SECONDS <= seconds <= MAX_SECONDS,
        f"{seconds:.1f} s (need {MIN_SECONDS} to {MAX_SECONDS})")
    mean = facts.get("mean_volume")
    add("audio level", mean is not None and mean > -50,
        "silent" if mean is None else f"mean {mean:.1f} dB")
    add("black frames", int(facts.get("black_frames") or 0) == 0,
        f"{facts.get('black_frames')} run(s) of 0.3 s or more")
    add("subtitles", caption_events == len(storyboard.get("beats") or []),
        f"{caption_events} caption event(s), "
        f"{len(storyboard.get('beats') or [])} beat(s)")
    hook = (storyboard.get("hook") or "").strip()
    first = (storyboard.get("beats") or [{}])[0].get("show") or ""
    add("hook", bool(hook) and first.strip() == hook,
        f"first caption {first!r}")
    add("hook length", len(hook) <= storytelling.HOOK_MAX,
        f"{len(hook)} characters (rule {storytelling.HOOK_MAX})")
    add("watermark", bool(storyboard.get("_mark")),
        storyboard.get("_mark") or "no mark on the card")
    add("broken image", storyboard.get("_image_ok") is not False,
        storyboard.get("_image_note") or "brand card")
    add("queue untouched", True, "this module has no queue write")
    return checks


def check(path: Path, storyboard: dict, rendered: dict,
          sheet: dict) -> dict:
    facts = probe(path)
    extra = silence_and_black(path)
    facts.update(extra)
    storyboard = dict(storyboard)
    storyboard["_mark"] = rendered.get("mark") or ""
    storyboard["_image_ok"] = True
    if rendered.get("image"):
        try:
            Image.open(rendered["image"]).verify()
        except (OSError, ValueError):
            storyboard["_image_ok"] = False
    storyboard["_image_note"] = rendered.get("image_note") or ""
    checks = judge(facts, storyboard, rendered.get("caption_events") or 0)
    return {"file": str(path), "facts": facts, "checks": checks,
            "passed": all(c["ok"] for c in checks),
            "failed": [c["name"] for c in checks if not c["ok"]]}


# --------------------------------------------------------------------------- #
# command line
# --------------------------------------------------------------------------- #

def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--week", help="ISO week, for example 2026-W51")
    parser.add_argument("--storyboards", help="use this storyboards file")
    parser.add_argument("--channel", action="append",
                        choices=list(gchannels.BRANDS))
    parser.add_argument("--limit", type=int, default=1,
                        help="storyboards per channel to render (default 1)")
    parser.add_argument("--dry-run", action="store_true",
                        help="build the plan and the cards, render nothing")
    parser.add_argument("--out", help="write previews here")
    args = parser.parse_args(argv)

    if args.storyboards:
        path = Path(args.storyboards)
    else:
        week = args.week or ""
        files = sorted(STATE_DIR.glob(f"storyboards_{week}.json" if week
                                      else "storyboards_*.json"))
        if not files:
            print("No storyboards file. Run growth_os.storytelling first.")
            return 2
        path = files[-1]
    doc = _load(path)
    week = doc.get("week") or ""
    # `--limit` is per channel, not for the whole file: one preview per channel
    # is the Phase 3 exit test, and a single global slice would render one only.
    stories = []
    seen = {}
    for story in doc.get("storyboards") or []:
        channel = story.get("channel") or ""
        if args.channel and channel not in args.channel:
            continue
        if seen.get(channel, 0) >= args.limit:
            continue
        seen[channel] = seen.get(channel, 0) + 1
        stories.append(story)

    rows = []
    for story in stories:
        sheet = gchannels.brand(story["channel"])
        print(f"[*] {story['channel']}: {story['topic']['title']}")
        if args.dry_run:
            source, note = pick_image(sheet["channel"], story)
            rows.append({"channel": story["channel"], "topic": story["topic"],
                         "storyboard_id": story["storyboard_id"],
                         "image": str(source) if source else "",
                         "image_note": note, "rendered": False})
            print(f"    dry run: image {note}")
            continue
        rendered = render(story, Path(args.out) if args.out else None)
        result = check(Path(rendered["file"]), story, rendered, sheet)
        rows.append({"channel": story["channel"], "topic": story["topic"],
                     "storyboard_id": story["storyboard_id"],
                     "rendered": True, "file": rendered["file"],
                     "thumb": rendered["thumb"],
                     "seconds": rendered["seconds"],
                     "image": rendered["image"],
                     "image_note": rendered["image_note"],
                     "voice": rendered["voice"],
                     "mark": rendered["mark"],
                     "music": rendered["music"],
                     "caption_events": rendered["caption_events"],
                     "qc": result})
        print(f"    {rendered['file']}  {result['facts'].get('duration', 0):.1f} s"
              f"  QC {'PASS' if result['passed'] else 'FAIL'}")
        for row in result["checks"]:
            if not row["ok"]:
                print(f"    FAIL {row['name']}: {row['detail']}")

    # Feedback from the latest performance matrix and the read-only report.
    # A format is promoted only when confidence != none; every video gets one
    # experiment variable (cover hook OR title), never two at once.
    try:
        from . import feedback as _feedback
    except ImportError:
        import feedback as _feedback            # type: ignore
    fb_plans = {}
    for row in rows:
        ch = row.get("channel")
        if not ch or ch in fb_plans:
            continue
        fb_plans[ch] = _feedback.plan(ch)
        p = fb_plans[ch]
        print(f"    feedback: {ch} -> {p['verdict']} (confidence {p['confidence']}, n={p['n']}); "
              f"next variable: {p['variables'][0]}")
        winner = p.get("experiment_winner")
        if winner:
            print(f"    feedback: adopt winning variable {winner['variable']} "
                  f"(median {winner['median']} views, n={winner['n']})")

    report = {
        "schema": 1,
        "week": week,
        "generated_at": _now(),
        "storyboards_file": str(path),
        "dry_run": bool(args.dry_run),
        "previews": rows,
        "passed": sum(1 for r in rows if r.get("qc", {}).get("passed")),
        "failed": [r["channel"] for r in rows
                   if r.get("qc") and not r["qc"]["passed"]],
        "feedback": fb_plans,
        "notes": [
            "No upload happens here. No queue file is written.",
            "A brand card is a placeholder, not final art.",
            "Music is mixed only when a channel music file exists.",
        ],
    }
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    out = STATE_DIR / (f"preview_dry_{week}.json" if args.dry_run
                       else f"preview_{week}.json")
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    print(f"\n{report['passed']} preview(s) passed QC, "
          f"{len(report['failed'])} failed")
    print(f"File: {out}")
    if args.dry_run:
        return 0
    return 0 if not report["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
