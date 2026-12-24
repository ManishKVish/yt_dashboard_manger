#!/usr/bin/env python3
"""
publish_ledger.py — one shared truth for "did this video actually go live?"

Why this exists
---------------
Items were marked PUBLISHED after a single platform succeeded, and the autopilot
skips anything PUBLISHED, so videos that never reached YouTube became invisible
to automation. Observed 2026-12-07: 38 items across three channels marked
PUBLISHED with platforms missing.

Per item:
  live_urls        {platform: result}   what is actually live
  status           PUBLISHED only when every target platform has a result
  publish_failures {platform: {count, last_attempt, retry_after, reason}}

Targets
  normal videos             youtube, facebook, instagram, telegram
  is_image_only (POV PNGs)  facebook, telegram

Statuses
  SCHEDULED  nothing live yet (never attempted, or every platform failed)
  PARTIAL    some platforms live, others still missing -> retry ONLY the missing
  PUBLISHED  every target platform confirmed
  NEEDS_RENDER  waiting for a render, not publishable yet
  WONT_POST  closed by hand: the video file is gone, so its gaps can never close

A platform switched off in platform_targets.json is not attempted and is not a
status gap, but a failed upload there stays on record and becomes review_note, so
the item does not look clean.

Retrying only the missing platforms is what stops a retry from re-uploading an
already-live video to YouTube.

CLI
  python publish_ledger.py --report
  python publish_ledger.py --repair gta6_central              # dry run
  python publish_ledger.py --repair gta6_central --apply
  python publish_ledger.py --close-missing-file tinytunes            # dry run
  python publish_ledger.py --close-missing-file tinytunes --apply
  python publish_ledger.py --reopen tinytunes                       # dry run
  python publish_ledger.py --reopen tinytunes --video vid_x --apply
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CHANNELS_DIR = BASE_DIR / "channels"
CHANNELS = ("tinytunes", "sharper_daily", "gta6_central", "mansi_wanders")
TARGETS = ("youtube", "facebook", "instagram", "telegram")
# Only these three take a first comment. Telegram has no comment thread, so a
# record for it would be noise on the item.
COMMENT_PLATFORMS = ("youtube", "facebook", "instagram")
IMAGE_TARGETS = ("facebook", "telegram")

# A closed item is finished business: its video file is gone, so the missing
# platforms can never be filled. Without this status 24 tinytunes items stayed in
# the Sync tab forever and every batch retry ended in "File missing".
CLOSED_STATUS = "WONT_POST"
CLOSE_REASON = "video file missing"

# Per-channel platform selection. Four uploads per channel per day spread the work
# across accounts that never grew, and one dead account (an unlinked Instagram, an
# expired token) was enough to park a whole channel's queue. The config names the
# platforms each channel should use; anything left out is neither attempted nor
# counted as a gap. A failed upload on a platform that was switched off stays on
# record as review_note, so the item does not look clean. A missing config means
# all four platforms; a malformed one keeps
# the last list that loaded (warned once), so a half-saved file cannot re-enable an
# account the operator switched off or stop a channel from publishing.
CONFIG_FILE = BASE_DIR / "platform_targets.json"
_config_cache = {"mtime": None, "channels": {}, "default": list(TARGETS)}


class PublishLocked(RuntimeError):
    """Another publish run holds the shared lock."""


@contextmanager
def publish_lock(name: str = "publish_run", wait: float = 0.0,
                 stale_seconds: int = 1800):
    """One publish run at a time, across processes.

    daily_scheduler.py, three_channel_autopilot.py and the hub all call this
    before they pick a queue item. A second runner stops instead of uploading
    the same video twice. A lock older than 30 minutes is treated as left by a
    dead process, so a crash cannot block the scheduler for good.
    """
    lock_dir = BASE_DIR / "state" / "locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    lock = lock_dir / f"{name}.lock"
    deadline = time.time() + max(0.0, float(wait))
    handle = None
    while handle is None:
        try:
            handle = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                age = time.time() - lock.stat().st_mtime
            except OSError:
                age = 0
            if age > stale_seconds:
                try:
                    lock.unlink()
                except OSError:
                    pass
                continue
            if time.time() >= deadline:
                owner = ""
                try:
                    owner = lock.read_text(encoding="utf-8", errors="replace").strip()
                except OSError:
                    pass
                raise PublishLocked(
                    f"{lock.name} is held by another run ({owner or 'unknown'})")
            time.sleep(0.2)
    try:
        os.write(handle, f"pid={os.getpid()} at={_now()}".encode())
        os.close(handle)
        handle = None
        yield lock
    finally:
        if handle is not None:
            try:
                os.close(handle)
            except OSError:
                pass
        try:
            lock.unlink()
        except OSError:
            pass


def _load_config() -> dict:
    """Re-read platform_targets.json only when it changed on disk."""
    try:
        mtime = CONFIG_FILE.stat().st_mtime
    except OSError:
        return _config_cache
    if _config_cache["mtime"] == mtime:
        return _config_cache
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"  ⚠️  platform_targets.json unreadable ({e}) — keeping the last good platform list")
        # Warn once per file version instead of once per queue item.
        _config_cache["mtime"] = mtime
        return _config_cache
    channels = data.get("channels")
    _config_cache["channels"] = channels if isinstance(channels, dict) else {}
    _config_cache["default"] = data.get("default") or list(TARGETS)
    _config_cache["mtime"] = mtime
    return _config_cache


def channel_targets(ch: str) -> tuple:
    """Platforms this channel is meant to publish to, in canonical order."""
    config = _load_config()
    wanted = config["channels"].get(ch) if ch else None
    if wanted is None:
        wanted = config["default"]
    if isinstance(wanted, str):
        wanted = [wanted]
    if not isinstance(wanted, (list, tuple)):
        return TARGETS
    chosen = tuple(p for p in TARGETS if p in wanted)
    # An empty or all-typo list is a config error, not an instruction to post nowhere.
    return chosen or TARGETS

# A platform that keeps refusing one item (a dead token, an unlinked Instagram
# account) must not keep that item at the head of the queue forever: 16 videos
# were frozen behind two such items on 2026-12-08. Two failed attempts is enough
# evidence; the item then rests until its cool-off ends. A per-item retry happens
# once a week on its own, and `--release` clears the block immediately after the
# platform is fixed.
MAX_PLATFORM_FAILURES = 2
FAILURE_RETRY_HOURS = 168
# A short Meta fault (a 400 from the Reels processor, a 9007 "not ready", a
# timeout) is not the same as a dead token. On 2026-12-12 one such 400 parked a
# finished Reel for a week, and the same file uploaded fine two hours later. A
# transient fault now rests for minutes-to-hours and comes back on its own; a
# real fault (bad token, no permission) still rests for a week.
TRANSIENT_RETRY_HOURS = 3
TRANSIENT_MAX_TRIES = 5
_TRANSIENT_HINTS = (
    "http 400", "http 429", "http 500", "http 502", "http 503", "http 504",
    "processing failed", "not ready", "9007", "timed out", "timeout",
    "connection", "not encoded", "temporar", "try again",
)


def is_transient(reason) -> bool:
    """True when the reason looks like a Meta fault that a later try can clear."""
    low = str(reason or "").lower()
    return any(hint in low for hint in _TRANSIENT_HINTS)


def cool_off_hours(reason, count: int = 0) -> int:
    """How long to rest a platform after this failure.

    A transient fault keeps trying on a short cool-off, up to
    TRANSIENT_MAX_TRIES failures; after that it is treated as a real fault, so a
    broken file cannot keep an item in the queue forever.
    """
    if is_transient(reason) and count <= TRANSIENT_MAX_TRIES:
        return TRANSIENT_RETRY_HOURS
    return FAILURE_RETRY_HOURS


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def targets_for(item: dict) -> tuple:
    targets = channel_targets(item.get("channel"))
    if not item.get("is_image_only"):
        return targets
    # Image-only items have one publish path (Facebook photo, plus Telegram). If the
    # channel does not use Facebook, keep that path instead of making the item
    # unpostable and retrying it forever.
    image = tuple(p for p in IMAGE_TARGETS if p in targets)
    return image or IMAGE_TARGETS


def _urls(item: dict) -> dict:
    urls = item.get("live_urls")
    return dict(urls) if isinstance(urls, dict) else {}


def missing_platforms(item: dict) -> list:
    urls = _urls(item)
    return [p for p in targets_for(item) if not urls.get(p)]


def platform_flags(item: dict) -> dict:
    """The `platforms=` dict publish_video() expects: True only where missing."""
    missing = set(missing_platforms(item))
    return {p: p in missing for p in TARGETS}


def _failures(item: dict) -> dict:
    fails = item.get("publish_failures")
    return fails if isinstance(fails, dict) else {}


MAX_REASON_CHARS = 160


def _short_reason(text) -> str:
    """One short line from an API error, so the note stays readable."""
    text = " ".join(str(text or "").split())
    if len(text) <= MAX_REASON_CHARS:
        return text
    return text[:MAX_REASON_CHARS - 1].rstrip() + "…"


def orphaned_failures(item: dict) -> dict:
    """Failure records for platforms this channel no longer publishes to.

    These records are kept on purpose. Switching an account off does not undo the
    failed upload: an item that never reached Instagram and then has Instagram
    disabled must not look clean. review_note() reports each record; only
    --release clears it.
    """
    targets = set(targets_for(item))
    return {p: r for p, r in _failures(item).items() if p not in targets}


def review_note(item: dict) -> str:
    """One short line: which dropped platform failed, how often, and why."""
    orphans = orphaned_failures(item)
    if not orphans:
        return ""
    parts = []
    for platform in TARGETS:
        record = orphans.get(platform)
        if not isinstance(record, dict):
            continue
        count = int(record.get("count") or 0)
        when = str(record.get("last_attempt") or "")[:10]
        text = f"{platform} failed {count}x" + (f" on {when}" if when else "")
        reason = record.get("reason")
        if reason:
            text += f": {reason}"
        parts.append(text)
    if not parts:
        return ""
    ch = item.get("channel") or "CHANNEL"
    return "; ".join(parts) + f". Switched off for this channel — post by hand or run --release {ch}."


def _parse_ts(value):
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def blocked_platforms(item: dict, now: datetime = None) -> list:
    """Missing platforms that already failed MAX_PLATFORM_FAILURES times and are
    still inside their cool-off window.

    An item is only skipped when every one of its gaps is blocked, so an item that
    still has useful work left (say a missing YouTube upload) keeps its turn.
    A missing `retry_after` on a record is a config fault, not a parked platform:
    parking it forever hid items from every retry.
    """
    now = now or datetime.now(timezone.utc)
    blocked = []
    for platform in missing_platforms(item):
        record = _failures(item).get(platform)
        if not isinstance(record, dict):
            continue
        if int(record.get("count") or 0) < MAX_PLATFORM_FAILURES:
            continue
        retry_at = _parse_ts(record.get("retry_after"))
        if retry_at is None:
            # Old record from before cool-offs: date it from the last attempt.
            retry_at = _parse_ts(record.get("last_attempt"))
        # A record written before the transient rule rested a short Meta fault for
        # a week. Read that record under the new rule from its last attempt, so old
        # parks clear without a data edit.
        if "cool_off_hours" not in record and is_transient(record.get("reason")):
            started = _parse_ts(record.get("last_attempt"))
            if started:
                short = started + timedelta(hours=TRANSIENT_RETRY_HOURS)
                retry_at = short if retry_at is None else min(retry_at, short)
        if retry_at is None or retry_at > now:
            blocked.append(platform)
    return blocked


def record_attempt(item: dict, results: dict, platforms: dict = None,
                   errors: dict = None) -> dict:
    """Count consecutive failures per platform for the platforms this attempt tried.

    A success clears that platform's record, so a transient error costs one extra
    attempt instead of blocking the item. After MAX_PLATFORM_FAILURES the platform
    is parked until `retry_after`, which is what lets get_next_scheduled() move on.
    `errors` is {platform: message} from the publisher, kept as `reason` so the
    review note can say why the upload failed.
    """
    # An omitted flags dict means "whatever this item still needs", never "everything":
    # counting youtube/instagram as failed for an image-only item would park it for
    # platforms its publish path never touches.
    flags = platforms if platforms is not None else platform_flags(item)
    tried = [p for p in TARGETS if flags.get(p)]
    # Keep every existing record, including one for a platform the channel has
    # since switched off. finalize() reports those as review_note, and only
    # `--release` clears them, so a failed upload cannot vanish from the item.
    fails = dict(_failures(item))
    reasons = errors if isinstance(errors, dict) else {}
    now = datetime.now(timezone.utc)
    for platform in tried:
        if (results or {}).get(platform):
            fails.pop(platform, None)
            continue
        previous = fails.get(platform) if isinstance(fails.get(platform), dict) else {}
        count = int(previous.get("count") or 0) + 1
        entry = {"count": count, "last_attempt": _now()}
        reason = _short_reason(reasons.get(platform))
        if reason:
            entry["reason"] = reason
        transient = is_transient(reason)
        if transient:
            entry["transient"] = True
        if count >= MAX_PLATFORM_FAILURES:
            hours = cool_off_hours(reason, count)
            entry["retry_after"] = (now + timedelta(hours=hours)).isoformat().replace("+00:00", "Z")
            entry["cool_off_hours"] = hours
        fails[platform] = entry
        # Dead letter: a platform that was already parked and fails again after its
        # cool-off is unlikely to recover on its own — flag it for human review
        # instead of looping forever. A transient fault is not that: it waits for
        # its next short retry instead of asking for a human.
        if previous.get("retry_after") and count > MAX_PLATFORM_FAILURES and not transient:
            item["dead_letter"] = True
    if fails:
        item["publish_failures"] = fails
    else:
        item.pop("publish_failures", None)
    if item.get("dead_letter"):
        print(f"  🛑  [{item.get('id','?')}] dead-lettered — needs human review (use --release to retry)")
    return item


def last_failure(item: dict, platform: str) -> dict:
    record = _failures(item).get(platform)
    return record if isinstance(record, dict) else {}


def merge_results(item: dict, results: dict) -> dict:
    """Merge one attempt into the item. A None never overwrites a real result,
    because some publish paths return every key and others only the one they hit.
    """
    urls = _urls(item)
    for platform in TARGETS:
        result = (results or {}).get(platform)
        if result:
            urls[platform] = result
    item["live_urls"] = urls
    return item


def merge_first_comments(item: dict, state: dict) -> dict:
    """Keep the record of every first comment that is live on this item.

    The record is what stops a retry or a PARTIAL re-publish from posting the
    same comment again. It also holds the upload id the comment sits on, so a
    re-upload (a new id) still gets a comment of its own.
    """
    recorded = item.get("first_comment")
    recorded = dict(recorded) if isinstance(recorded, dict) else {}
    for platform, rec in (state or {}).items():
        if (platform in COMMENT_PLATFORMS and isinstance(rec, dict)
                and rec.get("post_id")):
            recorded[platform] = rec
    if recorded:
        item["first_comment"] = recorded
    return item


def video_file(item: dict):
    """Path of the item's source video, or None when the record names no file."""
    raw = item.get("video_path") or item.get("video_file")
    if not raw:
        return None
    path = Path(str(raw))
    if path.is_absolute():
        return path
    # Older records store only the file name; every generator writes to output/.
    return BASE_DIR / "output" / path


