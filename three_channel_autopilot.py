"""
three_channel_autopilot.py
==========================
Slot-based autopilot: 5 uploads a day in three slots.
Channels:  tinytunes  |  sharper_daily  |  gta6_central  |  mansi_wanders

Slots (local time). All slots run after the YouTube quota reset at
13:30 IST (midnight Pacific time):
  14:00  sharper_daily, tinytunes      (2 uploads)
  17:00  sharper_daily, mansi_wanders  (2 uploads)
  20:00  gta6_central                  (1 upload)

Usage:
  python three_channel_autopilot.py --now          # run the current slot now
  python three_channel_autopilot.py --now --force  # run it again even if done today
  python three_channel_autopilot.py --generate     # pre-generate next 20 for each channel
  python three_channel_autopilot.py                # start the scheduler

The script is intentionally simple:
  - Each slot posts one item per channel in its list
  - Reads the queue_database.json for each channel and picks the first SCHEDULED item
  - Posts it via the existing KidsShortsPipeline, then records it through the ledger
  - A finished slot is stored under state["slots"]["YYYY-MM-DDTHH:MM"]
  - After the last slot of the day, a queue below 5 items generates 3 more
"""

import os
import sys
import json
import time
import datetime
import argparse
import subprocess
import uuid
import shutil
from pathlib import Path

# When stdout/stderr are redirected (a pipe, a log file), Windows Python falls back
# to cp1252 and the emoji prints below crash the whole run with UnicodeEncodeError.
# Force UTF-8 so this script survives being launched from the dashboard/any redirect.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

# .env holds the timeout overrides below; a real environment variable still wins.
try:
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / ".env")
except Exception:
    pass

from publish_ledger import (  # noqa: E402  (path must be set up first)
    MAX_PLATFORM_FAILURES,
    PublishLocked,
    blocked_platforms,
    channel_targets,
    dedupe_queue,
    finalize,
    last_failure,
    merge_first_comments,
    merge_results,
    missing_platforms,
    platform_flags,
    publish_lock,
    record_attempt,
    review_note,
)
from preflight import meta_readiness  # noqa: E402
import youtube_quota  # noqa: E402

CHANNELS = ["tinytunes", "sharper_daily", "gta6_central", "mansi_wanders"]
CHANNELS_DIR = BASE_DIR / "channels"
STATE_FILE   = BASE_DIR / "autopilot_state.json"

# ─────────────────────────── STATE ───────────────────────────

def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"runs": [], "last_run_date": None}

def save_state(state: dict):
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")

# ─────────────────────────── ERROR BUDGET ───────────────────────────
# Per-channel consecutive failure tracking. Three failed runs in a row pauses
# the channel and sends a Telegram alert; --resume CHANNEL clears the pause.
ERROR_BUDGET_FILE = BASE_DIR / "channel_error_budget.json"
ERROR_BUDGET_THRESHOLD = 3

def _load_error_budget() -> dict:
    if ERROR_BUDGET_FILE.exists():
        try:
            return json.loads(ERROR_BUDGET_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}

def _save_error_budget(state: dict):
    ERROR_BUDGET_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")

def is_channel_paused(ch: str) -> bool:
    return bool((_load_error_budget().get(ch) or {}).get("paused"))

def record_channel_result(ch: str, had_errors: bool) -> tuple:
    """Update consecutive-failure count. Returns (paused_now, consecutive)."""
    state = _load_error_budget()
    entry = state.setdefault(ch, {"consecutive_failures": 0, "paused": False})
    if had_errors:
        entry["consecutive_failures"] = int(entry.get("consecutive_failures") or 0) + 1
    else:
        entry["consecutive_failures"] = 0
    newly_paused = False
    if entry["consecutive_failures"] >= ERROR_BUDGET_THRESHOLD and not entry.get("paused"):
        entry["paused"] = True
        newly_paused = True
    _save_error_budget(state)
    return newly_paused, entry["consecutive_failures"]

def resume_channel(ch: str):
    state = _load_error_budget()
    if ch in state:
        state[ch]["paused"] = False
        state[ch]["consecutive_failures"] = 0
        _save_error_budget(state)
    print(f"  ✅  {ch} resumed (error budget reset).")

def _send_telegram_alert(text: str):
    """Best-effort Telegram message using root .env credentials."""
    try:
        from dotenv import load_dotenv
        load_dotenv(BASE_DIR / ".env")
    except Exception:
        pass
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip().strip('"').strip("'")
    chat = os.getenv("TELEGRAM_CHAT_ID", "").strip().strip('"').strip("'")
    if not token or not chat:
        return
    try:
        import requests as _r
        _r.post(f"https://api.telegram.org/bot{token}/sendMessage",
                data={"chat_id": chat, "text": text, "parse_mode": "HTML"}, timeout=10)
    except Exception:
        pass

# ─────────────────────────── QUEUE ───────────────────────────

def get_queue_path(ch: str) -> Path:
    return CHANNELS_DIR / ch / "queue_database.json"

