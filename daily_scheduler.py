"""
Tiny Tunes World - Daily 12 PM Review-Queue Scheduler
Posts pre-generated & reviewed videos every day at 12:00 PM.

Strict queue rules:
- Only posts items that still need a platform (SCHEDULED or PARTIAL gap).
- Uses the same ledger and the same publish lock as three_channel_autopilot.py,
  so two runners can never upload the same video twice.
- Updates live URLs, status and failure records through publish_ledger.

NOTE: three_channel_autopilot.py is the main slot scheduler. This file is kept
as a manual/legacy 12:00 runner. Both share state/locks/publish_run.lock.
"""

import os
import sys
import time
import datetime
import schedule
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from pipeline_engine import KidsShortsPipeline
from publish_ledger import (PublishLocked, finalize, merge_first_comments,
                            merge_results, platform_flags, publish_lock,
                            record_attempt)


def get_active_channel_id() -> str:
    active_f = BASE_DIR / "active_channel.json"
    if active_f.exists():
        try:
            import json
            return json.loads(active_f.read_text(encoding="utf-8")).get("active_channel", "tinytunes")
        except Exception:
            pass
    return "tinytunes"


def replenish_queue_if_needed(channel_id: str = "tinytunes", min_buffer: int = 5, produce_count: int = 3):
    """If scheduled buffer is low, generate next videos in the background."""
    from review_queue_manager import ReviewQueueManager
    mgr = ReviewQueueManager(BASE_DIR)
    scheduled = mgr.get_next_scheduled(channel_id, limit=999)
    if len(scheduled) < min_buffer:
        print(f"\n[Buffer Check] Currently only {len(scheduled)} videos scheduled (min buffer: {min_buffer}).")
        print(f"Triggering background preparation of next {produce_count} topics...")
        try:
            from background_batch_producer import queue_batch_generation
            queue_batch_generation(channel_id, count=produce_count)
        except Exception as e:
            print(f"Notice: background producer hook: {e}")


def run_daily_batch(num_videos=2, channel_id: str = None):
    ch_id = channel_id or get_active_channel_id()
    print(f"\n{'='*75}")
    print(f"⏰ [12:00 PM DAILY TRIGGER] Executing Review-Queue Autopilot for: {ch_id.upper()}")
    print(f"📅 Timestamp: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*75}\n")

    try:
        lock = publish_lock("publish_run", wait=0.0)
        lock.__enter__()
    except PublishLocked as e:
        print(f"⏸️  Another publish run is active ({e}). This run stops; nothing was uploaded.")
        return
    try:
        _run_locked(ch_id, num_videos)
    finally:
        lock.__exit__(None, None, None)