def is_closed(item: dict) -> bool:
    return item.get("status") == CLOSED_STATUS


def close_if_file_missing(item: dict) -> bool:
    """Close an item whose gaps cannot close because the video file is gone.

    Only items that still have a gap qualify: a finished item has nothing to
    close. live_urls and publish_failures are kept and a short reason is added, so
    the queue still tells the truth about what never went live.
    """
    if is_closed(item) or not missing_platforms(item):
        return False
    path = video_file(item)
    if path is None or path.exists():
        return False
    item["status"] = CLOSED_STATUS
    item["platform_gaps"] = missing_platforms(item)
    item["closed_reason"] = CLOSE_REASON
    item["closed_at"] = _now()
    return True


def reopen_if_file_present(item: dict) -> tuple:
    """Open a closed item again after its video file came back.

    Returns (changed, reason). The file check is the whole point: reopening an
    item whose file is still gone would put it back in the Sync tab, and every
    retry would end in "File missing" again.

    live_urls and publish_failures are left alone. The gaps are still real, so
    the item returns to PARTIAL (something is live) or SCHEDULED (nothing is),
    and a platform that is still parked needs `--release`.
    """
    if not is_closed(item):
        return False, f"not closed (status {item.get('status') or 'none'})"
    path = video_file(item)
    if path is None:
        return False, "no video file recorded"
    if not path.exists():
        return False, f"file still missing: {path}"
    for key in ("closed_reason", "closed_at", "platform_gaps"):
        item.pop(key, None)
    # finalize() keeps WONT_POST by design, so clear the marker before deriving
    # the real status from live_urls.
    item["status"] = "PARTIAL" if any(_urls(item).values()) else "SCHEDULED"
    finalize(item)
    return True, f"reopened as {item['status']}"