def load_queue(ch: str) -> list:
    q = get_queue_path(ch)
    if q.exists():
        try:
            queue = json.loads(q.read_text(encoding="utf-8"))
        except Exception:
            return []
        queue, dropped = dedupe_queue(queue)
        if dropped:
            print(f"  ⚠️  [{ch}] collapsed {len(dropped)} duplicate queue id(s): "
                  f"{', '.join(d.get('id') or '?' for d in dropped)}")
            # Write the channel file only. save_queue() also mirrors into the legacy
            # root queue_database.json, and a read should not repoint that copy.
            try:
                q.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")
            except Exception as e:
                print(f"  ⚠️  [{ch}] could not rewrite deduped queue: {e}")
        return queue
    return []

def save_queue(ch: str, queue: list):
    q = get_queue_path(ch)
    q.parent.mkdir(parents=True, exist_ok=True)
    # Keep one backup so a bad write never loses the whole queue.
    if q.exists():
        try:
            shutil.copy2(q, q.with_suffix(".json.bak"))
        except Exception:
            pass
    q.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")
    # Sync root fallback
    root_q = BASE_DIR / "queue_database.json"
    root_q.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")

def count_scheduled(ch: str) -> int:
    return sum(1 for it in load_queue(ch) if it.get("status") == "SCHEDULED")

def _is_unuploaded(item: dict) -> bool:
    """True when this item still needs work.

    PUBLISHED stays terminal so legacy items keep their old meaning. Otherwise the
    publish ledger decides: an item is finished only when every target platform has
    a result, which is what keeps a PARTIAL item coming back until its gaps close.
    """
    if item.get("status") == "PUBLISHED":
        return False
    return bool(missing_platforms(item))

def get_next_scheduled(ch: str):
    queue = load_queue(ch)
    now_str = datetime.datetime.now().strftime("%Y-%m-%dT%H:%M")
    parked = []
    for item in sorted(queue, key=lambda x: (x.get("order", 9999), x.get("generated_at", ""))):
        if item.get("dead_letter"):
            continue
        if item.get("status") in ("SCHEDULED", "PARTIAL") and _is_unuploaded(item):
            sched = (item.get("scheduled_at") or "").strip()
            if sched and sched[:16] > now_str:
                continue
            # Skip only when every remaining gap is a platform that already failed
            # repeatedly, so a dead Instagram token cannot pin this item at the head
            # of the queue and starve the videos behind it.
            gaps = missing_platforms(item)
            blocked = blocked_platforms(item)
            if gaps and set(blocked) == set(gaps):
                parked.append((item.get("id", "?"), blocked, last_failure(item, blocked[0])))
                continue
            return item
    for vid, gaps, rec in parked:
        print(f"  ⏭️  [{ch}] parking {vid}: {', '.join(gaps)} failed "
              f"{rec.get('count', MAX_PLATFORM_FAILURES)}x — next try after {rec.get('retry_after', 'unknown')}")
    return None

def mark_published(ch: str, video_id: str, results: dict, platforms: dict = None,
                   errors: dict = None, comment_state: dict = None):
    """Merge one publish attempt through the ledger.

    Deliberately not an unconditional `status = PUBLISHED`: the old version also had
    no `break`, so a duplicated id received the same live_urls twice — which is how
    the gta6_florida_man duplicate ended up carrying another record's video ids.

    `platforms` is the same flags dict handed to publish_video(), so the failure
    counters only move for platforms this attempt actually tried.

    `comment_state` is what the first-comment step posted in this attempt. It is
    written to the item here, because this is the one place that saves the queue,
    and a second write would race with it.
    """
    queue = load_queue(ch)
    touched = 0
    for item in queue:
        if item.get("id") != video_id:
            continue
        merge_results(item, results)
        if comment_state:
            merge_first_comments(item, comment_state)
        record_attempt(item, results, platforms, errors)
        status = finalize(item)
        touched += 1
        if status != "PUBLISHED":
            gaps = item.get("platform_gaps") or []
            counts = ", ".join(f"{p} x{last_failure(item, p).get('count', 0)}" for p in gaps)
            print(f"  ⚠️  [{ch}] {video_id} -> {status}; still missing "
                  f"{', '.join(gaps)}" + (f" (attempts: {counts})" if counts else ""))
            parked = blocked_platforms(item)
            if parked:
                print(f"  ⏸️  [{ch}] {video_id} parked for {', '.join(parked)} — "
                      f"the queue moves to the next item; retry after "
                      f"{last_failure(item, parked[0]).get('retry_after')}")
        else:
            # Live everywhere this channel wants, but a switched-off platform still
            # holds the failure record. Say so in the run log.
            note = review_note(item)
            if note:
                print(f"  📝  [{ch}] {video_id} needs review — {note}")
    if not touched:
        print(f"  ⚠️  [{ch}] mark_published: no queue item with id {video_id}")
    save_queue(ch, queue)

# ─────────────────────────── PIPELINE ───────────────────────────

