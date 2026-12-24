#!/usr/bin/env python3
"""growth_os.analytics - one reading per post, with a quality word.

What a reading is
-----------------
One row per post and platform: the numbers, the time they were read, the age of
the post in hours, and the age bucket the reading belongs to.

Quality, never a fake zero
--------------------------
- `ok`        the platform gave a number
- `null`      the platform has no number for this post, or no post at all
- `not_read`  the platform was not asked, because the rights are missing

A missing number is printed as `-`. It is never printed as 0, because 0 views
and unknown views are different facts.

Meta
----
Instagram and Facebook numbers need `read_insights` and
`instagram_manage_insights`. Those rights are not granted, so this module does
not call Meta at all and every Meta row says `not_read`.

What it writes
--------------
state/analytics_<YYYY-MM-DD>.json and state/analytics_history.json. It never
writes to a queue and it never publishes.

Usage
  python -m growth_os.analytics
  python -m growth_os.analytics --channel sharper_daily
  python -m growth_os.analytics --snapshot      # fresh numbers, then a reading
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

try:
    from . import research
except ImportError:                                  # run as a plain script
    import research                                  # type: ignore

BASE_DIR = Path(__file__).resolve().parent.parent
STATE_DIR = BASE_DIR / "state"
ARCHIVE = BASE_DIR / "records" / "post_archive.json"
HISTORY = STATE_DIR / "analytics_history.json"

SCHEMA = 1
BUCKETS = (1, 6, 24, 48, 168, 720)        # 1 h, 6 h, 1 d, 2 d, 7 d, 30 d
PLATFORMS = ("youtube", "facebook", "instagram", "telegram")
META_PLATFORMS = ("facebook", "instagram")
META_REASON = ("Meta numbers were not copied yet; run meta_insights.py, "
               "then growth_os.analytics --snapshot")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _ts(text) -> datetime | None:
    if not text or not isinstance(text, str):
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def bucket_for(hours: float) -> int:
    """The smallest age bucket that holds this reading."""
    for bucket in BUCKETS:
        if hours <= bucket:
            return bucket
    return BUCKETS[-1]


def age_hours(post: dict, platform: dict) -> float | None:
    """Hours from publishing to the reading. None when a stamp is missing."""
    start = _ts(post.get("published_at")) or _ts(post.get("generated_at"))
    read = _ts((platform or {}).get("stats_at"))
    if start is None or read is None:
        return None
    return round(max(0.0, (read - start).total_seconds() / 3600.0), 2)


def reading(post: dict, platform: str) -> dict:
    """One row: the number, its quality, its age and its bucket."""
    block = (post.get("platforms") or {}).get(platform) or {}
    stats = block.get("stats") if isinstance(block, dict) else None
    row = {
        "key": post.get("key") or "",
        "channel": post.get("channel") or "",
        "platform": platform,
        "post_id": block.get("id") if isinstance(block, dict) else None,
        "stats_at": block.get("stats_at") if isinstance(block, dict) else "",
        "age_hours": None,
        "bucket_hours": None,
        "quality": "null",
        "reason": "",
        "views": None,
        "likes": None,
        "comments": None,
    }
    if not isinstance(block, dict) or not block.get("id"):
        row["reason"] = "no post on this platform"
        return row
    if not isinstance(stats, dict):
        if platform in META_PLATFORMS:
            row["quality"] = "not_read"
            row["reason"] = ("Meta numbers were not copied yet "
                             "(run meta_insights.py, then --snapshot)")
        else:
            row["reason"] = "no numbers were copied for this post"
        return row
    for field in ("views", "likes", "comments"):
        value = stats.get(field)
        row[field] = int(value) if isinstance(value, (int, float)) else None
    if platform in META_PLATFORMS:
        # Meta reports other fields per platform. Keep them so a reader can
        # check the platform's own number against the Meta reference.
        for field in ("saved", "shares", "total_interactions",
                      "post_video_followers", "post_video_share_count"):
            if isinstance(stats.get(field), (int, float)):
                row[field] = int(stats[field])
        if row["views"] is None:
            row["quality"] = "null"
            row["reason"] = ("Meta returned no view count for this post "
                             "(only saves, shares or followers)")
            return row
    if row["views"] is None:
        row["reason"] = "the read returned no view count"
        return row
    hours = age_hours(post, block)
    row["age_hours"] = hours
    row["bucket_hours"] = bucket_for(hours) if hours is not None else None
    row["quality"] = "ok"
    return row


def build(posts: dict, channels: list[str] | None = None) -> dict:
    """All readings from the archive. Pure: no file is written."""
    rows = []
    skipped = 0
    for post in posts.values():
        channel = post.get("channel") or ""
        # Legacy rows carry no channel. Grouping them under "unknown" made a
        # 339-row block that cannot be acted on, so they are counted, not mixed in.
        if not channel:
            skipped += 1
            continue
        if channels and channel not in channels:
            continue
        for platform in PLATFORMS:
            rows.append(reading(post, platform))

    summary = {}
    for row in rows:
        channel = row["channel"] or "unknown"
        block = summary.setdefault(channel, {
            "posts": 0, "by_platform": {}, "by_quality": {},
        })
        block["by_quality"][row["quality"]] = (
            block["by_quality"].get(row["quality"], 0) + 1)
        platform = block["by_platform"].setdefault(
            row["platform"], {"ok": 0, "null": 0, "not_read": 0, "median_views": None})
        platform[row["quality"]] = platform.get(row["quality"], 0) + 1
    for channel, block in summary.items():
        block["posts"] = len({row["key"] for row in rows
                              if row["channel"] == channel})
        for platform, counts in block["by_platform"].items():
            values = [row["views"] for row in rows
                      if row["channel"] == channel
                      and row["platform"] == platform
                      and row["quality"] == "ok"]
            counts["median_views"] = (round(statistics.median(values), 1)
                                      if values else None)

    return {
        "schema": SCHEMA,
        "generated_at": _now(),
        "channels": channels or list(dict.fromkeys(
            str(p.get("channel"))
            for p in posts.values() if p.get("channel"))),
        "readings": rows,
        "summary": summary,
        "counts": dict(Counter(row["quality"] for row in rows)),
        "posts_without_channel": skipped,
        "filtered": bool(channels),
        "notes": [
            "A missing number is null, never 0.",
            f"{skipped} legacy post(s) carry no channel and are left out.",
            "Meta numbers come from meta_insights.py; a Meta row with no "
            "copied stats says not_read."
            "A reading belongs to the smallest bucket that holds its age.",
        ],
    }


def update_history(doc: dict, path: Path | None = None) -> Path:
    """Keep the first and the last value for each post, platform and bucket."""
    path = Path(path) if path else HISTORY
    try:
        history = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        history = {"schema": SCHEMA, "entries": {}}
    entries = history.setdefault("entries", {})
    for row in doc["readings"]:
        if row["quality"] != "ok" or row["bucket_hours"] is None:
            continue
        key = f"{row['key']}|{row['platform']}|{row['bucket_hours']}"
        entry = entries.get(key)
        if entry is None:
            entries[key] = {"key": row["key"], "channel": row["channel"],
                            "platform": row["platform"],
                            "bucket_hours": row["bucket_hours"],
                            "first_views": row["views"], "first_at": row["stats_at"],
                            "last_views": row["views"], "last_at": row["stats_at"],
                            "reads": 1}
        else:
            entry["last_views"] = row["views"]
            entry["last_at"] = row["stats_at"]
            entry["reads"] = int(entry.get("reads") or 0) + 1
    history["updated"] = _now()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(history, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    tmp.replace(path)
    return path


def refresh_numbers() -> int:
    """Read fresh numbers with post_archive.py, then read the stored archive.

    A curve needs more than one reading. Run this at 1 h, 6 h and 24 h after a
    post, and `update_history()` keeps the first and the last value per bucket.
    The read costs YouTube quota units, not money.
    """
    import subprocess
    result = subprocess.run(
        [sys.executable, str(BASE_DIR / "post_archive.py"), "--fetch"],
        cwd=str(BASE_DIR))
    return int(result.returncode)


def save(doc: dict, path: Path | None = None) -> Path:
    # A filtered run must not overwrite the full day file: a `--channel` run once
    # replaced the whole day with one channel, and the next report lost three.
    day = doc["generated_at"][:10]
    suffix = ("_partial_" + "-".join(doc["channels"])) if doc.get("filtered") else ""
    path = Path(path) if path else STATE_DIR / f"analytics_{day}{suffix}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
    return path


def show(value, quality: str) -> str:
    """Print a number, or a dash. Never a zero for an unknown."""
    if quality != "ok" or value is None:
        return "-" if quality == "null" else f"[{quality}]"
    return str(value)


def print_summary(doc: dict) -> None:
    print(f"{len(doc['readings'])} reading(s): {doc['counts']}")
    for channel, block in doc["summary"].items():
        print(f"\n{channel:14s} {block['posts']:3d} post(s)")
        for platform, counts in block["by_platform"].items():
            median = counts["median_views"]
            print(f"  {platform:10s} ok={counts.get('ok', 0):3d} "
                  f"null={counts.get('null', 0):3d} "
                  f"not_read={counts.get('not_read', 0):3d} "
                  f"median={' - ' if median is None else median}")
    for note in doc["notes"]:
        print(f"  note: {note}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", action="append", choices=list(research.CHANNELS))
    parser.add_argument("--archive", help="use this archive file")
    parser.add_argument("--out", help="write the daily file here")
    parser.add_argument("--history", help="write the history file here")
    parser.add_argument("--snapshot", action="store_true",
                        help="read fresh numbers first, then take this reading")
    args = parser.parse_args(argv)

    if args.snapshot:
        code = refresh_numbers()
        if code != 0:
            print(f"  ! the number read failed (exit {code}); the stored archive is used")

    archive = Path(args.archive) if args.archive else ARCHIVE
    if not archive.exists():
        print(f"No archive at {archive}. Run python post_archive.py first.")
        return 2
    data = json.loads(archive.read_text(encoding="utf-8"))
    posts = data.get("posts") or {}
    doc = build(posts, args.channel)
    doc["archive_generated_at"] = data.get("generated_at") or ""
    doc["meta_numbers_copied"] = int(data.get("meta_numbers_copied") or 0)
    doc["fresh_read"] = bool(args.snapshot)
    out = save(doc, Path(args.out) if args.out else None)
    history = update_history(doc, Path(args.history) if args.history else None)
    print_summary(doc)
    print(f"\nFile: {out}\nHistory: {history}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