def finalize(item: dict) -> str:
    """Derive status from what is live. Returns the new status.

    It writes no note and prints nothing: review_note() derives that text from the
    failure records, so every caller (run log, report, hub) shows the same thing.
    """
    # Both are operator decisions, not a publish result: recomputing them from
    # live_urls would reopen a closed item on every repair.
    if item.get("status") in ("NEEDS_RENDER", CLOSED_STATUS):
        return item["status"]
    gaps = missing_platforms(item)
    item["platform_gaps"] = gaps
    if not gaps:
        item["status"] = "PUBLISHED"
        # A finished item carries no dead-letter flag. A failure on a platform this
        # channel switched off stays in publish_failures and shows through
        # review_note(), so the flag has nothing left to say.
        item.pop("dead_letter", None)
    elif any(_urls(item).values()):
        item["status"] = "PARTIAL"
    else:
        item["status"] = "SCHEDULED"
    return item["status"]


def dedupe_queue(queue: list) -> tuple:
    """Collapse duplicate ids, keeping the record with the most live URLs.

    Observed shape: `gta6_gta6_florida_man_faaa` twice, the second copy carrying
    the first one's Facebook and Telegram ids because the old mark_published had
    no `break`. Returns (queue, dropped).
    """
    kept: dict[str, dict] = {}
    order: list[str] = []
    dropped: list[dict] = []

    for item in queue:
        vid = item.get("id") or ""
        if not vid:
            dropped.append({"id": "", "kept_id": None, "urls_merged": [], "reason": "no id"})
            continue
        if vid not in kept:
            kept[vid] = dict(item)
            kept[vid]["live_urls"] = _urls(item)
            order.append(vid)
            continue

        keeper_urls = kept[vid]["live_urls"]
        merged = []
        for platform, value in _urls(item).items():
            if value and not keeper_urls.get(platform):
                keeper_urls[platform] = value
                merged.append(platform)
        dropped.append({"id": vid, "kept_id": vid, "urls_merged": merged, "reason": "duplicate id"})

    return [kept[v] for v in order], dropped