def get_pipeline(ch: str):
    from pipeline_engine import KidsShortsPipeline
    ch_dir = CHANNELS_DIR / ch
    env_file   = ch_dir / ".env"   if (ch_dir / ".env").exists()   else BASE_DIR / ".env"
    token_file = ch_dir / "token.json" if (ch_dir / "token.json").exists() else BASE_DIR / "token.json"
    return KidsShortsPipeline(env_file=env_file, token_file=token_file)

# ─────────────────────────── GENERATION ───────────────────────────

def inject_sharper_daily_car_puzzles():
    """Inject the 20 car puzzle videos from batch_car_01 into sharper_daily queue."""
    batch_dir = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\motion_puzzles\batch_car_01")
    manifest_file = batch_dir / "batch_car_01_manifest.json"
    if not manifest_file.exists():
        print("  ⚠️  batch_car_01_manifest.json not found — run generate_car_batch_01.py first")
        return 0

    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    queue = load_queue("sharper_daily")
    existing_ids = {it.get("id") for it in queue}
    added = 0

    for entry in manifest:
        vid_id = f"car_batch01_{entry['index']:02d}"
        if vid_id in existing_ids:
            continue

        file_path = Path(entry["file"])
        # Prefer a 2.5D re-render when one exists. Never inject a flat 2D F1
        # item again: the flat top-down look was the B53 complaint.
        if "_f1_" in file_path.name:
            variants = sorted(batch_dir.glob(f"car_{entry['index']:02d}_f1_*_25d.mp4"))
            if variants:
                file_path = variants[0]
            else:
                print(f"  ↷  Skip flat 2D F1 item {vid_id}: no 2.5D file yet")
                continue
        if not file_path.exists():
            print(f"  ⚠️  Missing file: {file_path.name}")
            continue

        # POV PNGs need a 15s silent MP4 wrapper for IG Reels/YT — skip for now, post as FB Photo only
        is_png = file_path.suffix.lower() == ".png"

        item = {
            "id": vid_id,
            "slug": f"car_puzzle_{entry['index']:02d}",
            "channel": "sharper_daily",
            "title": entry.get("yt_title", f"Car Puzzle #{entry['index']:02d}"),
            "hook": "CAN YOU TRACK IT?",
            "yt_title": entry.get("yt_title", ""),
            "description": entry.get("yt_description", ""),
            "tags": entry.get("yt_tags", []),
            "ig_caption": entry.get("ig_caption", ""),
            "fb_caption": entry.get("fb_caption", ""),
            "pinned_comment": entry.get("pinned_comment_bait", ""),
            "answer": entry.get("answer", ""),
            "answer_at_6h": entry.get("answer_at_6h", ""),
            "video_file": file_path.name,
            "video_path": str(file_path),
            "thumbnail_path": "",
            "type": entry.get("type", "taxi_highway"),
            "is_image_only": is_png,
            "status": "SCHEDULED",
            "order": 100 + entry["index"],
            "generated_at": datetime.datetime.utcnow().isoformat() + "Z",
            "published_at": None,
            "live_urls": {}
        }
        queue.append(item)
        added += 1

    save_queue("sharper_daily", queue)
    print(f"  ✅ Injected {added} car puzzle videos into sharper_daily queue")
    return added

def generate_next_for_channel(ch: str, count: int = 3):
    """Trigger background batch generation for a channel."""
    print(f"\n  🎬 Generating next {count} items for [{ch}]...")
    try:
        from background_batch_producer import queue_batch_generation
        queue_batch_generation(ch, count=count)
        print(f"  ✅ Generation queued for [{ch}]")
    except Exception as e:
        print(f"  ⚠️  Could not queue generation for [{ch}]: {e}")

def apply_feedback_plan() -> dict:
    """Tag queued items with the next single-variable experiment.

    Format promotion follows the matrix rule: only when confidence is not
    'none'. Each tagged item records ONE variable to vary (cover hook OR title)
    so the next 7-day matrix can measure a real winner.
    """
    try:
        from growth_os import feedback
    except Exception as e:
        print(f"  ↷  Feedback plan skipped: {e}")
        return {}
    summary = {}
    for ch in CHANNELS:
        queue = load_queue(ch)
        changed = 0
        for item in sorted(queue, key=lambda x: (x.get("order", 9999), x.get("generated_at", ""))):
            if item.get("status") not in ("SCHEDULED", "PARTIAL"):
                continue
            if feedback.tag_item(item, ch):
                changed += 1
        if changed:
            save_queue(ch, queue)
        summary[ch] = changed
    return summary


def ensure_queues_have_content(min_buffer: int = 5):
    """Make sure each active channel has at least min_buffer SCHEDULED items.

    mansi_wanders is left alone unless the user supplies media or asks for
    generation. Each generator runs in its own background thread per channel,
    so a running batch for one channel never blocks another.
    """
    print("\n📦 Checking queue buffers...")
    for ch in ("tinytunes", "sharper_daily", "gta6_central"):
        n = count_scheduled(ch)
        print(f"  [{ch}] → {n} scheduled items")
        if ch == "sharper_daily":
            if n < min_buffer:
                inject_sharper_daily_car_puzzles()
        else:
            if n < min_buffer:
                generate_next_for_channel(ch, count=3)

