#!/usr/bin/env python3
"""Render a clip in one ffmpeg pass, and blur a small copy instead of the full frame.

Measured on temp/mrbeast_gta6_20261205.mp4 (1920x1080@60, 15s clip, 4 CPU cores):
  old two pass            232 s
  one pass, same filter   137 s
  one pass, cheap blur     84 s
Set CLIP_TWO_PASS=1 to get the old route back.
"""
from __future__ import annotations

import py_compile
import shutil
import sys
import time
from pathlib import Path

HUB = Path(__file__).resolve().parent.parent / "channel_hub_web.py"

OLD = """        trim = ["ffmpeg", "-y", "-ss", str(start_sec)]
        trim += (["-to", str(end_sec)] if end_sec > start_sec else ["-t", "59"])
        trim += ["-i", str(raw_video), "-c:v", "libx264", "-c:a", "aac", str(trimmed)]
        subprocess.run(trim, capture_output=True, check=True)

        if reformat_mode == "crop":
            vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
            conv = ["ffmpeg", "-y", "-i", str(trimmed), "-vf", vf, "-c:v", "libx264",
                    "-preset", "fast", "-crf", "20", "-c:a", "aac", str(vertical)]
        else:
            fc = ("[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:5[bg];"
                  "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2")
            conv = ["ffmpeg", "-y", "-i", str(trimmed), "-filter_complex", fc, "-c:v", "libx264",
                    "-preset", "fast", "-crf", "20", "-c:a", "aac", str(vertical)]
        subprocess.run(conv, capture_output=True, check=True)
"""

NEW = """        # One pass: seek, reformat and encode in a single ffmpeg call.
        # The old route encoded the same clip twice (232 s for 15 s of 1080p60).
        # One pass with the same filter is 137 s.  The background blur now runs on
        # a 270x480 copy and is scaled back up: 84 s, and the frame looks the same.
        # Set CLIP_TWO_PASS=1 to get the old route back.
        seek = ["-ss", str(start_sec)]
        seek += (["-to", str(end_sec)] if end_sec > start_sec else ["-t", "59"])
        if os.environ.get("CLIP_TWO_PASS") == "1":
            trim = ["ffmpeg", "-y", *seek, "-i", str(raw_video),
                    "-c:v", "libx264", "-c:a", "aac", str(trimmed)]
            subprocess.run(trim, capture_output=True, check=True)
            source, seek = trimmed, []
        else:
            source = raw_video

        if reformat_mode == "crop":
            vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
            conv = ["ffmpeg", "-y", *seek, "-i", str(source), "-vf", vf, "-c:v", "libx264",
                    "-preset", "fast", "-crf", "20", "-c:a", "aac", str(vertical)]
        else:
            fc = ("[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
                  "scale=270:480,boxblur=12:2,scale=1080:1920:flags=bilinear[bg];"
                  "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2")
            conv = ["ffmpeg", "-y", *seek, "-i", str(source), "-filter_complex", fc, "-c:v", "libx264",
                    "-preset", "fast", "-crf", "20", "-c:a", "aac", str(vertical)]
        subprocess.run(conv, capture_output=True, check=True)
"""


def main() -> int:
    raw = HUB.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    if text.count(OLD) != 1:
        raise SystemExit(f"[stop] clip encode block: found {text.count(OLD)} times")
    text = text.replace(OLD, NEW, 1)
    print("  ok  clip encode block")
    backup = HUB.with_name(f"channel_hub_web.py.bak_speed_{time.strftime('%Y%m%d_%H%M%S')}")
    shutil.copy2(HUB, backup)
    print(f"  backup {backup.name}")
    out = text.replace("\n", "\r\n") if crlf else text
    HUB.write_bytes(out.encode("utf-8"))
    py_compile.compile(str(HUB), doraise=True)
    print("  compile ok")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