def load_queue(ch: str) -> list:
    path = CHANNELS_DIR / ch / "queue_database.json"
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_queue(ch: str, queue: list) -> None:
    path = CHANNELS_DIR / ch / "queue_database.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(queue, indent=2, ensure_ascii=False)
    # The growth_os writer takes this same lock (B32), so a row append and a
    # ledger save cannot overwrite each other. The import stays local because
    # growth_os.adapter imports this module.
    try:
        from growth_os.adapter import queue_lock, QueueLocked
    except Exception:
        path.write_text(payload, encoding="utf-8")
        return
    try:
        with queue_lock(path):
            path.write_text(payload, encoding="utf-8")
    except QueueLocked as exc:
        # A slow writer must never stop a publish. Say so, then save.
        print(f"  ! queue lock not taken ({exc}); saving anyway")
        path.write_text(payload, encoding="utf-8")


def channel_summary(ch: str) -> dict:
    queue = load_queue(ch)
    published = [it for it in queue if it.get("status") == "PUBLISHED"]
    partial = [it for it in queue if it.get("status") == "PARTIAL"]
    # Derived, not read from the item: an item that was finalised before a
    # platform was switched off still shows its kept failure record.
    review = {}
    for it in queue:
        note = review_note(it)
        if note:
            review[it.get("id")] = note
    return {
        "channel": ch,
        "total": len(queue),
        "scheduled": len([it for it in queue if it.get("status") == "SCHEDULED"]),
        "partial": len(partial),
        "published": len(published),
        "closed": len([it for it in queue if is_closed(it)]),
        "published_with_gaps": {
            it.get("id"): gaps
            for it in published + partial
            if (gaps := missing_platforms(it))
        },
        "needs_review": review,
    }


