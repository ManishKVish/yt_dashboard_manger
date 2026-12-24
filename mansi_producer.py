#!/usr/bin/env python3
"""
mansi_producer.py — original, faceless-produced travel shorts for Mansi Wanders.

What it makes, per episode in channels/mansi_wanders/topics_catalog.json:
  - one locked character: a single AI reference portrait is generated once and every
    later still is an image-edit of that portrait, so the face does not drift between
    places (this is the whole point of the channel format — same girl, new place, new look)
  - 3 stills per episode (one per scene), 1080x1920, Ken Burns push-in
  - Hinglish voiceover (edge-tts en-IN), burnt Anton captions, brand bar + handle
  - one master mp4 + thumbnail, appended to channels/mansi_wanders/queue_database.json
    as SCHEDULED

Deliberately NOT the hub's mansi job: that one downloads a third-party clip and face-swaps
it, which is re-uploaded content under YouTube's 1 Oct 2026 Shorts rule. Here every pixel
is generated or ours.

Cost is image generation only (TTS, render and encode are local and free):
  1 reference portrait (once, cached) + 3 stills per episode via flux-kontext-dev.
  See COST_* constants and the summary printed at the end.

Usage
  py -3 mansi_producer.py                     # every episode not already queued
  py -3 mansi_producer.py --limit 1
  py -3 mansi_producer.py --only varanasi_sunrise
  py -3 mansi_producer.py --no-queue          # render only
  py -3 mansi_producer.py --force-images      # regenerate cached stills
"""

import argparse
import asyncio
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
SCRATCH = BASE.parent
CHANNEL_DIR = BASE / "channels" / "mansi_wanders"
CATALOG_PATH = CHANNEL_DIR / "topics_catalog.json"
QUEUE_PATH = CHANNEL_DIR / "queue_database.json"
ASSET_DIR = BASE / "assets" / "mansi_scenes"
REF_PATH = ASSET_DIR / "_mansi_ref.jpg"
OUT_DIR = BASE / "output"
THUMB_DIR = OUT_DIR / "thumbnails"
TEMP_DIR = BASE / "temp" / "mansi"
FONTS_DIR = SCRATCH / "fonts"

VOICE = "en-IN-NeerjaNeural"
RATE = "+6%"
GAP_SECONDS = 0.14
W, H, FPS = 1080, 1920, 30

HANDLE = "@mansiwanders"
BRAND = "MANSI WANDERS"
INK = (255, 255, 255)
ACCENT = (240, 128, 92)

# Replicate list prices, USD per image (checked Dec 2026; verify before scaling up).
COST_KONTEXT = 0.025   # black-forest-labs/flux-kontext-dev
COST_REF = 0.025       # black-forest-labs/flux-dev (one per channel, cached forever)

# Pinned versions: client.run("owner/model") leaves prediction.version empty with the
# installed replicate SDK and pydantic rejects the response, so always pass a version.
MODEL_REF = (
    "black-forest-labs/flux-dev:"
    "6e4a938f85952bdabcc15aa329178c4d681c52bf25a0342403287dc26944661d"
)
MODEL_KONTEXT = (
    "black-forest-labs/flux-kontext-dev:"
    "85723d503c17da3f9fd9cecfb9987a8bf60ef747fd8f68a25d7636f88260eb59"
)

CHARACTER = (
    "A photorealistic portrait of a young Indian woman in her mid-twenties, long dark "
    "wavy hair parted in the middle, warm brown eyes, defined eyebrows, soft natural "
    "makeup, light brown skin with natural texture, wearing a deep maroon cotton kurta "
    "with small gold jhumka earrings, standing against a plain warm beige studio "
    "backdrop, soft window daylight, 85mm lens, sharp focus on the face, vertical 9:16"
)

EDIT_PREFIX = (
    "Keep the same woman's face and identity as the reference photo. Change her clothing "
    "completely to what the scene describes — do not reuse the reference outfit. Change "
    "the scene, pose and lighting as described. She faces the camera in every shot. "
)

SWAPPER_MODEL = SCRATCH / "face-swapper" / "inswapper_128.onnx"

SPEND = {"kontext": 0, "ref": 0}
_FACE = {}


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def _load(path: Path):
    img = Image.open(path)
    if img.mode in ("P", "LA"):
        img = img.convert("RGB")
    return img