# ─────────────────────────── SLOTS ───────────────────────────
# Five uploads a day in three slots. The state key is "<date>T<slot>": a slot
# runs once, a missed slot can still be run by hand the same day, and yesterday's
# record cannot block today.

# All three slots sit after 13:30 IST, when the shared YouTube quota resets
# (midnight Pacific). At most 2 uploads per slot and 5 a day stay under the
# 6-upload cap, so no channel starves on a used-up day.
SLOTS = (
    {"name": "14:00", "channels": ("sharper_daily", "tinytunes")},
    {"name": "17:00", "channels": ("sharper_daily", "mansi_wanders")},
    {"name": "20:00", "channels": ("gta6_central",)},
)

# Low runway: an active channel below this many SCHEDULED items gets topped up
# before a slot. mansi_wanders is skipped unless the user supplies media.
LOW_RUNWAY_MIN = 5
RUNWAY_CHANNELS = ("tinytunes", "sharper_daily", "gta6_central")

def slot_key(slot: dict, day: str = None) -> str:
    return f"{day or datetime.date.today().isoformat()}T{slot['name']}"

def current_slot(now: datetime.datetime = None) -> dict:
    """The last slot whose time has passed. Before 14:00 that is the 14:00 slot."""
    hhmm = (now or datetime.datetime.now()).strftime("%H:%M")
    chosen = SLOTS[0]
    for s in SLOTS:
        if s["name"] <= hhmm:
            chosen = s
    return chosen

def next_slot_line(now: datetime.datetime = None) -> str:
    hhmm = (now or datetime.datetime.now()).strftime("%H:%M")
    for s in SLOTS:
        if s["name"] > hhmm:
            return f"today at {s['name']}"
    return "tomorrow at 14:00"

def counts_as_failed_run(attempted: bool, went_live: bool) -> bool:
    """The error budget counts a run as failed only when nothing went live."""
    return bool(attempted) and not went_live

# ─────────────────────────── REACH REFRESH ───────────────────────────
# Thumbnail impressions and CTR come from the bulk reach report. One attempt a day,
# in its own process, so a disabled API, a missing report or a bad file can only
# print a line: it never changes the slot result, the error budget or the ledger.
# Runs after the slot, so a slow refresh cannot delay an upload.

# Both scripts handle all four channels in one run, so these limits are per whole
# script. yt_reach.py downloads only report files it has not read yet, so a normal
# day is one or two small files per channel. The first run reads the whole window
# (up to 28 files per channel) and is the slow one; raise the limit in .env if
# that run ever needs more.

def _env_timeout(name: str, default: int) -> int:
    """Seconds from the environment, or the default when it is absent or unusable."""
    try:
        val = int(os.getenv(name, "").strip())
    except ValueError:
        return default
    return val if val > 0 else default

def _run_step(script: str, timeout: int, *extra: str) -> tuple:
    """Run one helper script in its own process. Never raises."""
    try:
        proc = subprocess.run(
            [sys.executable, str(BASE_DIR / script), *extra],
            cwd=str(BASE_DIR), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
        )
        lines = [ln for ln in (proc.stdout or "").splitlines() if ln.strip()]
        if not lines:      # a crash writes its reason to stderr, not stdout
            lines = [ln for ln in (proc.stderr or "").splitlines() if ln.strip()]
        last = lines[-1] if lines else f"exit {proc.returncode} with no output"
        return proc.returncode == 0, last[:150]
    except subprocess.TimeoutExpired:
        return False, f"timed out after {timeout}s"
    except Exception as e:
        return False, f"{type(e).__name__}: {str(e)[:120]}"


def _run_module(module: str, timeout: int, *extra: str) -> tuple:
    """Run one growth_os module in its own process. Never raises."""
    try:
        proc = subprocess.run(
            [sys.executable, "-m", module, *extra],
            cwd=str(BASE_DIR), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
        )
        lines = [ln for ln in (proc.stdout or "").splitlines() if ln.strip()]
        if not lines:
            lines = [ln for ln in (proc.stderr or "").splitlines() if ln.strip()]
        last = lines[-1] if lines else f"exit {proc.returncode} with no output"
        return proc.returncode == 0, last[:150]
    except subprocess.TimeoutExpired:
        return False, f"timed out after {timeout}s"
    except Exception as e:
        return False, f"{type(e).__name__}: {str(e)[:120]}"