def _cmd_report() -> int:
    bad = 0
    review = 0
    for ch in CHANNELS:
        if not (CHANNELS_DIR / ch).exists():
            continue
        s = channel_summary(ch)
        closed = f" closed={s['closed']:3d}" if s["closed"] else ""
        print(f"{ch:16s} total={s['total']:3d} scheduled={s['scheduled']:3d} "
              f"partial={s['partial']:3d} published={s['published']:3d}{closed}")
        by_id = {it.get("id"): it for it in load_queue(ch)}
        for vid, gaps in s["published_with_gaps"].items():
            item = by_id.get(vid) or {}
            parked = blocked_platforms(item) if item else []
            note = f"  [PARKED: {','.join(parked)}]" if parked else ""
            print(f"    missing {','.join(gaps):40s} {vid}{note}")
            bad += 1
        for vid, note in s["needs_review"].items():
            print(f"    needs review{'':31s} {vid}")
            print(f"      {note}")
            review += 1
    print(f"\n{bad} live item(s) missing at least one platform.")
    if review:
        print(f"{review} item(s) have a failed upload on a platform this channel "
              f"switched off; the record is kept until `--release CHANNEL`.")
    print(f"Parked = failed {MAX_PLATFORM_FAILURES}x and cooling off; "
          f"`--release CHANNEL` clears it after the platform is fixed.")
    return 0


