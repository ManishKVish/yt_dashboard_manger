#!/usr/bin/env python3
"""Append the render-speed notes to PROBLEMS.md, keeping CRLF line endings."""
from __future__ import annotations

import sys
from pathlib import Path

DOC = Path(__file__).resolve().parent.parent / "PROBLEMS.md"

NOTE = """
---

## F. Speed notes (2026-12-14)

### F1. The clip render encoded every clip twice
- Old route: `render_vertical_clip` wrote a trimmed copy, then encoded again with the blur filter.
- Cost: 232 s for a 15 s clip from a 1080p60 source, on 4 cores.
- Fix: one ffmpeg pass, and the background blur runs on a 270x480 copy.
- Check: `_patch/test_clip_speed.py` ran the real function, 85.6 s, clip is 15.000 s, 10.84 MB.
  Frames of old and new route look the same.
- Old route is still there: set `CLIP_TWO_PASS=1` to use it.
- Backup of the hub before the change: `channel_hub_web.py.bak_speed_20261214_173652`.

### F2. No hardware encoder on this machine
- `ffmpeg -encoders` lists `h264_nvenc`, but the test fails: `Conversion failed!`.
- `nvidia-smi` is not found. The machine has 4 CPU cores and no NVIDIA GPU.
- Effect: hardware encode is not an option. Do not set `h264_nvenc` in any script.

### F3. Rust is not installed
- `cargo` and `rustc` are not on PATH.
- Effect: a Rust hot path needs a toolchain first. It would not help this project now,
  because the slow part is x264 inside ffmpeg, not Python. Saves and analysis run in
  under 0.2 s.
"""


def main() -> int:
    raw = DOC.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    if "## F. Speed notes" in text:
        print("  already there")
        return 0
    text = text.rstrip("\n") + "\n" + NOTE
    out = text.replace("\n", "\r\n") if crlf else text
    DOC.write_bytes(out.encode("utf-8"))
    print("  ok  PROBLEMS.md updated")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