def refresh_analytics_once_a_day() -> None:
    """Views, retention, impressions and CTR in one daily step.

    All three scripts use the same 28-day window, so every number in analytics.json
    describes the same period. Views run first: yt_analytics carries the reach and
    Meta sections forward, reach then writes fresh impressions, and meta_insights
    writes Instagram and Facebook saves, shares and follows last. That step only
    reads from Meta; it never posts.
    """
    state = load_state()
    today = datetime.date.today().isoformat()
    done = state.get("analytics_refresh") or {}
    if done.get("date") == today:
        print(f"  ↷  Analytics refresh already tried today: {done.get('line', '')}")
        return

    print("  📈  Analytics refresh: views and retention, then impressions and CTR...")
    views_ok, views_line = _run_step("yt_analytics.py",
                                     _env_timeout("YT_ANALYTICS_TIMEOUT", 300))
    reach_ok, reach_line = _run_step("yt_reach.py",
                                     _env_timeout("YT_REACH_TIMEOUT", 300))
    meta_ok, meta_line = _run_step("meta_insights.py",
                                   _env_timeout("META_INSIGHTS_TIMEOUT", 300))
    snap_ok, snap_line = _run_module("growth_os.analytics",
                                     _env_timeout("ANALYTICS_SNAPSHOT_TIMEOUT", 300),
                                     "--snapshot")
    perf_ok, perf_line = _run_module("growth_os.performance",
                                     _env_timeout("PERFORMANCE_TIMEOUT", 180))
    print(f"  {'✅' if views_ok else '↷ '}  Views: {views_line}")
    print(f"  {'✅' if reach_ok else '↷ '}  Reach: {reach_line}")
    print(f"  {'✅' if meta_ok else '↷ '}  Meta: {meta_line}")
    print(f"  {'✅' if snap_ok else '↷ '}  Analytics snapshot: {snap_line}")
    print(f"  {'✅' if perf_ok else '↷ '}  Performance matrix: {perf_line}")

    # Each part is already capped at 150 characters; the hub line wraps.
    line = (f"views {'updated' if views_ok else views_line}; "
            f"reach {'updated' if reach_ok else reach_line}; "
            f"meta {'updated' if meta_ok else meta_line}; "
            f"matrix {'updated' if (snap_ok and perf_ok) else perf_line}")
    state["analytics_refresh"] = {"date": today,
                                  "ok": views_ok and reach_ok and meta_ok,
                                  "line": line}
    save_state(state)
    print("      The run continues either way.")

def refresh_archive_once_a_day() -> None:
    """Rebuild records/ and read fresh YouTube numbers, once a day.

    `post_archive.py --fetch` rebuilds the archive from the queues, then reads
    YouTube statistics (about 1 quota unit per 50 videos). It runs in its own
    process, so a missing token or a bad file can only print a line.
    """
    state = load_state()
    today = datetime.date.today().isoformat()
    done = state.get("archive_refresh") or {}
    if done.get("date") == today:
        print(f"  ↷  Archive refresh already tried today: {done.get('line', '')}")
        return

    print("  🗂️  Archive refresh: rebuild records/ and read YouTube numbers...")
    ok, line = _run_step("post_archive.py",
                         _env_timeout("POST_ARCHIVE_TIMEOUT", 300), "--fetch")
    print(f"  {'✅' if ok else '↷ '}  Archive: {line}")
    state = load_state()          # the analytics step saved its own copy
    state["archive_refresh"] = {"date": today, "ok": ok, "line": line}
    save_state(state)
    print("      The run continues either way.")

# ─────────────────────────── DAILY POST ───────────────────────────

def run_daily_post(slot: dict = None, force: bool = False):
    """Post one item per channel in the slot, under the shared publish lock."""
    try:
        with publish_lock("publish_run", wait=0.0):
            return _run_daily_post_inner(slot=slot, force=force)
    except PublishLocked as e:
        print(f"⏸️  Another publish run is active ({e}). This run stops; nothing was uploaded.")
        return