def _cmd_release(ch: str, video_id: str = None) -> int:
    """Clear the failure records that make get_next_scheduled() skip an item."""
    queue = load_queue(ch)
    if not queue:
        print(f"{ch}: queue empty or missing")
        return 0
    released = []
    for item in queue:
        if video_id and item.get("id") != video_id:
            continue
        fails = _failures(item)
        if not fails:
            continue
        released.append((item.get("id"), {p: (r or {}).get("count") for p, r in fails.items()}))
        item.pop("publish_failures", None)
        item.pop("dead_letter", None)
        # Same rule as every other write: clearing the last record can leave an
        # item PARTIAL with nothing missing, so re-derive status and gaps here.
        finalize(item)

    if not released:
        print(f"{ch}: nothing parked")
        return 0
    save_queue(ch, queue)
    for vid, counts in released:
        item = next(it for it in queue if it.get("id") == vid)
        gaps = item.get("platform_gaps") or []
        print(f"  released {vid} {counts} -> {item.get('status')}"
              f" (still missing: {', '.join(gaps) or 'none'})")
    print(f"{ch}: {len(released)} item(s) cleared; only platforms still missing are retried.")
    return 0


def _cmd_close_missing(ch: str, apply: bool) -> int:
    """Close items whose video file is gone, so they stop showing as gaps."""
    queue = load_queue(ch)
    if not queue:
        print(f"{ch}: queue empty or missing")
        return 0

    closed = []
    for item in queue:
        if close_if_file_missing(item):
            closed.append((item.get("id"), item.get("platform_gaps"), str(video_file(item))))
    # SCHEDULED items are the slot's own work, not Sync tab gaps.
    still_open = [it for it in queue
                  if it.get("status") in ("PUBLISHED", "PARTIAL") and missing_platforms(it)]

    for vid, gaps, path in closed:
        print(f"  closed {vid}: {', '.join(gaps)} (file gone: {path})")
    print(f"{ch}: {len(closed)} item(s) with a missing video file")
    if still_open:
        print(f"{len(still_open)} item(s) still miss a platform and the file is present "
              f"-> retry them from the Sync tab")
    if not closed:
        return 0
    if not apply:
        print("\nDRY RUN. Re-run with --apply to write.")
        return 0
    save_queue(ch, queue)
    print(f"\nWritten: {CHANNELS_DIR / ch / 'queue_database.json'}")
    return 0


