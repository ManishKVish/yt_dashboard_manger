#!/usr/bin/env python3
"""growth_os.adapter - hand one approved video to the existing publisher.

What it does
------------
1. `build_row()` turns a package set into the queue item the autopilot already
   reads. Same keys, same types. Nothing new in the schema.
2. `append()` puts the row in a queue file, under a lock, after a backup.
3. `publish_once()` is for a manual run and for the contract tests. It calls
   `publish_video()` with the platforms that are still missing, then lets
   `publish_ledger` decide the new status.

What it does not do
-------------------
It does not upload by itself. The autopilot still picks a SCHEDULED row and calls
the same `publish_video()`. There is one upload path, not two.

`channel_id` is passed explicitly. Without it, `publish_video()` guesses the
channel from the env file path, and a copied token file made a video go out on
the wrong channel (B14). The argument is optional and defaults to the old guess.

Usage
  python -m growth_os.adapter --week 2026-W51 --check
  python -m growth_os.adapter --week 2026-W51 --append --queue PATH --apply
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

try:
    from . import approval, packaging
except ImportError:                                  # run as a plain script
    import approval                                  # type: ignore
    import packaging                                 # type: ignore

try:
    # publish_ledger.py sits at the project root, outside this package. It is
    # the only place that knows what "missing platform" means, so the adapter
    # uses it instead of a copy of the rule.
    import publish_ledger as ledger
except ImportError:                                  # pragma: no cover
    ledger = None

BASE_DIR = Path(__file__).resolve().parent.parent
STATE_DIR = BASE_DIR / "state"

LOCK_STALE_SECONDS = 120
LOCK_WAIT_SECONDS = 10.0

QUEUE_KEYS = {
    "id": str, "slug": str, "channel": str, "title": str, "yt_title": str,
    "description": str, "tags": list, "ig_caption": str, "fb_caption": str,
    "fb_title": str, "video_file": str, "video_path": str,
    "thumbnail_file": str, "thumbnail_path": str, "status": str,
    "order": int, "live_urls": dict, "platform_gaps": list, "hook": str,
}


class QueueLocked(RuntimeError):
    pass


@contextmanager
def queue_lock(path: Path, wait: float = LOCK_WAIT_SECONDS):
    """One writer at a time for a queue file.

    A lock file next to the queue is the flag. A lock older than two minutes is
    treated as left behind by a dead run and removed, so a crash cannot block the
    scheduler for ever.
    """
    path = Path(path)
    lock = path.with_name(path.name + ".lock")
    deadline = time.time() + wait
    handle = None
    while handle is None:
        try:
            handle = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                age = time.time() - lock.stat().st_mtime
            except OSError:
                age = 0
            if age > LOCK_STALE_SECONDS:
                try:
                    lock.unlink()
                except OSError:
                    pass
                continue
            if time.time() > deadline:
                raise QueueLocked(f"{lock} is held by another run")
            time.sleep(0.1)
    try:
        os.write(handle, str(os.getpid()).encode())
        os.close(handle)
        handle = None
        yield lock
    finally:
        if handle is not None:
            os.close(handle)
        try:
            lock.unlink()
        except OSError:
            pass


def build_row(package_doc: dict, preview: dict | None = None) -> dict:
    """The queue item, in the shape the autopilot reads today."""
    row = packaging.queue_row(package_doc, preview)
    row.setdefault("is_image_only", False)
    row.setdefault("thumb_offset_ms", 2500)
    row.setdefault("pinned_comment", "")
    row["channel"] = package_doc["channel"]
    return row


def schema_problems(row: dict) -> list:
    """Every key the autopilot reads, with the type it needs."""
    problems = []
    for key, kind in QUEUE_KEYS.items():
        if key not in row:
            problems.append(f"{key} is missing")
            continue
        value = row[key]
        if not isinstance(value, kind):
            problems.append(f"{key} is {type(value).__name__}, needs {kind.__name__}")
    if row.get("status") not in ("SCHEDULED", "PARTIAL", "PENDING_APPROVAL"):
        problems.append(f"status {row.get('status')!r} is not one the queue uses")
    if row.get("status") == "SCHEDULED" and not row.get("approval"):
        problems.append("a SCHEDULED row needs an approval record")
    return problems


def append(item: dict, queue_path: Path, preview: dict | None = None,
           apply: bool = False) -> dict:
    """Write one SCHEDULED row, under the lock, after a backup."""
    queue_path = Path(queue_path)
    with queue_lock(queue_path):
        return approval.write_queue(item, queue_path, preview, apply=apply)


def platform_flags(item: dict) -> dict:
    """True only where a platform is still missing. Never a second upload."""
    if ledger is not None:
        return ledger.platform_flags(item)
    targets = ("youtube", "facebook", "instagram", "telegram")
    live = item.get("live_urls") or {}
    return {p: not live.get(p) for p in targets}


def publish_once(item: dict, publisher, channel_id: str | None = None) -> dict:
    """One publish attempt through the existing publisher.

    A platform that is already live is never sent again. A QuotaBlocked stop
    leaves the item exactly as it was: no live url, no failure record, because a
    spent quota is not a fault of this video.
    """
    flags = platform_flags(item)
    if not any(flags.values()):
        return {"skipped": "every target platform is already live", "item": item}

    video = Path(item.get("video_path") or "")
    if not video.exists():
        raise FileNotFoundError(video)

    try:
        results = publisher.publish_video(
            video,
            item["yt_title"],
            item.get("description", ""),
            item.get("tags", []),
            platforms=flags,
            ig_caption=item.get("ig_caption"),
            fb_caption=item.get("fb_caption"),
            fb_title=item.get("fb_title"),
            thumbnail_path=(Path(item["thumbnail_path"])
                            if item.get("thumbnail_path") else None),
            thumb_offset_ms=item.get("thumb_offset_ms", 2500),
            pinned_comment=item.get("pinned_comment"),
            first_comment=item.get("first_comment"),
            channel_id=channel_id or item.get("channel"),
        )
    except Exception as exc:
        if exc.__class__.__name__ == "QuotaBlocked":
            return {"quota_blocked": True, "reason": str(exc), "item": item}
        raise

    if ledger is not None:
        ledger.merge_results(item, results or {})
        ledger.record_attempt(item, results or {}, flags,
                              getattr(publisher, "last_errors", None))
        ledger.finalize(item)
        return {"results": results or {}, "status": item.get("status"),
                "item": item}

    item["live_urls"] = {k: v for k, v in (results or {}).items() if v}
    return {"results": results or {}, "status": item.get("status"), "item": item}


def _latest(kind: str) -> Path | None:
    files = sorted(STATE_DIR.glob(f"{kind}_*.json"))
    return files[-1] if files else None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--week", help="ISO week, for example 2026-W51")
    parser.add_argument("--packages", help="packages file")
    parser.add_argument("--previews", help="preview file for the video fields")
    parser.add_argument("--check", action="store_true",
                        help="build the row and check its shape")
    parser.add_argument("--append", action="store_true",
                        help="add the row to --queue (dry run unless --apply)")
    parser.add_argument("--queue", help="queue file for --append")
    parser.add_argument("--store", help="approval store file")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)

    path = Path(args.packages) if args.packages else _latest("packages")
    if path is None or not path.exists():
        print("No packages file. Run growth_os.packaging first.")
        return 2
    doc = json.loads(path.read_text(encoding="utf-8"))
    previews = {}
    if args.previews:
        preview_doc = json.loads(Path(args.previews).read_text(encoding="utf-8"))
        previews = {r.get("channel"): r for r in preview_doc.get("previews") or []}

    store = approval.load(Path(args.store) if args.store else None)
    rows = []
    for package_doc in doc.get("packages") or []:
        channel = package_doc["channel"]
        row = build_row(package_doc, previews.get(channel))
        problems = schema_problems(row)
        rows.append({"channel": channel, "row": row, "problems": problems})
        print(f"{channel:14s} {row['id']:26s} {row['status']:16s} "
              f"{'ok' if not problems else '; '.join(problems)}")

    if args.append:
        if not args.queue:
            print("--append needs --queue PATH")
            return 2
        for entry in rows:
            item = store["items"].get(entry["row"]["id"])
            if item is None:
                print(f"  no approval item for {entry['row']['id']}; "
                      f"run the approval step first")
                continue
            try:
                result = append(item, Path(args.queue),
                                previews.get(entry["channel"]), apply=args.apply)
            except (ValueError, FileNotFoundError, QueueLocked) as exc:
                print(f"  {entry['row']['id']}: {exc}")
                continue
            print(f"  {entry['row']['id']} -> {args.queue}"
                  f"{' (written)' if result['applied'] else ' (dry run)'}")

    bad = sum(1 for entry in rows if entry["problems"])
    print(f"\n{len(rows)} row(s), {bad} with a schema problem")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