def _run_daily_post_inner(slot: dict = None, force: bool = False):
    """Post one item per channel in the slot. Called once per slot."""
    state = load_state()
    today = datetime.date.today().isoformat()
    slot = slot or current_slot()
    key = slot_key(slot, today)
    channels = list(slot["channels"])

    print("\n" + "=" * 65)
    print(f"🤖  SLOT AUTOPILOT  —  {today}  slot {slot['name']}")
    print("=" * 65)
    for ch in channels:
        print(f"    {ch:18s} platforms: {', '.join(channel_targets(ch))}")

    done = (state.get("slots") or {}).get(key)
    if done and not force:
        print(f"⚠️  Slot {slot['name']} already ran today (posted {done.get('posted', 0)}, "
              f"errors {done.get('errors', 0)}) — skipping.")
        print("    Use --now --force to run it again.")
        return

    # Stop before the first upload when the Meta token cannot carry a run. Without
    # this, a dead token spends one attempt per channel and writes failure records
    # that look like content problems. The run is not marked as done, so pasting a
    # fresh token and running again is safe.
    # Sweep any stale temp cover copies left behind by previous Windows handle locks
    for _stale in (Path(__file__).resolve().parent / "output").rglob("*_3plat_cover.mp4"):
        try:
            _stale.unlink(missing_ok=True)
        except Exception:
            pass

    meta_ok, meta_line = meta_readiness()
    print(f"  {'✅' if meta_ok else '⛔'}  Preflight: {meta_line}")
    if not meta_ok:
        print("     Run stopped — nothing was uploaded and no failure was recorded. "
              "Paste a fresh token in the hub (Meta Token tab), then run again.")
        return

    # The four channels share one YouTube project: 5 uploads a day fit, a 6th is the
    # ceiling. Stop the slot before any upload when the units are gone.
    quota_ok, quota_line = youtube_quota.readiness()
    print(f"  {'✅' if quota_ok else '⛔'}  Preflight: {quota_line}")
    if not quota_ok:
        print("     Run stopped — no upload was attempted and no failure was recorded. "
              "Units reset at midnight Pacific time.")
        return

    # Low-runway check before any upload: top up an active channel so the slot
    # does not run empty. mansi_wanders is skipped on purpose.
    for ch in channels:
        if ch not in RUNWAY_CHANNELS:
            continue
        n_sched = count_scheduled(ch)
        if n_sched < LOW_RUNWAY_MIN:
            print(f"  ⚠️  Low runway: {ch} has {n_sched} SCHEDULED "
                  f"(minimum {LOW_RUNWAY_MIN}) — topping up")
            try:
                if ch == "sharper_daily":
                    inject_sharper_daily_car_puzzles()
                else:
                    generate_next_for_channel(ch, count=max(3, LOW_RUNWAY_MIN - n_sched))
            except Exception as e:
                print(f"     Top-up failed: {str(e)[:120]}")

    # Tag any item generated since the last slot before it can be posted.
    try:
        apply_feedback_plan()
    except Exception as e:
        print(f"  ↷  Feedback plan skipped: {str(e)[:120]}")

    run_log = {"date": today, "slot": slot["name"], "posted": [], "errors": []}
    paused_channels = []
    channel_results = {}
    attempts = {}
    quota_stopped = ""

    for ch in channels:
        print(f"\n{'─'*50}")
        print(f"📺  Channel: {ch.upper()}")

        if is_channel_paused(ch):
            print(f"  ⏸️  {ch} is paused (3+ consecutive failed runs). Use --resume {ch} to unpause.")
            paused_channels.append(ch)
            continue

        item = get_next_scheduled(ch)

        if not item:
            msg = f"No SCHEDULED items in [{ch}] queue"
            print(f"  ⚠️  {msg}")
            # An empty queue is not a publish failure — preflight already flags it,
            # and pausing the channel would hide the real cause.
            continue
            continue

        vid_path = Path(item.get("video_path", ""))
        if not vid_path.exists():
            msg = f"File missing: {vid_path.name}"
            print(f"  ⚠️  {msg}")
            run_log["errors"].append({"channel": ch, "error": msg})
            channel_results[ch] = False
            continue

        print(f"  📹  Title  : {item['yt_title'][:72]}...")
        print(f"  📁  File   : {vid_path.name}")
        print(f"  💬  Answer : {item.get('answer','N/A')}")

        attempted = went_live = False
        try:
            pipeline = get_pipeline(ch)
            flags = platform_flags(item)
            attempted = True

            # Image-only items (POV PNGs) → FB Photo only
            if item.get("is_image_only"):
                print("  📸  Image-only → posting as Facebook Photo")
                results = pipeline.publish_photo(
                    vid_path,
                    item.get("fb_caption", item.get("description", "")),
                    platforms=flags,
                    channel_id=ch,
                )
            else:
                thumb_p = Path(item["thumbnail_path"]) if item.get("thumbnail_path") else None
                results = pipeline.publish_video(
                    vid_path,
                    item["yt_title"],
                    item.get("description", ""),
                    item.get("tags", []),
                    platforms=flags,
                    ig_caption=item.get("ig_caption"),
                    fb_caption=item.get("fb_caption"),
                    fb_title=item.get("fb_title"),
                    thumbnail_path=thumb_p,
                    thumb_offset_ms=item.get("thumb_offset_ms", 2500),
                    pinned_comment=item.get("pinned_comment"),
                    first_comment=item.get("first_comment"),
                    channel_id=ch,
                )

            ok_platforms = [k for k, v in (results or {}).items() if v]
            went_live = bool(ok_platforms)
            tried_platforms = [k for k, on in flags.items() if on]
            failed_platforms = [k for k in tried_platforms if not (results or {}).get(k)]
            had_live_before = any((item.get("live_urls") or {}).values())
            if not ok_platforms:
                if had_live_before:
                    print("  ⚠️  No new platform accepted this run — item stays PARTIAL.")
                else:
                    # Every platform refused (expired token, etc.). Keep the item in the
                    # queue instead of marking it PUBLISHED and silently losing the video.
                    print("  ❌  Nothing went live on any platform — item left in the queue.")
                run_log["errors"].append({"channel": ch, "error": "no platform accepted the upload"})
            elif failed_platforms:
                print(f"  ⚠️  Partial publish — live: {', '.join(ok_platforms)} | failed: {', '.join(failed_platforms)}")
                run_log["errors"].append({"channel": ch, "failed_platforms": failed_platforms, "error": f"partial failure on {', '.join(failed_platforms)}"})
            # Always goes through the ledger: with no successes it stays SCHEDULED but
            # still records the failure, which is what parks a dead platform item.
            mark_published(ch, item["id"], results, flags,
                           getattr(pipeline, "last_errors", None),
                           getattr(pipeline, "last_comment_state", None))
            try:
                from drive_delivery import published_to_drive
                print(f"  ☁️  Drive  : {published_to_drive(ch, vid_path, item.get('yt_title') or item.get('title', ''))}")
            except Exception as de:
                print(f"  ☁️  Drive skipped: {de}")
            yt  = results.get("youtube", {}) or {}
            fb  = results.get("facebook", {}) or {}
            ig  = results.get("instagram", {}) or {}
            tg  = results.get("telegram", {}) or {}

            print(f"  ✅  YouTube  : {yt.get('url','—')}")
            print(f"  ✅  Facebook : {fb.get('url','—')}")
            print(f"  ✅  Instagram: {ig.get('id','—')}")
            print(f"  ✅  Telegram : msg {tg.get('message_id','—')}")

            run_log["posted"].append({
                "channel": ch,
                "title": item["yt_title"],
                "answer": item.get("answer", ""),
                "pinned_comment": item.get("pinned_comment", ""),
                "urls": results,
            })
        except youtube_quota.QuotaBlocked as qe:
            # A quota stop is not a platform failure: no failure record, no attempt
            # against the 3-run pause, and the slot record says why it stopped.
            print(f"  ⛔  YouTube quota: {qe}")
            print("     Slot stopped — nothing was recorded for this channel.")
            quota_stopped = str(qe)
            break
        except Exception as e:
            msg = str(e)[:120]
            print(f"  ❌  Error: {msg}")
            run_log["errors"].append({"channel": ch, "error": msg})
            # Nothing was returned, so record every tried platform as failed;
            # otherwise the item never accrues failures and stays at the head.
            # mark_published reloads the queue and defaults platforms to the item's
            # current gaps, so nothing needs to be hoisted above the try.
            try:
                mark_published(ch, item["id"], {}, locals().get("flags"))
            except Exception as me:
                print(f"  ⚠️  could not record failure: {me}")

        # The error budget asks one question: did this channel put anything live?
        # A partial upload is still a live run — the platform ledger records the
        # gap, so a few IG hiccups cannot pause a channel that posts fine.
        channel_results[ch] = counts_as_failed_run(attempted, went_live)
        attempts[ch] = attempted

        print("  ⏳  Waiting 60s before next channel...")
        time.sleep(60)

    # Error budget: track consecutive failures, pause + alert at threshold
    for ch in channels:
        if ch in paused_channels or ch not in channel_results:
            continue
        had_errors = channel_results.get(ch, False)
        newly_paused, consec = record_channel_result(ch, had_errors)
        if newly_paused:
            _send_telegram_alert(
                f"⏸️ <b>{ch}</b> paused after {consec} consecutive failed runs.\n"
                f"Fix the platform (token/account) then run: --resume {ch}"
            )
            print(f"  🛑  {ch} paused (error budget exhausted). Resume with --resume {ch}")

    # Save state. The slot key is the guard; last_run_date stays for the hub box.
    per_channel = {}
    for ch in channels:
        posted_n = sum(1 for p in run_log["posted"] if p.get("channel") == ch)
        if ch in paused_channels:
            status = "paused"
        elif posted_n:
            status = "posted"
        elif attempts.get(ch):
            status = "failed"
        else:
            status = "no item"
        per_channel[ch] = {"posted": posted_n, "status": status}

    slots = state.setdefault("slots", {})
    slots[key] = {
        "slot": slot["name"],
        "posted": len(run_log["posted"]),
        "errors": len(run_log["errors"]),
        "channels": per_channel,
    }
    if quota_stopped:
        slots[key]["stopped"] = quota_stopped
    for stale in sorted(slots)[:-60]:   # keep the newest 60 slots (20 days)
        slots.pop(stale, None)
    state["last_run_date"] = today
    state["last_slot"] = key
    state.setdefault("runs", []).append(run_log)
    state["runs"] = state["runs"][-30:]  # Keep the last 30 runs
    save_state(state)

    # Per-run delta summary
    print("\n" + "=" * 65)
    print("📊  PER-CHANNEL DELTA")
    for ch in channels:
        ch_errors = [e for e in run_log["errors"] if e.get("channel") == ch]
        posted = sum(1 for p in run_log["posted"] if p.get("channel") == ch)
        if is_channel_paused(ch):
            status = "paused"
        elif posted:
            status = "OK" if not ch_errors else "PARTIAL"
        elif ch not in channel_results:
            status = "NOT TRIED"
        else:
            status = "FAILED" if attempts.get(ch) else "NO ITEM"
        print(f"  {ch:18s} posted={posted} errors={len(ch_errors)} status={status}")
    print(f"🎉  Slot {slot['name']} complete!  Posted: {len(run_log['posted'])} | "
          f"Errors: {len(run_log['errors'])}")
    if paused_channels:
        print(f"⏸️  Paused this run: {', '.join(paused_channels)}")
    print(f"⏰  Next slot: {next_slot_line()}")
    print("=" * 65)

    # After the uploads, so reach never delays a publish. A slot that stops at
    # preflight leaves today unrecorded and the next slot tries again.
    try:
        refresh_analytics_once_a_day()
    except Exception as e:
        print(f"  ↷  Analytics refresh skipped: {str(e)[:120]}")

    # Once a day, after the last slot: fresh numbers in records/.
    if slot is SLOTS[-1]:
        try:
            refresh_archive_once_a_day()
        except Exception as e:
            print(f"  ↷  Archive refresh skipped: {str(e)[:120]}")
    # Top up on every run, not only at 20:00, so a low-runway channel does not
    # wait all day. Generators run in their own thread per channel.
    try:
        ensure_queues_have_content(min_buffer=5)
    except Exception as e:
        print(f"  ↷  Queue top-up skipped: {str(e)[:120]}")
    try:
        apply_feedback_plan()
    except Exception as e:
        print(f"  ↷  Feedback plan skipped: {str(e)[:120]}")