def _cmd_reopen(ch: str, video_id: str = None, apply: bool = False) -> int:
    """Reopen closed items whose video file is back, so they can post again."""
    queue = load_queue(ch)
    if not queue:
        print(f"{ch}: queue empty or missing")
        return 0
    selected = [it for it in queue if not video_id or it.get("id") == video_id]
    if video_id and not selected:
        print(f"{ch}: no item with id {video_id}")
        return 0
    closed = [it for it in selected if is_closed(it)]
    if not closed:
        print(f"{ch}: no closed item — nothing to reopen")
        return 0

    reopened, kept = [], []
    for item in closed:
        changed, why = reopen_if_file_present(item)
        if changed:
            reopened.append(item)
        else:
            kept.append((item.get("id"), why))

    for item in reopened:
        gaps = missing_platforms(item)
        parked = blocked_platforms(item)
        note = f"  [PARKED: {','.join(parked)} — run --release {ch}]" if parked else ""
        print(f"  reopened {item.get('id')}: WONT_POST -> {item.get('status')} "
              f"(still missing: {','.join(gaps) or 'none'}){note}")
    for vid, why in kept:
        print(f"  kept closed {vid}: {why}")
    print(f"{ch}: {len(reopened)} of {len(closed)} closed item(s) have their video file back")

    if not reopened:
        return 0
    if not apply:
        print("\nDRY RUN. Re-run with --apply to write.")
        return 0
    save_queue(ch, queue)
    print(f"\nWritten: {CHANNELS_DIR / ch / 'queue_database.json'}")
    return 0


def _cmd_repair(ch: str, apply: bool) -> int:
    queue = load_queue(ch)
    if not queue:
        print(f"{ch}: queue empty or missing")
        return 0

    deduped, dropped = dedupe_queue(queue)
    changed = []
    for item in deduped:
        before = item.get("status")
        after = finalize(item)
        if before != after:
            changed.append((item.get("id"), before, after, item.get("platform_gaps")))

    print(f"{ch}: {len(queue)} -> {len(deduped)} items")
    for d in dropped:
        print(f"  dropped duplicate {d['id']} (merged {d['urls_merged'] or 'nothing'})")
    for vid, before, after, gaps in changed:
        print(f"  {vid}: {before} -> {after}  missing {','.join(gaps or []) or 'none'}")

    if not apply:
        print("\nDRY RUN. Re-run with --apply to write.")
        return 0

    save_queue(ch, deduped)
    print(f"\nWritten: {CHANNELS_DIR / ch / 'queue_database.json'}")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    ap = argparse.ArgumentParser(description="Per-platform publish ledger")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--repair", metavar="CHANNEL")
    ap.add_argument("--apply", action="store_true", help="Write (default: dry run)")
    ap.add_argument("--release", metavar="CHANNEL",
                    help="Clear parked failure counters so the item is retried again")
    ap.add_argument("--video", metavar="VIDEO_ID", help="Limit --release/--reopen to one item")
    ap.add_argument("--close-missing-file", metavar="CHANNEL",
                    help="Mark items whose video file is gone as WONT_POST")
    ap.add_argument("--reopen", metavar="CHANNEL",
                    help="Return a WONT_POST item to PARTIAL/SCHEDULED when its video file is back")
    args = ap.parse_args()

    if args.reopen:
        raise SystemExit(_cmd_reopen(args.reopen, args.video, args.apply))
    if args.close_missing_file:
        raise SystemExit(_cmd_close_missing(args.close_missing_file, args.apply))
    if args.release:
        raise SystemExit(_cmd_release(args.release, args.video))
    if args.repair:
        raise SystemExit(_cmd_repair(args.repair, args.apply))
    raise SystemExit(_cmd_report())
