#!/usr/bin/env python3
"""Correct the blind-platform advice in video_intelligence.py.

YouTube is not an app-right problem: it needs an analytics snapshot run.
"""
from __future__ import annotations

import py_compile
import sys
import time
from pathlib import Path

MOD = Path(__file__).resolve().parent.parent / "video_intelligence.py"

OLD_ACTIONS = '''    blind = _blind_platforms(platforms)
    if blind:
        out.append({
            "level": "warn",
            "do": (f"Add the missing app rights for {', '.join(blind)}, then log "
                   "in again."),
            "why": ("Those platforms have posts but no numbers, so no change "
                    "there can be checked.")})
    return out
'''

NEW_ACTIONS = '''    blind = _blind_platforms(platforms)
    apps = [name for name in blind if name in ("Instagram", "Facebook")]
    if apps:
        out.append({
            "level": "warn",
            "do": (f"Add the missing app rights for {', '.join(apps)}, then log "
                   "in again."),
            "why": ("Those platforms have posts but no numbers, so no change "
                    "there can be checked.")})
    if "YouTube" in blind:
        out.append({
            "level": "warn",
            "do": ("Run RUN_ANALYTICS_SNAPSHOT.bat (python -m growth_os.analytics "
                   "--snapshot). If YouTube still shows no numbers, log in to "
                   "YouTube again."),
            "why": ("YouTube has posts but no analytics rows for this channel, so "
                    "no change can be checked.")})
    return out
'''

OLD_FINDING = '''            + ", ".join(PLATFORM_TITLES[b] for b in blind)
            + ". The fix is an app right, not an edit. See the rights list.",
'''

NEW_FINDING = '''            + ", ".join(PLATFORM_TITLES[b] for b in blind)
            + (". YouTube needs the analytics snapshot. The rest need an app right."
               if "YouTube" in blind else
               ". The fix is an app right, not an edit.")
            + " See the rights list.",
'''


def main() -> int:
    raw = MOD.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    for label, old, new in (("next actions", OLD_ACTIONS, NEW_ACTIONS),
                            ("finding text", OLD_FINDING, NEW_FINDING)):
        if text.count(old) != 1:
            raise SystemExit(f"[stop] {label}: found {text.count(old)} times")
        text = text.replace(old, new, 1)
        print(f"  ok  {label}")
    backup = MOD.with_name(f"video_intelligence.py.bak_tape_{time.strftime('%Y%m%d_%H%M%S')}")
    backup.write_bytes(MOD.read_bytes())
    print(f"  backup {backup.name}")
    out = text.replace("\n", "\r\n") if crlf else text
    MOD.write_bytes(out.encode("utf-8"))
    py_compile.compile(str(MOD), doraise=True)
    print("  compile ok")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