def run(cmd: list, cwd: Path = None) -> subprocess.CompletedProcess:
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=str(cwd) if cwd else None)
    if res.returncode != 0:
        raise RuntimeError(
            f"command failed ({res.returncode}): {' '.join(str(c) for c in cmd)}\n{res.stderr[-1500:]}"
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


# --------------------------------------------------------------------------- #
# images
# --------------------------------------------------------------------------- #

def _client():
    try:
        import replicate
        from dotenv import load_dotenv
    except ImportError as e:
        raise RuntimeError(f"replicate/dotenv not installed: {e}")
    load_dotenv(BASE / ".env", override=True)
    token = os.getenv("REPLICATE_API_TOKEN", "").strip()
    if not token:
        raise RuntimeError("REPLICATE_API_TOKEN is not set in .env")
    return replicate.Client(api_token=token)


def _run_model(client, ref: str, payload: dict, attempts: int = 6):
    """Replicate throttles this account to 6 predictions/minute under $5 credit, so a
    burst of stills 429s. Back off and retry rather than losing the episode."""
    import re
    import time as _t
    for attempt in range(1, attempts + 1):
        try:
            return client.run(ref, input=payload)
        except Exception as e:
            msg = str(e)
            if "429" not in msg and "throttled" not in msg.lower():
                raise
            wait = 8.0
            m = re.search(r"resets in ~?(\d+)\s*s", msg)
            if m:
                wait = max(5.0, float(m.group(1)) + 2)
            if attempt == attempts:
                raise
            log(f"    throttled (429); retrying in {wait:.0f}s ({attempt}/{attempts - 1})")
            _t.sleep(wait)
    raise RuntimeError("unreachable")


def _save_output(output, dest: Path) -> Path:
    import urllib.request
    if isinstance(output, list):
        output = output[0]
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = getattr(output, "url", None)
    if url:
        urllib.request.urlretrieve(str(url), str(dest))
    elif hasattr(output, "read"):
        data = output.read()
        dest.write_bytes(data if isinstance(data, bytes) else data.encode())
    else:
        urllib.request.urlretrieve(str(output), str(dest))
    if not dest.exists() or dest.stat().st_size < 20_000:
        raise RuntimeError(f"generated image looks empty: {dest}")
    return dest


def ensure_ref(force: bool = False) -> Path:
    if REF_PATH.exists() and REF_PATH.stat().st_size > 50_000 and not force:
        log(f"character reference cached: {REF_PATH.name}")
        return REF_PATH
    log("generating the locked character reference (one per channel, cached) ...")
    client = _client()
    out = _run_model(
        client,
        MODEL_REF,
        {
            "prompt": CHARACTER,
            "aspect_ratio": "9:16",
            "output_format": "jpg",
            "output_quality": 95,
            "num_outputs": 1,
        },
    )
    _save_output(out, REF_PATH)
    SPEND["ref"] += 1
    log(f"reference ready: {REF_PATH.name}")
    return REF_PATH


def _face_models():
    """insightface + inswapper, already on disk for the hub's mansi job."""
    if _FACE:
        return _FACE["app"], _FACE["swapper"]
    import cv2  # noqa: F401  (imported for the caller)
    import insightface
    from insightface.app import FaceAnalysis

    app = FaceAnalysis(name="buffalo_l", allowed_modules=["detection", "recognition"],
                       providers=["CPUExecutionProvider"])
    app.prepare(ctx_id=0, det_size=(640, 640))
    swapper = insightface.model_zoo.get_model(str(SWAPPER_MODEL), providers=["CPUExecutionProvider"])
    _FACE.update({"app": app, "swapper": swapper})
    return app, swapper


def lock_identity(ref: Path, still: Path) -> bool:
    """Paste the reference face onto every generated still.

    flux-kontext alone drifts: three edits of one portrait came back as three
    different women. An explicit swap makes the identity deterministic instead of
    hoping the model stays on-model.
    """
    try:
        import cv2
        app, swapper = _face_models()
    except Exception as e:
        log(f"    face lock unavailable ({type(e).__name__}: {e}); still left as generated")
        return False

    def biggest(faces):
        return max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))

    src = cv2.imread(str(ref))
    src_faces = app.get(src) if src is not None else []
    if not src_faces:
        log("    face lock: no face in the reference, skipped")
        return False
    target = cv2.imread(str(still))
    if target is None:
        return False
    faces = app.get(target)
    if not faces:
        log("    face lock: no face detected in the still, left as generated")
        return False
    out = swapper.get(target, biggest(faces), biggest(src_faces), paste_back=True)
    cv2.imwrite(str(still), out, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
    return True


def ensure_scene_image(slug: str, idx: int, prompt: str, ref: Path, force: bool = False) -> Path:
    dest = ASSET_DIR / slug / f"scene_{idx + 1}.jpg"
    marker = dest.with_suffix(".locked")
    if dest.exists() and dest.stat().st_size > 50_000 and not force:
        log(f"    still {idx + 1} cached: {dest.name}")
        if not marker.exists():
            log(f"    still {idx + 1}: identity not locked yet — locking")
            if lock_identity(ref, dest):
                marker.write_text("ok", encoding="utf-8")
        return dest
    log(f"    still {idx + 1}: generating ({slug}) ...")
    client = _client()
    with open(ref, "rb") as fh:
        out = _run_model(
            client,
            MODEL_KONTEXT,
            {
                "input_image": fh,
                "prompt": EDIT_PREFIX + prompt,
                "aspect_ratio": "9:16",
                "output_format": "jpg",
                "output_quality": 95,
                "guidance": 2.8,
                "num_inference_steps": 30,
            },
        )
    _save_output(out, dest)
    SPEND["kontext"] += 1
    if lock_identity(ref, dest):
        marker.write_text("ok", encoding="utf-8")
    log(f"    still {idx + 1}: {dest.name} ({dest.stat().st_size / 1024:.0f} KB)")
    return dest


# --------------------------------------------------------------------------- #
# overlays / visuals
# --------------------------------------------------------------------------- #

def cover_crop(path: Path, w: int, h: int) -> Image.Image:
    im = _load(path).convert("RGB")
    scale = max(w / im.width, h / im.height)
    im = im.resize((max(w, int(im.width * scale) + 1), max(h, int(im.height * scale) + 1)),
                   Image.Resampling.LANCZOS)
    left = (im.width - w) // 2
    top = (im.height - h) // 2
    return im.crop((left, top, left + w, top + h))


def build_overlay(out_png: Path, place: str, region: str) -> Path:
    """Static 1080x1920 RGBA layer: scrims + brand furniture. Does not move with the push-in."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = img.load()
    for y in range(H):
        if y < 380:
            a = int(215 * (1 - y / 380) ** 1.3)
        elif y > H - 460:
            a = int(248 * ((y - (H - 460)) / 460) ** 0.9)
        else:
            a = 0
        if a:
            for x in range(W):
                px[x, y] = (0, 0, 0, a)

    draw = ImageDraw.Draw(img, "RGBA")
    draw.text((56, 52), BRAND, font=font("Anton-Regular.ttf", 66), fill=INK + (250,))

    # place pill — the accent colour alone disappeared against bright skies
    f_pill = font("Montserrat.ttf", 30)
    label = place.upper()
    tw = draw.textlength(label, font=f_pill)
    draw.rounded_rectangle([56, 132, 56 + tw + 44, 184], radius=25, fill=ACCENT + (255,))
    draw.text((78, 145), label, font=f_pill, fill=(22, 14, 12, 255))

    # bottom: place / region + handle
    draw.line([(56, H - 236), (W - 56, H - 236)], fill=ACCENT + (230,), width=4)
    f_place = font("Montserrat.ttf", 42)
    f_handle = font("Montserrat.ttf", 34)
    # soft shadow, otherwise light-grey type disappears over bright stone/sand
    draw.text((59, H - 205), f"{place} · {region}", font=f_place, fill=(0, 0, 0, 220))
    draw.text((56, H - 208), f"{place} · {region}", font=f_place, fill=INK + (255,))
    draw.text((59, H - 139), HANDLE, font=f_handle, fill=(0, 0, 0, 220))
    draw.text((56, H - 142), HANDLE, font=f_handle, fill=(245, 245, 250, 250))
    img.save(out_png)
    return out_png


def build_ass(text: str, dur: float, out_ass: Path) -> Path:
    def fmt(seconds: float) -> str:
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
Style: Caption,Anton,88,&H00FFFFFF,&H00000000,&H00101010,&H90000000,-1,0,0,0,100,100,1,0,1,8,3,2,80,80,330,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    body = text.replace("\n", r"\N")
    event = f"Dialogue: 0,{fmt(0.0)},{fmt(max(0.4, dur))},Caption,,0,0,0,,{{\\fad(90,70)}}{body}"
    out_ass.write_text(header + event + "\n", encoding="utf-8")
    return out_ass


# --------------------------------------------------------------------------- #
# audio
# --------------------------------------------------------------------------- #

def synthesize(text: str, out_mp3: Path) -> None:
    asyncio.run(edge_tts.Communicate(text, voice=VOICE, rate=RATE).save(str(out_mp3)))


def build_narration(episode: dict, work: Path) -> tuple:
    beats = []
    concat_lines = []
    cursor = 0.0
    gap_wav = work / "gap.wav"
    if not gap_wav.exists():
        run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
            "-t", str(GAP_SECONDS), str(gap_wav),
        ])

    n = len(episode["beats"])
    for idx, beat in enumerate(episode["beats"], 1):
        mp3 = work / f"beat_{idx:02d}.mp3"
        wav = work / f"beat_{idx:02d}.wav"
        synthesize(beat["say"], mp3)
        run(["ffmpeg", "-y", "-i", str(mp3), "-ar", "44100", "-ac", "2", str(wav)])
        dur = audio_duration(wav)
        beats.append({
            "show": beat["show"],
            "scene": int(beat.get("scene", 0)) % max(1, len(episode["scenes"])),
            "start": cursor,
            "dur": dur,
            "segment": dur + (GAP_SECONDS if idx < n else 0.0),
        })
        concat_lines.append(f"file '{wav.name}'")
        cursor += dur
        if idx < n:
            concat_lines.append("file 'gap.wav'")
            cursor += GAP_SECONDS
        log(f"    voice {idx}/{n}: {dur:5.2f}s  {beat['show']}")

    concat_file = work / "concat.txt"
    concat_file.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")
    raw = work / "narration_raw.wav"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "concat.txt",
         "-c", "copy", "narration_raw.wav"], cwd=work)
    narr = work / "narration.aac"
    run([
        "ffmpeg", "-y", "-i", str(raw),
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-ar", "48000", "-c:a", "aac", "-b:a", "192k", str(narr),
    ])
    return beats, narr, cursor


# --------------------------------------------------------------------------- #
# render
# --------------------------------------------------------------------------- #

def render_episode(episode: dict, force_images: bool = False) -> Path:
    slug = episode["slug"]
    work = TEMP_DIR / slug
    work.mkdir(parents=True, exist_ok=True)
    for stale in list(work.glob("beat_*")) + list(work.glob("seg_*.mp4")):
        stale.unlink()

    log(f"[*] {slug}: {episode['place']} — {episode['look']}")
    ref = ensure_ref()
    stills = []
    # The look is repeated on every scene prompt. Naming it only once let kontext keep the
    # reference photo's outfit on the other two stills, so the "new place, new dress" idea broke.
    outfit = (
        f" She is wearing exactly this and nothing else: {episode['look']}. "
        "Do not reuse the outfit from the reference photo."
    )
    for i, prompt in enumerate(episode["scenes"]):
        stills.append(ensure_scene_image(slug, i, prompt + outfit, ref, force=force_images))

    log(f"[*] {slug}: voiceover ({VOICE}, {len(episode['beats'])} beats)")
    beats, narration, total = build_narration(episode, work)

    overlay = build_overlay(work / "overlay.png", episode["place"], episode["region"])

    local_fonts = work / "fonts"
    local_fonts.mkdir(exist_ok=True)
    for name in ("Anton-Regular.ttf", "Montserrat.ttf"):
        src = FONTS_DIR / name
        if src.exists() and not (local_fonts / name).exists():
            (local_fonts / name).write_bytes(src.read_bytes())

    seg_files = []
    log(f"[*] {slug}: rendering {len(beats)} segments ({total:.1f}s total)")
    for idx, beat in enumerate(beats, 1):
        seg_dur = beat["segment"]
        frames = max(1, int(math.ceil(seg_dur * FPS)))
        ass = build_ass(beat["show"], seg_dur, work / f"cap_{idx:02d}.ass")
        src = cover_crop(stills[beat["scene"]], W, H)
        still_png = work / f"still_{idx:02d}.png"
        src.save(still_png)

        seg = work / f"seg_{idx:02d}.mp4"
        vf = (
            "[0:v]scale=1080:1920,"
            "zoompan=z='min(zoom+0.00028,1.10)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d=1:s={W}x{H}:fps={FPS}[bg];"
            "[bg][1:v]overlay=format=auto[ov];"
            f"[ov]ass={ass.name}:fontsdir=fonts[v]"
        )
        run([
            "ffmpeg", "-y",
            "-loop", "1", "-framerate", str(FPS), "-i", still_png.name,
            "-loop", "1", "-framerate", str(FPS), "-i", overlay.name,
            "-filter_complex", vf,
            "-map", "[v]",
            "-frames:v", str(frames),
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
            "-r", str(FPS),
            seg.name,
        ], cwd=work)
        seg_files.append(seg)
        log(f"    segment {idx}/{len(beats)}: {seg_dur:5.2f}s  scene {beat['scene'] + 1}  ({seg.name})")

    listfile = work / "segments.txt"
    listfile.write_text("\n".join(f"file '{s.name}'" for s in seg_files) + "\n", encoding="utf-8")
    silent = work / "video_silent.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "segments.txt",
         "-c", "copy", "video_silent.mp4"], cwd=work)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    master = OUT_DIR / f"mansi_{slug}_master.mp4"
    run([
        "ffmpeg", "-y",
        "-i", str(silent), "-i", str(narration),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-t", f"{total:.3f}", "-movflags", "+faststart",
        str(master),
    ])

    THUMB_DIR.mkdir(parents=True, exist_ok=True)
    thumb = THUMB_DIR / f"mansi_{slug}_thumb.jpg"
    run(["ffmpeg", "-y", "-ss", "1.10", "-i", str(master),
         "-frames:v", "1", "-q:v", "2", str(thumb)])

    dur = audio_duration(master)
    log(f"[+] {slug}: {master.name} ({master.stat().st_size / 1e6:.1f} MB, {dur:.1f}s)")
    return master


def queue_item(episode: dict, master: Path) -> dict:
    slug = episode["slug"]
    item = {
        "id": f"mansi_{slug}",
        "slug": slug,
        "channel": "mansi_wanders",
        "title": episode["title"],
        "hook": episode.get("hook", ""),
        "yt_title": episode["yt_title"],
        "description": episode["description"],
        "tags": episode["tags"],
        "ig_caption": episode["ig_caption"],
        "fb_caption": episode["fb_caption"],
        "fb_title": episode["title"],
        "video_file": master.name,
        "video_path": str(master),
        "footage_sha256": "",
        "footage_source": "generated",
        "asset_note": "original script + AI-generated stills (locked character) + TTS narration",
        "thumbnail_file": f"mansi_{slug}_thumb.jpg",
        "thumbnail_path": str(THUMB_DIR / f"mansi_{slug}_thumb.jpg"),
        "status": "SCHEDULED",
        "order": 0,
        "duration": round(audio_duration(master), 2),
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "published_at": None,
        "live_urls": {"youtube": None, "facebook": None, "instagram": None, "telegram": None},
    }
    try:
        from growth_optimizer import apply_growth_metadata
        apply_growth_metadata(item, "mansi_wanders")
    except Exception as ge:
        log(f"⚠️ growth metadata skipped for {slug}: {ge}")
    return item


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default="")
    ap.add_argument("--no-queue", action="store_true")
    ap.add_argument("--force-images", action="store_true")
    args = ap.parse_args()

    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8")) if QUEUE_PATH.exists() else []
    done = {q.get("slug") for q in queue}

    todo = [e for e in catalog if e["slug"] not in done and (not args.only or e["slug"] == args.only)]
    if args.limit:
        todo = todo[: args.limit]
    if not todo:
        log("Nothing to produce: every catalog episode is already queued.")
        return 0

    log(f"Producing {len(todo)} episode(s); {len(done)} already queued.")
    started = time.time()
    added = []
    for episode in todo:
        master = render_episode(episode, force_images=args.force_images)
        if args.no_queue:
            log(f"[*] {episode['slug']}: --no-queue, not added")
            continue
        item = queue_item(episode, master)
        item["order"] = max([x.get("order", 0) for x in queue], default=0) + 1
        queue.append(item)
        QUEUE_PATH.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")
        added.append(episode["slug"])
        log(f"[+] queued: {item['id']} (order {item['order']})")

    spend = SPEND["kontext"] * COST_KONTEXT + SPEND["ref"] * COST_REF
    log("")
    log(f"images generated: {SPEND['kontext']} still(s) + {SPEND['ref']} reference")
    log(f"estimated Replicate spend this run: ${spend:.3f}")
    if added:
        scheduled = [x for x in queue if x.get("status") == "SCHEDULED"]
        per_video = spend / len(todo)
        log(f"cost per video this run: ${per_video:.3f}")
        log(f"mansi_wanders now has {len(scheduled)} SCHEDULED item(s) "
            f"(~{len(scheduled)} day runway at 1/day)")
    log(f"done in {time.time() - started:.0f}s")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    raise SystemExit(main())