# ─────────────────────────── SCHEDULER ───────────────────────────

def start_scheduler():
    import schedule as sched
    print("\n" + "=" * 65)
    print("⏰  SLOT AUTOPILOT  —  SCHEDULER STARTED")
    print("    5 uploads a day in 3 slots — 1 item per channel per slot")
    for s in SLOTS:
        print(f"    {s['name']}  {', '.join(s['channels'])}")
    print("    Keep this window open.  Ctrl+C to stop.")
    print("=" * 65 + "\n")

    for s in SLOTS:
        sched.every().day.at(s["name"]).do(run_daily_post, slot=s)

    while True:
        sched.run_pending()
        time.sleep(30)

# ─────────────────────────── MAIN ───────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="3-Channel Daily Autopilot")
    parser.add_argument("--now",      action="store_true", help="Run the current slot right now")
    parser.add_argument("--slot",     metavar="HH:MM",
                        help="Run this slot instead of the current one (14:00, 17:00, 20:00)")
    parser.add_argument("--force",    action="store_true", help="Run the slot even if it already ran today")
    parser.add_argument("--generate", action="store_true", help="Pre-generate next 20 for each channel")
    parser.add_argument("--inject",   action="store_true", help="Inject car puzzle batch into sharper_daily")
    parser.add_argument("--status",   action="store_true", help="Show queue status for all channels")
    parser.add_argument("--resume",   metavar="CHANNEL", help="Resume a paused channel (clears its error budget)")
    args = parser.parse_args()

    if args.status:
        print("\n📊  QUEUE STATUS")
        print("─" * 40)
        for ch in CHANNELS:
            queue = load_queue(ch)
            scheduled  = sum(1 for it in queue if it.get("status") == "SCHEDULED")
            published  = sum(1 for it in queue if it.get("status") == "PUBLISHED")
            total      = len(queue)
            print(f"  [{ch:20s}]  scheduled={scheduled:3d}  published={published:3d}  total={total:3d}")
            print(f"  {'':20s}   platforms={', '.join(channel_targets(ch))}")
            review = [it.get("id") for it in queue if review_note(it)]
            if review:
                print(f"  {'':20s}   needs review={len(review)} "
                      f"(upload failed on a switched-off platform: "
                      f"{', '.join(review[:3])}{'...' if len(review) > 3 else ''})")
        slots_state = load_state().get("slots") or {}
        today_iso = datetime.date.today().isoformat()
        for ch in RUNWAY_CHANNELS:
            n_sched = count_scheduled(ch)
            if n_sched < LOW_RUNWAY_MIN:
                print(f"  ⚠️  LOW RUNWAY: {ch} has {n_sched} SCHEDULED "
                      f"(minimum {LOW_RUNWAY_MIN})")
        print("  Slots today:")
        for s in SLOTS:
            rec = slots_state.get(f"{today_iso}T{s['name']}")
            mark = (f"ran — posted {rec.get('posted', 0)}, errors {rec.get('errors', 0)}"
                    if rec else "not run")
            print(f"    {s['name']}  {', '.join(s['channels'])}  ->  {mark}")
        print()

    elif args.resume:
        resume_channel(args.resume)

    elif args.inject:
        inject_sharper_daily_car_puzzles()

    elif args.generate:
        inject_sharper_daily_car_puzzles()
        for ch in ["tinytunes", "gta6_central"]:
            generate_next_for_channel(ch, count=20)

    elif args.now:
        slot = None
        if args.slot:
            slot = next((s for s in SLOTS if s["name"] == args.slot), None)
            if slot is None:
                print(f"Unknown slot '{args.slot}'. Slots: "
                      f"{', '.join(s['name'] for s in SLOTS)}")
                sys.exit(2)
        run_daily_post(slot=slot, force=args.force)

    else:
        # Ensure queues are populated on startup
        ensure_queues_have_content(min_buffer=5)
        start_scheduler()