def _run_locked(ch_id: str, num_videos: int):
    # Same ledger helpers and error budget as the slot autopilot.
    from three_channel_autopilot import (
        get_next_scheduled, is_channel_paused, mark_published,
        record_channel_result, counts_as_failed_run,
    )
    from review_queue_manager import ReviewQueueManager

    if is_channel_paused(ch_id):
        print(f"⏸️  {ch_id} is paused (3+ consecutive failed runs). Use --resume {ch_id} to unpause.")
        return

    ch_dir = BASE_DIR / "channels" / ch_id
    env_file = ch_dir / ".env" if (ch_dir / ".env").exists() else BASE_DIR / ".env"
    token_file = ch_dir / "token.json" if (ch_dir / "token.json").exists() else BASE_DIR / "token.json"
    pipeline = KidsShortsPipeline(env_file=env_file, token_file=token_file)
    mgr = ReviewQueueManager(BASE_DIR)

    posted = 0
    attempted_any = False
    went_live_any = False
    for v_num in range(1, num_videos + 1):
        item = get_next_scheduled(ch_id)
        if not item:
            if v_num == 1:
                replenish_queue_if_needed(ch_id, min_buffer=1, produce_count=2)
                time.sleep(2)
                item = get_next_scheduled(ch_id)
            if not item:
                print("❌ No SCHEDULED or PARTIAL items are due for this channel.")
                break

        vid_path = Path(item.get("video_path", ""))
        print(f"\n{'='*60}")
        print(f"🚀 [{v_num}/{num_videos}] Posting: {item.get('yt_title') or item.get('title')}")
        print(f"📁 File: {vid_path}")
        print(f"{'='*60}")
        if not vid_path.exists():
            print(f"✗ Video file does not exist at {vid_path}! Skipping.")
            continue

        flags = platform_flags(item)
        if not any(flags.values()):
            print("✅ Every target platform is already live. Skipping.")
            continue

        attempted_any = True
        try:
            if item.get("is_image_only"):
                results = pipeline.publish_photo(
                    vid_path,
                    item.get("fb_caption", item.get("description", "")),
                    platforms=flags,
                    channel_id=ch_id,
                )
            else:
                thumb_p = Path(item["thumbnail_path"]) if item.get("thumbnail_path") else None
                results = pipeline.publish_video(
                    vid_path,
                    item.get("yt_title") or item.get("title", ""),
                    item.get("description", ""),
                    item.get("tags", []),
                    platforms=flags,
                    ig_caption=item.get("ig_caption"),
                    fb_caption=item.get("fb_caption"),
                    fb_title=item.get("fb_title"),
                    thumbnail_path=thumb_p if thumb_p and thumb_p.exists() else None,
                    thumb_offset_ms=item.get("thumb_offset_ms", 2500),
                    pinned_comment=item.get("pinned_comment"),
                    first_comment=item.get("first_comment"),
                    channel_id=ch_id,
                )
            # One queue write through the shared ledger writer.
            mark_published(ch_id, item["id"], results or {}, flags,
                           getattr(pipeline, "last_errors", None),
                           getattr(pipeline, "last_comment_state", None))
            if any((results or {}).get(p) for p in flags if flags.get(p)):
                went_live_any = True
                posted += 1
            try:
                from drive_delivery import published_to_drive
                print(f"   Drive: {published_to_drive(ch_id, vid_path, item.get('yt_title') or item.get('title', ''))}")
            except Exception as de:
                print(f"   Drive skipped: {de}")
            print(f"✅ Published: {', '.join(p for p in ('youtube', 'facebook', 'instagram', 'telegram') if (results or {}).get(p)) or 'nothing'}")
        except Exception as e:
            print(f"⚠️ Error while publishing {item.get('title')}: {e}")
            try:
                mark_published(ch_id, item["id"], {}, flags,
                               getattr(pipeline, "last_errors", None) or {"error": str(e)[:120]})
            except Exception as me:
                print(f"   could not record failure: {me}")

        if v_num < num_videos:
            print("\n⏳ Resting 45 seconds before posting next video...")
            time.sleep(45)

    if attempted_any:
        record_channel_result(ch_id, counts_as_failed_run(True, went_live_any))
    print(f"\n🎉 Daily 12 PM batch completed for {ch_id} (posted {posted}).")
    replenish_queue_if_needed(ch_id, min_buffer=5, produce_count=3)
    print("⏰ Next scheduled run: Tomorrow at 12:00 PM\n")


def start_scheduler():
    target_time = "12:00"
    active_ch = get_active_channel_id()
    print("\n" + "=" * 75)
    print(f"🤖 REVIEW-QUEUE DAILY 12 PM AUTOPILOT — CHANNEL: {active_ch.upper()}")
    print("=" * 75)
    print(f"📅 Daily Post Time: {target_time} (Local Laptop Time)")
    print("🎬 Videos per run: Up to 2 videos (gap-only retries through the shared ledger)")
    print("🛑 Keep this window open or minimized. Press Ctrl+C to stop.")
    print("=" * 75 + "\n")

    schedule.every().day.at(target_time).do(run_daily_batch, num_videos=2)

    now = datetime.datetime.now()
    print(f"Current System Time: {now.strftime('%Y-%m-%d %H:%M:%S')}")
    print("\nWaiting for 12:00 PM trigger... (or run with --now to post 2 videos immediately)")

    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Daily 12 PM Review Queue Autopilot")
    parser.add_argument("--now", action="store_true", help="Post up to 2 scheduled videos immediately right now")
    parser.add_argument("--channel", type=str, default=None, help="Target channel id")
    parser.add_argument("--count", type=int, default=2, help="Number of videos to post (default 2)")
    args = parser.parse_args()

    if args.now:
        run_daily_batch(num_videos=args.count, channel_id=args.channel)
    else:
        start_scheduler()
