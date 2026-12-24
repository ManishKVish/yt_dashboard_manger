#!/usr/bin/env python3
"""Run the patched render_vertical_clip on a local file, with yt-dlp stubbed.

Checks that the one-pass route really runs and that the clip is 15 s long.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

SOURCE = BASE / "temp" / "mrbeast_gta6_20261205.mp4"

import channel_hub_web as hub  # noqa: E402

real_run = subprocess.run


def fake_run(argv, *a, **kw):
    if argv and str(argv[0]) == "yt-dlp":
        out = Path(argv[argv.index("-o") + 1])
        shutil.copy2(SOURCE, out)
        return subprocess.CompletedProcess(argv, 0, "", "")
    return real_run(argv, *a, **kw)


hub.subprocess.run = fake_run
start = time.perf_counter()
out = hub.render_vertical_clip(str(SOURCE), 0, 15, "blur_bg", False, "_speedtest")
took = round(time.perf_counter() - start, 1)

probe = real_run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                  "-of", "default=nw=1:nk=1", str(out)], capture_output=True, text=True)
print(f"render_seconds={took}")
print(f"output={out.name} size_mb={out.stat().st_size / 1024 / 1024:.2f}")
print(f"duration={probe.stdout.strip()}")
try:
    out.unlink()
except OSError:
    pass
