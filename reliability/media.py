#!/usr/bin/env python3
"""reliability.media - check the film before the platform refuses it.

Instagram answered HTTP 400 with ProcessingFailedError on 2026-12-12, and the
report of that failure had no file detail: no size, no duration, no codec. So
the cause is still unproven. This module records those facts for every file,
and checks the shape Instagram accepts before the upload starts.

Rules used
    a real file, not empty
    duration 3 s to 900 s (Reels)
    a portrait frame (9:16 is the target; another shape is a warning)
    H.264 video, yuv420p pixel format
    AAC audio, or no audio at all
A hard problem stops the upload. A warning only goes in the record.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

MIN_SECONDS = 3.0
MAX_SECONDS = 900.0
AUDIO_OK = ("aac", "mp4a", "none", "")
VIDEO_OK = ("h264", "avc1")
PIX_OK = ("yuv420p", "yuvj420p")
PORTRAIT_RATIO = 9 / 16
RATIO_TOLERANCE = 0.06


def ffprobe_bin() -> str:
    return shutil.which("ffprobe") or "ffprobe"


def sha256(path: Path, chunk: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            digest.update(block)
    return digest.hexdigest()


def probe(path: Path, timeout: int = 30) -> dict:
    """Raw ffprobe facts. An empty dict means ffprobe could not read the file."""
    cmd = [ffprobe_bin(), "-v", "error", "-print_format", "json",
           "-show_format", "-show_streams", str(path)]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except Exception:
        return {}
    if out.returncode != 0:
        return {}
    try:
        return json.loads(out.stdout or "{}")
    except json.JSONDecodeError:
        return {}


def facts(path: Path) -> dict:
    """The record for one file: size, hash, duration, frame, codecs."""
    path = Path(path)
    row = {"path": str(path), "size_bytes": None, "sha256": None, "duration_s": None,
           "width": None, "height": None, "fps": None, "video_codec": None,
           "pix_fmt": None, "audio_codec": None, "probe_ok": False}
    if not path.exists():
        return row
    try:
        row["size_bytes"] = path.stat().st_size
        row["sha256"] = sha256(path)
    except OSError:
        return row
    data = probe(path)
    if not data:
        return row
    row["probe_ok"] = True
    fmt = data.get("format") or {}
    try:
        row["duration_s"] = float(fmt.get("duration")) if fmt.get("duration") else None
    except (TypeError, ValueError):
        row["duration_s"] = None
    for stream in data.get("streams") or []:
        kind = stream.get("codec_type")
        if kind == "video" and row["video_codec"] is None:
            row["video_codec"] = stream.get("codec_name")
            row["pix_fmt"] = stream.get("pix_fmt")
            row["width"] = stream.get("width")
            row["height"] = stream.get("height")
            rate = stream.get("avg_frame_rate") or stream.get("r_frame_rate") or ""
            try:
                num, _, den = str(rate).partition("/")
                row["fps"] = round(float(num) / float(den or 1), 2)
            except (TypeError, ValueError, ZeroDivisionError):
                row["fps"] = None
        elif kind == "audio" and row["audio_codec"] is None:
            row["audio_codec"] = stream.get("codec_name")
    if row["duration_s"] is None and data.get("format", {}).get("duration"):
        try:
            row["duration_s"] = float(data["format"]["duration"])
        except (TypeError, ValueError):
            pass
    return row


def validate(path: Path, require_audio: bool = False) -> dict:
    """Check one file for a Reels upload.

    Returns {"ok", "problems", "warnings", "facts"}. A problem is a reason to
    stop. A warning goes in the record and the upload still runs.
    """
    row = facts(path)
    problems, warnings = [], []
    if row["size_bytes"] is None:
        problems.append(f"no readable file at {path}")
        return {"ok": False, "problems": problems, "warnings": warnings, "facts": row}
    if row["size_bytes"] < 10_000:
        problems.append(f"file is only {row['size_bytes']} bytes")
    if not row["probe_ok"]:
        # Not a warning: a file no decoder can read is a file Instagram refuses.
        problems.append("ffprobe could not read this file: it is not a valid video")
    if row["duration_s"] is not None:
        if row["duration_s"] < MIN_SECONDS:
            problems.append(f"duration {row['duration_s']:.1f}s is under {MIN_SECONDS:.0f}s")
        elif row["duration_s"] > MAX_SECONDS:
            problems.append(f"duration {row['duration_s']:.0f}s is over {MAX_SECONDS:.0f}s")
    codec = (row["video_codec"] or "").lower()
    if codec and codec not in VIDEO_OK:
        problems.append(f"video codec {codec} is not H.264")
    pix = (row["pix_fmt"] or "").lower()
    if pix and pix not in PIX_OK:
        problems.append(f"pixel format {pix} is not yuv420p")
    audio = (row["audio_codec"] or "").lower()
    if require_audio and not audio:
        problems.append("no audio stream")
    elif audio and audio not in AUDIO_OK:
        problems.append(f"audio codec {audio} is not AAC")
    width, height = row["width"], row["height"]
    if width and height:
        if width > height:
            problems.append(f"frame {width}x{height} is landscape; Reels wants portrait")
        else:
            ratio = width / height
            if abs(ratio - PORTRAIT_RATIO) > RATIO_TOLERANCE:
                warnings.append(f"frame {width}x{height} is not 9:16")
    return {"ok": not problems, "problems": problems, "warnings": warnings, "facts": row}


def save_validation(conn, content_id: str, result: dict) -> None:
    """Write one check to media_validation. The same file is stored once."""
    from .db import utcnow

    row = result.get("facts") or {}
    conn.execute(
        """INSERT INTO media_validation
           (content_id, path, sha256, size_bytes, duration_s, width, height, fps,
            video_codec, pix_fmt, audio_codec, valid, reason, checked_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT (content_id, sha256) DO UPDATE SET
             valid=excluded.valid, reason=excluded.reason, checked_at=excluded.checked_at""",
        (content_id, row.get("path"), row.get("sha256"), row.get("size_bytes"),
         row.get("duration_s"), row.get("width"), row.get("height"), row.get("fps"),
         row.get("video_codec"), row.get("pix_fmt"), row.get("audio_codec"),
         1 if result.get("ok") else 0,
         "; ".join((result.get("problems") or []) + (result.get("warnings") or [])) or "ok",
         utcnow()),
    )


# The controlled test. A file built to these settings is the control for a
# failed source file: if the control publishes and the source does not, the
# source is the fault. Run it once, by hand, never from a scheduler.
CONTROL_ENCODE = (
    "ffmpeg -y -f lavfi -i color=c=0x1b2a41:s=1080x1920:r=30:d=8 "
    "-f lavfi -i sine=frequency=440:sample_rate=48000:duration=8 "
    "-c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p "
    "-c:a aac -b:a 128k -ar 48000 -ac 2 -movflags +faststart control_reel_8s.mp4"
)


def control_recipe() -> str:
    """The exact command that builds the known-good test file."""
    return CONTROL_ENCODE
